"""Lecturas del perfil del estudiante (SQL parametrizado).

Todas las consultas filtran por ``estudiante_id``: el servicio siempre pasa el
id del usuario autenticado (o el estudiante ya autorizado para el mentor).
"""

from __future__ import annotations

import sqlite3

from app.repositories.base import fetch_all, fetch_one, fetch_value, placeholders


def list_matriculas(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT m.id, m.estado, m.nota, m.creditos, m.creditos_estado, m.fecha, "
        "a.id AS asignatura_id, a.codigo, a.nombre, a.curso, a.cuatrimestre, a.tipologia, "
        "a.ects, a.ects_estado "
        "FROM matricula m JOIN asignatura a ON a.id = m.asignatura_id "
        "WHERE m.estudiante_id = ? ORDER BY a.curso IS NULL, a.curso, a.semestre_inicio, a.nombre, m.id",
        (estudiante_id,),
    )


def get_perfil_estudiante(conn: sqlite3.Connection, estudiante_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT expediente_actualizado_en, perfil_actualizado_en, graph_version "
        "FROM perfil_estudiante WHERE usuario_id = ?",
        (estudiante_id,),
    )


# ----------------------------------------------------------------- experiencias


def list_experiencias(
    conn: sqlite3.Connection, estudiante_id: int, limit: int | None = None, offset: int = 0
) -> list[sqlite3.Row]:
    sql = (
        "SELECT id, tipo, titulo, descripcion, fecha_inicio, fecha_fin, estado_verificacion, "
        "creado_en, modificado_en FROM experiencia WHERE estudiante_id = ? ORDER BY id"
    )
    if limit is None:
        return fetch_all(conn, sql, (estudiante_id,))
    return fetch_all(conn, sql + " LIMIT ? OFFSET ?", (estudiante_id, limit, offset))


def count_experiencias(conn: sqlite3.Connection, estudiante_id: int) -> int:
    return fetch_value(
        conn, "SELECT COUNT(*) FROM experiencia WHERE estudiante_id = ?", (estudiante_id,), default=0
    )


def get_experiencia(conn: sqlite3.Connection, estudiante_id: int, experiencia_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT id, tipo, titulo, descripcion, fecha_inicio, fecha_fin, estado_verificacion, "
        "creado_en, modificado_en FROM experiencia WHERE id = ? AND estudiante_id = ?",
        (experiencia_id, estudiante_id),
    )


def temas_por_experiencia(conn: sqlite3.Connection, ids: list[int]) -> dict[int, list[str]]:
    if not ids:
        return {}
    filas = fetch_all(
        conn,
        f"SELECT experiencia_id, tema FROM experiencia_tema WHERE experiencia_id IN ({placeholders(len(ids))}) "
        "ORDER BY tema",
        ids,
    )
    out: dict[int, list[str]] = {i: [] for i in ids}
    for f in filas:
        out[f["experiencia_id"]].append(f["tema"])
    return out


def evidencias_por_experiencia(conn: sqlite3.Connection, ids: list[int]) -> dict[int, list[sqlite3.Row]]:
    if not ids:
        return {}
    filas = fetch_all(
        conn,
        "SELECT id, experiencia_id, titulo, fecha, archivo_ref, creado_en FROM evidencia "
        f"WHERE tipo_evidencia = 'de_experiencia' AND experiencia_id IN ({placeholders(len(ids))}) "
        "ORDER BY id",
        ids,
    )
    out: dict[int, list[sqlite3.Row]] = {i: [] for i in ids}
    for f in filas:
        out[f["experiencia_id"]].append(f)
    return out


# ----------------------------------------------------------------- competencias


def list_competencias_estudiante(
    conn: sqlite3.Connection, estudiante_id: int, origen: str
) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT ce.id, ce.competencia_id, c.codigo AS competencia_codigo, c.nombre AS competencia_nombre, "
        "ce.nivel, ce.estado_inferencia, ce.grado_confianza, ce.explicacion, ce.nuevas_evidencias, "
        "ce.fecha_origen, ce.modificado_en "
        "FROM competencia_estudiante ce JOIN competencia c ON c.id = ce.competencia_id "
        "WHERE ce.estudiante_id = ? AND ce.origen = ? ORDER BY ce.id",
        (estudiante_id, origen),
    )


