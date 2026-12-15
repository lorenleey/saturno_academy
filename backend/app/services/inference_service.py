"""InferenceService: persistencia del motor y acciones del estudiante (REQ-06, REQ-07).

``recalcular`` lee los hechos del estudiante (SOLO matriculas aprobadas,
experiencias y evidencias de experiencia), carga las reglas activas, llama al
motor puro y sincroniza ``competencia_estudiante`` / ``inferencia_evidencia``.
No hace commit: lo decide quien lo llama, para que el cambio de datos y su
recalculo sean una unica transaccion.

Confirmar o rechazar es siempre decision del estudiante. Una inferida
confirmada es reconocimiento personal, nunca una acreditacion.
"""

from __future__ import annotations

import json
import sqlite3

from app.core.errors import conflicto, no_encontrado
from app.inference.engine import (
    Candidato,
    EstadoExistente,
    HechoAsignatura,
    HechoEvidenciaExperiencia,
    HechoExperiencia,
    Regla,
    evaluate,
)
from app.repositories import inferencia_repo
from app.schemas.profile import CompetenciaInferidaOut, InferredCompetenciesOut
from app.core.tiempo import ahora_iso
from app.services.profile_service import build_inferidas

MSG_SIN_INFERIDAS = (
    "Todavía no hay evidencias suficientes para proponer competencias. "
    "Cuando registres experiencias con temas relacionados, aquí aparecerán posibilidades para que las revises."
)

# Criterios que el motor sabe emparejar, por tipo de fuente.
_CLAVE_CRITERIO = {
    "asignatura": "asignatura_codigo",
    "experiencia": "tema",
    "evidencia_experiencia": "tema",
}


class ReglaInvalida(ValueError):
    """Una regla activa tiene un criterio que el motor no sabe interpretar."""


# ------------------------------------------------------------------ hechos y reglas


def construir_hechos(db: sqlite3.Connection, estudiante_id: int) -> list:
    """Hechos del motor. Unica puerta de entrada de datos al motor."""
    hechos: list = [
        HechoAsignatura(f["id"], f["codigo"], f["nombre"], f["nota"], f["fecha"])
        for f in inferencia_repo.hechos_asignaturas_aprobadas(db, estudiante_id)
    ]
    experiencias = inferencia_repo.hechos_experiencias(db, estudiante_id)
    temas = inferencia_repo.temas_de(db, [e["id"] for e in experiencias])
    hechos += [
        HechoExperiencia(
            id=e["id"],
            tipo=e["tipo"],
            titulo=e["titulo"],
            temas=tuple(temas.get(e["id"], [])),
            verificada=e["estado_verificacion"] == "verificada",
            fecha=e["fecha"],
        )
        for e in experiencias
    ]
    hechos += [
        HechoEvidenciaExperiencia(e["id"], e["experiencia_id"], e["titulo"], e["fecha"])
        for e in inferencia_repo.hechos_evidencias_experiencia(db, estudiante_id)
    ]
    return hechos


def cargar_reglas(db: sqlite3.Connection) -> list[Regla]:
    """Reglas activas de ``regla_inferencia``. Falla si una regla no es interpretable."""
    reglas = []
    for f in inferencia_repo.reglas_activas(db):
        criterio = json.loads(f["criterio_json"])
        clave = _CLAVE_CRITERIO.get(f["fuente_tipo"])
        if clave is None or not isinstance(criterio.get(clave), str) or not criterio[clave]:
            raise ReglaInvalida(
                f"La regla {f['id']} ({f['fuente_tipo']}) necesita un criterio '{clave}' de tipo texto"
            )
        reglas.append(
            Regla(
                id=f["id"],
                version=f["version"],
                fuente_tipo=f["fuente_tipo"],
                criterio=criterio,
                competencia_id=f["competencia_id"],
                peso=f["peso"],
                activa=bool(f["activa"]),
            )
        )
    return reglas


def _estado_existente(db: sqlite3.Connection, fila: sqlite3.Row) -> EstadoExistente:
    return EstadoExistente(
        competencia_id=fila["competencia_id"],
        estado=fila["estado_inferencia"],
        nuevas_evidencias=bool(fila["nuevas_evidencias"]),
        evidencias={
            (e["tipo_fuente"], e["fuente_id"]): e["puntos"]
            for e in inferencia_repo.evidencias_sustentantes(db, fila["id"])
        },
    )


# ------------------------------------------------------------------ recalculo


def _sincronizar_evidencias(db: sqlite3.Connection, inferida_id: int, c: Candidato, ahora: str) -> bool:
    """Alinea ``inferencia_evidencia`` con el candidato. Devuelve si hubo algun cambio."""
    guardadas = {(e["tipo_fuente"], e["fuente_id"]): e for e in inferencia_repo.evidencias_sustentantes(db, inferida_id)}
    cambiado = False
    actuales = set()
    for e in c.evidencias:
        actuales.add(e.clave)
        previa = guardadas.get(e.clave)
        if previa is None:
            inferencia_repo.insert_evidencia_sustentante(db, inferida_id, e, ahora)
            cambiado = True
        elif previa["puntos"] != e.puntos or previa["regla_id"] != e.regla_id:
            inferencia_repo.update_evidencia_sustentante(db, inferida_id, e, ahora, mejorada=e.puntos > previa["puntos"])
            cambiado = True
    for clave in set(guardadas) - actuales:
        inferencia_repo.delete_evidencia_sustentante(db, inferida_id, *clave)
        cambiado = True
    return cambiado


