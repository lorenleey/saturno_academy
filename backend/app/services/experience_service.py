"""ExperienceService: experiencias y sus evidencias (REQ-03, REQ-08 AC1, AC3).

La clasificacion ``declarada``/``verificada`` se DERIVA aqui: una experiencia es
``verificada`` si tiene al menos una evidencia de experiencia (que prueba que
la actividad ocurrio); el cliente no puede fijarla. Una evidencia de
experiencia nunca acredita competencias (REQ-03 AC7, RN-24).
"""

from __future__ import annotations

import sqlite3

from app.core.errors import AppError, no_encontrado
from app.core.tiempo import ahora_iso
from app.repositories import experiencia_repo, perfil_repo
from app.schemas.profile import EvidenceIn, ExperienceIn, ExperienceOut, ExperiencesPageOut
from app.services import inference_service
from app.services.profile_service import MSG_SIN_EXPERIENCIAS, build_experiences


def _datos(entrada: ExperienceIn) -> dict:
    return {
        "tipo": entrada.tipo,
        "titulo": entrada.titulo,
        "descripcion": entrada.descripcion,
        "fecha_inicio": entrada.fecha_inicio.isoformat() if entrada.fecha_inicio else None,
        "fecha_fin": entrada.fecha_fin.isoformat() if entrada.fecha_fin else None,
    }


def _validar_temas(db: sqlite3.Connection, temas: list[str]) -> None:
    permitidos = experiencia_repo.temas_permitidos(db)
    invalidos = sorted(set(temas) - permitidos)
    if invalidos:
        raise AppError(
            422,
            "validation_error",
            "Datos de entrada no validos",
            [{"loc": ["body", "temas"], "msg": f"Temas no permitidos: {invalidos}", "type": "value_error"}],
        )


def _recalcular_estado(db: sqlite3.Connection, experiencia_id: int) -> None:
    n = experiencia_repo.count_evidencias_experiencia(db, experiencia_id)
    experiencia_repo.set_estado_verificacion(db, experiencia_id, "verificada" if n else "declarada")


def _una(db: sqlite3.Connection, estudiante_id: int, experiencia_id: int) -> ExperienceOut:
    fila = perfil_repo.get_experiencia(db, estudiante_id, experiencia_id)
    if fila is None:
        raise no_encontrado()
    return build_experiences(db, [fila])[0]


def list_experiences(db: sqlite3.Connection, estudiante_id: int, limit: int, offset: int) -> ExperiencesPageOut:
    filas = perfil_repo.list_experiencias(db, estudiante_id, limit, offset)
    total = perfil_repo.count_experiencias(db, estudiante_id)
    return ExperiencesPageOut(
        items=build_experiences(db, filas),
        total=total,
        limit=limit,
        offset=offset,
        mensaje=None if total else MSG_SIN_EXPERIENCIAS,
    )


def create_experience(db: sqlite3.Connection, estudiante_id: int, entrada: ExperienceIn) -> ExperienceOut:
    _validar_temas(db, entrada.temas)
    ahora = ahora_iso()
    experiencia_id = experiencia_repo.insert_experiencia(db, estudiante_id, _datos(entrada), ahora)
    experiencia_repo.replace_temas(db, experiencia_id, entrada.temas)
    inference_service.recalcular(db, estudiante_id, ahora)
    db.commit()
    return _una(db, estudiante_id, experiencia_id)


def update_experience(
    db: sqlite3.Connection, estudiante_id: int, experiencia_id: int, entrada: ExperienceIn
) -> ExperienceOut:
    if perfil_repo.get_experiencia(db, estudiante_id, experiencia_id) is None:
        raise no_encontrado()
    _validar_temas(db, entrada.temas)
    ahora = ahora_iso()
    experiencia_repo.update_experiencia(db, experiencia_id, _datos(entrada), ahora)
    experiencia_repo.replace_temas(db, experiencia_id, entrada.temas)
    # Solo fecha y categoria; el valor anterior no se conserva (REQ-08 AC1).
    experiencia_repo.registrar_modificacion(db, "experiencias", estudiante_id, ahora)
    inference_service.recalcular(db, estudiante_id, ahora)
    db.commit()
    return _una(db, estudiante_id, experiencia_id)


def delete_experience(db: sqlite3.Connection, estudiante_id: int, experiencia_id: int) -> None:
    if perfil_repo.get_experiencia(db, estudiante_id, experiencia_id) is None:
        raise no_encontrado()
    experiencia_repo.delete_experiencia(db, experiencia_id)
    inference_service.recalcular(db, estudiante_id)  # retira inferidas sin evidencia
    experiencia_repo.registrar_eliminacion(db, "experiencias", estudiante_id, ahora_iso())
    db.commit()


def add_evidence(
    db: sqlite3.Connection, estudiante_id: int, experiencia_id: int, entrada: EvidenceIn
) -> ExperienceOut:
    if perfil_repo.get_experiencia(db, estudiante_id, experiencia_id) is None:
        raise no_encontrado()
    ahora = ahora_iso()
    experiencia_repo.insert_evidencia_experiencia(
        db,
        estudiante_id,
        experiencia_id,
        {
            "titulo": entrada.titulo,
            "fecha": entrada.fecha.isoformat() if entrada.fecha else None,
            "archivo_ref": entrada.archivo_ref,
        },
        ahora,
    )
    _recalcular_estado(db, experiencia_id)
    experiencia_repo.touch_experiencia(db, experiencia_id, ahora)
    experiencia_repo.registrar_modificacion(db, "evidencias", estudiante_id, ahora)
    # La verificacion puede cambiar puntos y confianza de la inferencia; nunca acredita.
    inference_service.recalcular(db, estudiante_id, ahora)
    db.commit()
    return _una(db, estudiante_id, experiencia_id)


def delete_evidence(
    db: sqlite3.Connection, estudiante_id: int, experiencia_id: int, evidencia_id: int
) -> ExperienceOut:
    if (
        perfil_repo.get_experiencia(db, estudiante_id, experiencia_id) is None
        or experiencia_repo.get_evidencia_experiencia(db, estudiante_id, experiencia_id, evidencia_id) is None
    ):
        raise no_encontrado()
    ahora = ahora_iso()
    experiencia_repo.delete_evidencia(db, evidencia_id)
    _recalcular_estado(db, experiencia_id)
    inference_service.recalcular(db, estudiante_id, ahora)
    experiencia_repo.touch_experiencia(db, experiencia_id, ahora)
    experiencia_repo.registrar_eliminacion(db, "evidencias", estudiante_id, ahora)
    db.commit()
    return _una(db, estudiante_id, experiencia_id)
