"""ProfileService: expediente academico y perfil completo del estudiante.

Cada dato sale con su ``DataItemMeta`` (origen, fechas y estado, REQ-17) y la
ausencia de datos se informa tal cual, sin fabricar contenido (REQ-24).
"""

from __future__ import annotations

import json
import sqlite3

from app.core.errors import no_encontrado
from app.repositories import perfil_repo, usuario_repo
from app.schemas.auth import UsuarioOut
from app.services import conflict_service
from app.schemas.common import DataItemMeta
from app.schemas.profile import (
    CATEGORIAS_OPCIONALES,
    AcademicOut,
    AsignaturaExpedienteOut,
    AutoevaluacionOut,
    CompetenciaAcreditadaOut,
    CompetenciaDeclaradaOut,
    CompetenciaInferidaOut,
    CompetenciaRefOut,
    DisponibilidadOut,
    EvidenciaCompetenciaOut,
    EvidenciaExperienciaOut,
    EvidenciaSustentanteOut,
    ExperienceOut,
    InteresOut,
    MatriculaOut,
    NecesidadFuncionalOut,
    ObjetivoOut,
    PreferenciasAprendizajeOut,
    StudentProfileOut,
)

MSG_SIN_EXPEDIENTE = "No hay expediente académico registrado para este estudiante."
MSG_SIN_EXPERIENCIAS = "Todavía no has registrado experiencias."
MSG_SIN_ACREDITADAS = "No tienes competencias acreditadas por ahora."


def competencia_ref(fila: sqlite3.Row, prefijo: str = "competencia_") -> CompetenciaRefOut:
    return CompetenciaRefOut(
        id=fila["competencia_id"],
        codigo=fila[f"{prefijo}codigo"],
        nombre=fila[f"{prefijo}nombre"],
    )


# ---------------------------------------------------------------------- academico


def get_academic(db: sqlite3.Connection, estudiante_id: int) -> AcademicOut:
    """Expediente (sintetico) del estudiante: notas, creditos y fecha de actualizacion."""
    filas = perfil_repo.list_matriculas(db, estudiante_id)
    matriculas = [
        MatriculaOut(
            id=f["id"],
            asignatura=AsignaturaExpedienteOut(
                id=f["asignatura_id"],
                codigo=f["codigo"],
                nombre=f["nombre"],
                curso=f["curso"],
                cuatrimestre=f["cuatrimestre"],
                tipologia=f["tipologia"],
                ects=f["ects"],
                ects_estado=f["ects_estado"],
            ),
            estado=f["estado"],
            nota=f["nota"],
            creditos=f["creditos"],
            creditos_estado=f["creditos_estado"],
            fecha=f["fecha"],
            meta=DataItemMeta(origen="expediente_sintetico", creado_en=f["fecha"], estado=f["estado"]),
        )
        for f in filas
    ]
    aprobadas = [m for m in matriculas if m.estado == "aprobada"]
    notas = [m.nota for m in aprobadas if m.nota is not None]
    perfil = perfil_repo.get_perfil_estudiante(db, estudiante_id)
    fechas = [m.fecha for m in matriculas if m.fecha]
    ultima = (perfil["expediente_actualizado_en"] if perfil else None) or (max(fechas) if fechas else None)
    return AcademicOut(
        matriculas=matriculas,
        creditos_superados=sum(m.creditos for m in aprobadas),
        nota_media=round(sum(notas) / len(notas), 2) if notas else None,
        ultima_actualizacion=ultima,
        mensaje=None if matriculas else MSG_SIN_EXPEDIENTE,
    )


# ---------------------------------------------------------------------- experiencias


def build_experiences(db: sqlite3.Connection, filas: list[sqlite3.Row]) -> list[ExperienceOut]:
    ids = [f["id"] for f in filas]
    temas = perfil_repo.temas_por_experiencia(db, ids)
    evidencias = perfil_repo.evidencias_por_experiencia(db, ids)
    return [
        ExperienceOut(
            id=f["id"],
            tipo=f["tipo"],
            titulo=f["titulo"],
            descripcion=f["descripcion"],
            fecha_inicio=f["fecha_inicio"],
            fecha_fin=f["fecha_fin"],
            estado_verificacion=f["estado_verificacion"],
            temas=temas.get(f["id"], []),
            evidencias=[
                EvidenciaExperienciaOut(
                    id=e["id"],
                    titulo=e["titulo"],
                    fecha=e["fecha"],
                    archivo_ref=e["archivo_ref"],
                    creado_en=e["creado_en"],
                )
                for e in evidencias.get(f["id"], [])
            ],
            meta=DataItemMeta(
                origen="declarado",
                creado_en=f["creado_en"],
                modificado_en=f["modificado_en"],
                estado=f["estado_verificacion"],
            ),
        )
        for f in filas
    ]


# ---------------------------------------------------------------------- competencias