def recalcular(db: sqlite3.Connection, estudiante_id: int, ahora: str | None = None) -> list[Candidato]:
    """Recalcula las inferidas del estudiante con sus evidencias actuales.

    - crea las propuestas nuevas (``pendiente``);
    - actualiza score, confianza, explicacion y evidencias de las existentes;
    - marca ``nuevas_evidencias`` si hay evidencia nueva o mejorada;
    - reabre una rechazada solo con evidencia nueva o mejorada de >= 2 puntos (evento propio);
      en caso contrario conserva su decision ``rechazada`` pero sincroniza igualmente
      evidencias, score, confianza y explicacion con las evidencias actuales (lo que se
      congela es la decision del estudiante, no el contenido);
    - elimina las inferidas que ya no tienen ninguna evidencia sustentante.
    """
    ahora = ahora or ahora_iso()
    existentes = {f["competencia_id"]: f for f in inferencia_repo.list_inferidas(db, estudiante_id)}
    estado = [_estado_existente(db, f) for f in existentes.values()]
    resultado = evaluate(construir_hechos(db, estudiante_id), cargar_reglas(db), estado)
    candidatos = {c.competencia_id: c for c in resultado}

    # Sin evidencia sustentante no hay inferencia.
    for competencia_id, fila in existentes.items():
        if competencia_id not in candidatos:
            inferencia_repo.delete_inferida(db, fila["id"])

    for c in resultado:
        fila = existentes.get(c.competencia_id)
        if fila is None:
            inferida_id = inferencia_repo.insert_inferida(db, estudiante_id, c, ahora)
            for e in c.evidencias:
                inferencia_repo.insert_evidencia_sustentante(db, inferida_id, e, ahora)
            continue
        # Tambien una rechazada que no se reabre (``c.congelada``) se sincroniza: el motor ya
        # le fija ``estado='rechazada'`` y ``nuevas_evidencias=False``, asi que solo cambia el
        # contenido (evidencias, score, confianza, explicacion), nunca la decision.
        evidencias_cambiadas = _sincronizar_evidencias(db, fila["id"], c, ahora)
        campos_cambiados = (
            fila["estado_inferencia"] != c.estado_inferencia
            or fila["grado_confianza"] != c.grado_confianza
            or fila["score"] != c.score
            or fila["explicacion"] != c.explicacion
            or fila["regla_version"] != c.regla_version
            or bool(fila["nuevas_evidencias"]) != c.nuevas_evidencias
        )
        if campos_cambiados or evidencias_cambiadas:
            inferencia_repo.update_inferida(db, fila["id"], c, ahora)
        if c.reabierta:
            # El evento de rechazo original se conserva; este se anade.
            inferencia_repo.insert_evento(db, fila["id"], "reabierta_por_evidencia", estudiante_id, ahora)
    return resultado


# ------------------------------------------------------------------ lectura y acciones


def _salida(db: sqlite3.Connection, estudiante_id: int, inferida_id: int) -> CompetenciaInferidaOut:
    return next(i for i in build_inferidas(db, estudiante_id) if i.id == inferida_id)


def list_inferred(db: sqlite3.Connection, estudiante_id: int) -> InferredCompetenciesOut:
    items = build_inferidas(db, estudiante_id)
    return InferredCompetenciesOut(items=items, mensaje=None if items else MSG_SIN_INFERIDAS)


def _pendiente_o_409(db: sqlite3.Connection, estudiante_id: int, inferida_id: int) -> sqlite3.Row:
    fila = inferencia_repo.get_inferida(db, estudiante_id, inferida_id)
    if fila is None:
        raise no_encontrado()
    if fila["estado_inferencia"] != "pendiente":
        raise conflicto(f"La competencia inferida ya está {fila['estado_inferencia']}")
    return fila


def confirm(db: sqlite3.Connection, estudiante_id: int, inferida_id: int) -> CompetenciaInferidaOut:
    """Reconocimiento personal del estudiante. NO acredita ni asigna nivel."""
    _pendiente_o_409(db, estudiante_id, inferida_id)
    ahora = ahora_iso()
    inferencia_repo.set_estado(db, inferida_id, "confirmada", ahora)
    inferencia_repo.insert_evento(db, inferida_id, "confirmada", estudiante_id, ahora)
    db.commit()
    return _salida(db, estudiante_id, inferida_id)


def reject(db: sqlite3.Connection, estudiante_id: int, inferida_id: int) -> CompetenciaInferidaOut:
    """Rechazo del estudiante: sale de fortalezas y del mapa activo y no se reproponen sin evidencia nueva."""
    _pendiente_o_409(db, estudiante_id, inferida_id)
    ahora = ahora_iso()
    inferencia_repo.set_estado(db, inferida_id, "rechazada", ahora)
    inferencia_repo.insert_evento(db, inferida_id, "rechazada", estudiante_id, ahora)
    db.commit()
    return _salida(db, estudiante_id, inferida_id)


def mark_reviewed(db: sqlite3.Connection, estudiante_id: int, inferida_id: int) -> CompetenciaInferidaOut:
    """Limpia la marca de evidencias nuevas (idempotente). No cambia el estado."""
    fila = inferencia_repo.get_inferida(db, estudiante_id, inferida_id)
    if fila is None:
        raise no_encontrado()
    if fila["nuevas_evidencias"]:
        inferencia_repo.clear_nuevas_evidencias(db, inferida_id, ahora_iso())
        db.commit()
    return _salida(db, estudiante_id, inferida_id)