def list_acreditadas(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    """Acreditadas CON su evidencia de competencia (inner join: sin evidencia no se muestra)."""
    return fetch_all(
        conn,
        "SELECT ce.id, ce.competencia_id, c.codigo AS competencia_codigo, c.nombre AS competencia_nombre, "
        "ce.nivel, ce.fecha_origen, ce.modificado_en, ac.fecha_obtencion, "
        "ev.id AS evidencia_id, ev.subtipo AS evidencia_subtipo, ev.titulo AS evidencia_titulo, "
        "ev.fecha AS evidencia_fecha "
        "FROM competencia_estudiante ce "
        "JOIN competencia c ON c.id = ce.competencia_id "
        "JOIN acreditacion ac ON ac.competencia_estudiante_id = ce.id "
        "JOIN evidencia ev ON ev.id = ac.evidencia_id AND ev.tipo_evidencia = 'de_competencia' "
        "WHERE ce.estudiante_id = ? AND ce.origen = 'acreditada' ORDER BY ce.id, ev.id",
        (estudiante_id,),
    )


def list_evidencias_academicas(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT id, titulo, fecha FROM evidencia WHERE estudiante_id = ? AND tipo_evidencia = 'academica' "
        "ORDER BY id",
        (estudiante_id,),
    )


def list_evidencias_sustentantes(conn: sqlite3.Connection, competencia_estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT tipo_fuente, fuente_id, puntos, incorporada_en, revisada FROM inferencia_evidencia "
        "WHERE competencia_estudiante_id = ? ORDER BY incorporada_en, tipo_fuente, fuente_id",
        (competencia_estudiante_id,),
    )


def titulo_fuente(conn: sqlite3.Connection, tipo_fuente: str, fuente_id: int) -> str | None:
    """Titulo legible de una evidencia sustentante (polimorfica por ``tipo_fuente``)."""
    if tipo_fuente == "asignatura":
        return fetch_value(conn, "SELECT nombre FROM asignatura WHERE id = ?", (fuente_id,))
    if tipo_fuente == "experiencia":
        return fetch_value(conn, "SELECT titulo FROM experiencia WHERE id = ?", (fuente_id,))
    if tipo_fuente == "evidencia_experiencia":
        return fetch_value(conn, "SELECT titulo FROM evidencia WHERE id = ?", (fuente_id,))
    return None


# ----------------------------------------------------------------- informacion temporal


def list_intereses(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn, "SELECT id, texto, modificado_en FROM interes WHERE estudiante_id = ? ORDER BY id", (estudiante_id,)
    )


def list_objetivos(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT id, titulo, descripcion, estado, creado_en, modificado_en FROM objetivo "
        "WHERE estudiante_id = ? ORDER BY id",
        (estudiante_id,),
    )


def competencias_de_objetivo(conn: sqlite3.Connection, objetivo_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT c.id, c.codigo, c.nombre FROM objetivo_competencia oc "
        "JOIN competencia c ON c.id = oc.competencia_id WHERE oc.objetivo_id = ? ORDER BY c.id",
        (objetivo_id,),
    )


def get_disponibilidad(conn: sqlite3.Connection, estudiante_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT horas_semanales, franjas_json, modalidad, carga_deseada, compromisos_simultaneos, "
        "actualizado_en FROM disponibilidad WHERE estudiante_id = ?",
        (estudiante_id,),
    )


def get_preferencias(conn: sqlite3.Connection, estudiante_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT estrategias_json, formato_sesion, actualizado_en FROM preferencia_aprendizaje "
        "WHERE estudiante_id = ?",
        (estudiante_id,),
    )


def primera_version_historial(
    conn: sqlite3.Connection, estudiante_id: int, categoria: str, entidad_id: int
) -> str | None:
    """Fecha ``valido_desde`` de la version mas antigua conservada (fecha de incorporacion)."""
    return fetch_value(
        conn,
        "SELECT MIN(valido_desde) FROM historial_version "
        "WHERE estudiante_id = ? AND categoria = ? AND entidad_id = ?",
        (estudiante_id, categoria, entidad_id),
    )


def list_autoevaluaciones(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    """Autoevaluaciones de resultados de aprendizaje (globales o propios de la guia)."""
    return fetch_all(
        conn,
        "SELECT au.id, au.matricula_id, au.resultado_id, au.resultado_asignatura_id, au.autoevaluado_en, "
        "g.codigo AS codigo_global, g.texto AS texto_global, p.texto AS texto_propio "
        "FROM autoevaluacion_resultado au "
        "LEFT JOIN resultado_aprendizaje g ON g.id = au.resultado_id "
        "LEFT JOIN resultado_asignatura p ON p.id = au.resultado_asignatura_id "
        "WHERE au.estudiante_id = ? ORDER BY au.id",
        (estudiante_id,),
    )


def list_necesidades(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT n.codigo, c.etiqueta, n.actualizado_en FROM necesidad_funcional n "
        "JOIN catalogo_necesidad c ON c.codigo = n.codigo WHERE n.estudiante_id = ? ORDER BY n.codigo",
        (estudiante_id,),
    )


def get_visibilidad(conn: sqlite3.Connection, estudiante_id: int) -> dict[str, int]:
    filas = fetch_all(
        conn,
        "SELECT categoria, visible_mentor FROM visibilidad_categoria WHERE estudiante_id = ?",
        (estudiante_id,),
    )
    return {f["categoria"]: f["visible_mentor"] for f in filas}