def build_declaradas(db: sqlite3.Connection, estudiante_id: int) -> list[CompetenciaDeclaradaOut]:
    conflictos = conflict_service.conflictos_por_competencia(db, estudiante_id)
    return [
        CompetenciaDeclaradaOut(
            id=f["id"],
            competencia=competencia_ref(f),
            nivel=f["nivel"],
            meta=DataItemMeta(
                origen="declarado", creado_en=f["fecha_origen"], modificado_en=f["modificado_en"]
            ),
            conflicto=conflictos.get(f["competencia_id"]),
        )
        for f in perfil_repo.list_competencias_estudiante(db, estudiante_id, "declarada")
    ]


def build_acreditadas(db: sqlite3.Connection, estudiante_id: int) -> list[CompetenciaAcreditadaOut]:
    """Acreditadas con su evidencia de competencia.

    El ``meta.origen`` es ``declarado`` con ``estado='acreditada'``: la
    competencia aparece en el perfil porque el estudiante aporta una evidencia
    de competencia (sintetica en el prototipo) y el origen enumerado no tiene un
    valor propio para acreditaciones.
    """
    salida: list[CompetenciaAcreditadaOut] = []
    vistas: set[int] = set()
    conflictos = conflict_service.conflictos_por_competencia(db, estudiante_id)
    for f in perfil_repo.list_acreditadas(db, estudiante_id):
        if f["id"] in vistas:  # una acreditada con varias evidencias se muestra una vez
            continue
        vistas.add(f["id"])
        salida.append(
            CompetenciaAcreditadaOut(
                id=f["id"],
                competencia=competencia_ref(f),
                nivel=f["nivel"],
                fecha_obtencion=f["fecha_obtencion"],
                evidencia=EvidenciaCompetenciaOut(
                    id=f["evidencia_id"],
                    subtipo=f["evidencia_subtipo"],
                    titulo=f["evidencia_titulo"],
                    fecha=f["evidencia_fecha"],
                ),
                meta=DataItemMeta(
                    origen="declarado",
                    creado_en=f["fecha_obtencion"],
                    modificado_en=f["modificado_en"],
                    estado="acreditada",
                ),
                conflicto=conflictos.get(f["competencia_id"]),
            )
        )
    return salida


def build_inferidas(db: sqlite3.Connection, estudiante_id: int) -> list[CompetenciaInferidaOut]:
    salida = []
    for f in perfil_repo.list_competencias_estudiante(db, estudiante_id, "inferida"):
        evidencias = [
            EvidenciaSustentanteOut(
                tipo_fuente=e["tipo_fuente"],
                fuente_id=e["fuente_id"],
                titulo=perfil_repo.titulo_fuente(db, e["tipo_fuente"], e["fuente_id"]),
                puntos=e["puntos"],
                incorporada_en=e["incorporada_en"],
                revisada=bool(e["revisada"]),
            )
            for e in perfil_repo.list_evidencias_sustentantes(db, f["id"])
        ]
        salida.append(
            CompetenciaInferidaOut(
                id=f["id"],
                competencia=competencia_ref(f),
                estado_inferencia=f["estado_inferencia"],
                grado_confianza=f["grado_confianza"],
                explicacion=f["explicacion"],
                nuevas_evidencias=bool(f["nuevas_evidencias"]),
                evidencias=evidencias,
                meta=DataItemMeta(
                    origen="inferido",
                    creado_en=f["fecha_origen"],
                    modificado_en=f["modificado_en"],
                    estado=f["estado_inferencia"],
                ),
            )
        )
    return salida


# ---------------------------------------------------------------------- informacion temporal


def _fechas_temporal(
    db: sqlite3.Connection, estudiante_id: int, categoria: str, actualizado_en: str
) -> tuple[str, str | None]:
    """(creado_en, modificado_en): la incorporacion es la version conservada mas antigua."""
    primera = perfil_repo.primera_version_historial(db, estudiante_id, categoria, estudiante_id)
    if primera is None:
        return actualizado_en, None
    return primera, actualizado_en


def build_disponibilidad(db: sqlite3.Connection, estudiante_id: int) -> DisponibilidadOut | None:
    f = perfil_repo.get_disponibilidad(db, estudiante_id)
    if f is None:
        return None
    creado, modificado = _fechas_temporal(db, estudiante_id, "contexto_disponibilidad", f["actualizado_en"])
    return DisponibilidadOut(
        horas_semanales=f["horas_semanales"],
        franjas=json.loads(f["franjas_json"]),
        modalidad=f["modalidad"],
        carga_deseada=f["carga_deseada"],
        compromisos_simultaneos=f["compromisos_simultaneos"],
        meta=DataItemMeta(origen="declarado", creado_en=creado, modificado_en=modificado),
    )


def build_preferencias(db: sqlite3.Connection, estudiante_id: int) -> PreferenciasAprendizajeOut | None:
    f = perfil_repo.get_preferencias(db, estudiante_id)
    if f is None:
        return None
    creado, modificado = _fechas_temporal(db, estudiante_id, "preferencias_aprendizaje", f["actualizado_en"])
    return PreferenciasAprendizajeOut(
        estrategias=json.loads(f["estrategias_json"]),
        formato_sesion=f["formato_sesion"],
        meta=DataItemMeta(origen="declarado", creado_en=creado, modificado_en=modificado),
    )


def build_intereses(db: sqlite3.Connection, estudiante_id: int) -> list[InteresOut]:
    return [
        InteresOut(
            id=f["id"],
            texto=f["texto"],
            meta=DataItemMeta(origen="declarado", creado_en=f["modificado_en"]),
        )
        for f in perfil_repo.list_intereses(db, estudiante_id)
    ]


def build_objetivos(db: sqlite3.Connection, estudiante_id: int) -> list[ObjetivoOut]:
    return [
        ObjetivoOut(
            id=f["id"],
            titulo=f["titulo"],
            descripcion=f["descripcion"],
            estado=f["estado"],
            competencias=[
                CompetenciaRefOut(id=c["id"], codigo=c["codigo"], nombre=c["nombre"])
                for c in perfil_repo.competencias_de_objetivo(db, f["id"])
            ],
            meta=DataItemMeta(
                origen="declarado", creado_en=f["creado_en"], modificado_en=f["modificado_en"], estado=f["estado"]
            ),
        )
        for f in perfil_repo.list_objetivos(db, estudiante_id)
    ]


def build_necesidades(db: sqlite3.Connection, estudiante_id: int) -> list[NecesidadFuncionalOut]:
    return [
        NecesidadFuncionalOut(
            codigo=f["codigo"],
            etiqueta=f["etiqueta"],
            meta=DataItemMeta(origen="declarado", creado_en=f["actualizado_en"]),
        )
        for f in perfil_repo.list_necesidades(db, estudiante_id)
    ]


def autoevaluacion_out(f: sqlite3.Row) -> AutoevaluacionOut:
    global_ = f["resultado_id"] is not None
    return AutoevaluacionOut(
        id=f["id"],
        matricula_id=f["matricula_id"],
        ambito="global" if global_ else "asignatura",
        resultado_id=f["resultado_id"] if global_ else f["resultado_asignatura_id"],
        codigo=f["codigo_global"] if global_ else None,
        texto=f["texto_global"] if global_ else f["texto_propio"],
        meta=DataItemMeta(origen="autoevaluado", creado_en=f["autoevaluado_en"]),
    )


def build_autoevaluaciones(db: sqlite3.Connection, estudiante_id: int) -> list[AutoevaluacionOut]:
    return [autoevaluacion_out(f) for f in perfil_repo.list_autoevaluaciones(db, estudiante_id)]


def build_visibilidad(db: sqlite3.Connection, estudiante_id: int) -> dict[str, bool]:
    """Las cuatro categorias opcionales; todas ``False`` salvo activacion explicita."""
    guardada = perfil_repo.get_visibilidad(db, estudiante_id)
    return {c: bool(guardada.get(c, 0)) for c in CATEGORIAS_OPCIONALES}


# ---------------------------------------------------------------------- perfil completo


def get_student_profile(db: sqlite3.Connection, estudiante_id: int) -> StudentProfileOut:
    usuario = usuario_repo.get_by_id(db, estudiante_id)
    if usuario is None or usuario["rol"] != "estudiante":
        raise no_encontrado()

    academico = get_academic(db, estudiante_id)
    experiencias = build_experiences(db, perfil_repo.list_experiencias(db, estudiante_id))
    declaradas = build_declaradas(db, estudiante_id)
    acreditadas = build_acreditadas(db, estudiante_id)
    inferidas = build_inferidas(db, estudiante_id)
    intereses = build_intereses(db, estudiante_id)
    objetivos = build_objetivos(db, estudiante_id)
    disponibilidad = build_disponibilidad(db, estudiante_id)
    preferencias = build_preferencias(db, estudiante_id)
    necesidades = build_necesidades(db, estudiante_id)

    ausencias: list[str] = []
    if not academico.matriculas:
        ausencias.append(MSG_SIN_EXPEDIENTE)
    if not experiencias:
        ausencias.append(MSG_SIN_EXPERIENCIAS)
    if not acreditadas:
        ausencias.append(MSG_SIN_ACREDITADAS)

    return StudentProfileOut(
        estudiante=UsuarioOut(id=usuario["id"], nombre_demo=usuario["nombre_demo"], rol=usuario["rol"]),
        academico=academico,
        experiencias=experiencias,
        competencias_declaradas=declaradas,
        competencias_acreditadas=acreditadas,
        competencias_inferidas=inferidas,
        intereses=intereses,
        objetivos=objetivos,
        disponibilidad=disponibilidad,
        preferencias_aprendizaje=preferencias,
        necesidades_funcionales=necesidades,
        autoevaluaciones=build_autoevaluaciones(db, estudiante_id),
        conflictos=conflict_service.list_conflicts(db, estudiante_id),
        visibilidad=build_visibilidad(db, estudiante_id),
        ausencias=ausencias,
    )
