"""Repositorio del catalogo oficial UFV (solo lectura, SQL parametrizado)."""

from __future__ import annotations

import sqlite3

from app.repositories.base import fetch_all, fetch_one, fetch_value

_COLUMNAS_FUENTE = (
    "f.id AS fuente_id, f.codigo_fuente AS fuente_codigo, f.tipo AS fuente_tipo, "
    "f.url AS fuente_url, f.version_academica AS fuente_version_academica, "
    "f.fecha_documento AS fuente_fecha_documento, f.fecha_consulta AS fuente_fecha_consulta, "
    "f.metodo_verificacion AS fuente_metodo_verificacion"
)


def get_degree(conn: sqlite3.Connection, grado_id: int | None = None) -> sqlite3.Row | None:
    """Grado con su fuente. Sin ``grado_id``, el primero (el prototipo tiene uno)."""
    sql = (
        f"SELECT g.id, g.nombre, g.institucion, g.ubicacion, g.url_oficial, g.ects_totales, "
        f"g.duracion_anios, g.modalidad, g.idioma, {_COLUMNAS_FUENTE} "
        "FROM grado g JOIN fuente_catalogo f ON f.id = g.fuente_id "
    )
    if grado_id is None:
        return fetch_one(conn, sql + "ORDER BY g.id LIMIT 1")
    return fetch_one(conn, sql + "WHERE g.id = ?", (grado_id,))


def _where_asignaturas(
    grado_id: int | None,
    curso: int | None,
    cuatrimestre: str | None,
    semestre: int | None,
    tipologia: str | None,
) -> tuple[str, list]:
    condiciones: list[str] = []
    params: list = []
    if grado_id is not None:
        condiciones.append("a.grado_id = ?")
        params.append(grado_id)
    if curso is not None:
        condiciones.append("a.curso = ?")
        params.append(curso)
    if cuatrimestre is not None:
        condiciones.append("a.cuatrimestre = ?")
        params.append(cuatrimestre)
    if semestre is not None:
        # Una asignatura anual coincide con los dos semestres de su curso (REQ-29 AC11).
        condiciones.append("a.semestre_inicio <= ? AND a.semestre_fin >= ?")
        params.extend([semestre, semestre])
    if tipologia is not None:
        condiciones.append("a.tipologia = ?")
        params.append(tipologia)
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    return where, params


def list_subjects(
    conn: sqlite3.Connection,
    *,
    grado_id: int | None,
    curso: int | None,
    cuatrimestre: str | None,
    semestre: int | None,
    tipologia: str | None,
    limit: int,
    offset: int,
) -> list[sqlite3.Row]:
    where, params = _where_asignaturas(grado_id, curso, cuatrimestre, semestre, tipologia)
    return fetch_all(
        conn,
        "SELECT a.id, a.grado_id, a.codigo, a.nombre, a.curso, a.cuatrimestre, a.semestre_inicio, "
        "a.semestre_fin, a.ects, a.tipologia, a.idioma, a.curso_atribucion, a.codigo_estado, "
        "a.curso_estado, a.cuatrimestre_estado, a.ects_estado, a.tipologia_estado, a.idioma_estado, "
        f"a.version_academica, {_COLUMNAS_FUENTE} "
        "FROM asignatura a JOIN fuente_catalogo f ON f.id = a.fuente_id "
        f"{where} "
        "ORDER BY a.curso IS NULL, a.curso, a.semestre_inicio, a.nombre, a.id LIMIT ? OFFSET ?",
        [*params, limit, offset],
    )


def count_subjects(
    conn: sqlite3.Connection,
    *,
    grado_id: int | None,
    curso: int | None,
    cuatrimestre: str | None,
    semestre: int | None,
    tipologia: str | None,
) -> int:
    where, params = _where_asignaturas(grado_id, curso, cuatrimestre, semestre, tipologia)
    return fetch_value(conn, f"SELECT COUNT(*) FROM asignatura a {where}", params, default=0)


# ----------------------------------------------------------------------------
# Resultados de aprendizaje
# ----------------------------------------------------------------------------


def list_global_outcomes(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Resultados globales oficiales (CONT, HAB, COMP) con su fuente."""
    return fetch_all(
        conn,
        "SELECT r.id, r.codigo, r.tipo, r.texto, r.estado, r.fecha_documento, "
        f"{_COLUMNAS_FUENTE} "
        "FROM resultado_aprendizaje r JOIN fuente_catalogo f ON f.id = r.fuente_id "
        "ORDER BY CASE r.tipo WHEN 'CONT' THEN 0 WHEN 'HAB' THEN 1 ELSE 2 END, "
        "CAST(SUBSTR(r.codigo, LENGTH(r.tipo) + 1) AS INTEGER)",
    )


def list_own_outcomes(
    conn: sqlite3.Connection, asignatura_id: int | None, asignatura_codigo: str | None
) -> list[sqlite3.Row]:
    """Resultados propios de la guia docente (no son resultados globales)."""
    condiciones: list[str] = []
    params: list = []
    if asignatura_id is not None:
        condiciones.append("a.id = ?")
        params.append(asignatura_id)
    if asignatura_codigo is not None:
        condiciones.append("a.codigo = ?")
        params.append(asignatura_codigo)
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    return fetch_all(
        conn,
        "SELECT p.id, p.texto, p.orden, p.revision_manual, a.id AS asignatura_id, "
        "a.codigo AS asignatura_codigo, a.nombre AS asignatura_nombre, "
        f"{_COLUMNAS_FUENTE.replace('f.id AS fuente_id', 'p.fuente_id AS fuente_id')} "
        "FROM resultado_asignatura p JOIN asignatura a ON a.id = p.asignatura_id "
        "LEFT JOIN fuente_catalogo f ON f.id = p.fuente_id "
        f"{where} ORDER BY a.codigo, p.orden, p.id",
        params,
    )


def _where_relaciones(
    asignatura_id: int | None, asignatura_codigo: str | None, origen: str | None
) -> tuple[str, list]:
    condiciones: list[str] = []
    params: list = []
    if asignatura_id is not None:
        condiciones.append("rel.asignatura_id = ?")
        params.append(asignatura_id)
    if asignatura_codigo is not None:
        condiciones.append("a.codigo = ?")
        params.append(asignatura_codigo)
    if origen is not None:
        condiciones.append("rel.origen = ?")
        params.append(origen)
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    return where, params


def list_relations(
    conn: sqlite3.Connection,
    *,
    asignatura_id: int | None,
    asignatura_codigo: str | None,
    origen: str | None,
    limit: int,
    offset: int,
) -> list[sqlite3.Row]:
    where, params = _where_relaciones(asignatura_id, asignatura_codigo, origen)
    return fetch_all(
        conn,
        "SELECT rel.id, rel.origen, rel.metodo_vinculo, rel.revision_manual, "
        "a.id AS asignatura_id, a.codigo AS asignatura_codigo, a.nombre AS asignatura_nombre, "
        "g.id AS resultado_global_id, p.id AS resultado_propio_id, "
        "g.codigo AS resultado_codigo, g.tipo AS resultado_tipo, g.texto AS resultado_texto, "
        "g.estado AS resultado_estado, p.texto AS resultado_propio_texto, "
        f"{_COLUMNAS_FUENTE.replace('f.id AS fuente_id', 'rel.fuente_id AS fuente_id')} "
        "FROM relacion_asignatura_resultado rel "
        "JOIN asignatura a ON a.id = rel.asignatura_id "
        "LEFT JOIN resultado_aprendizaje g ON g.id = rel.resultado_id "
        "LEFT JOIN resultado_asignatura p ON p.id = rel.resultado_asignatura_id "
        "LEFT JOIN fuente_catalogo f ON f.id = rel.fuente_id "
        f"{where} "
        "ORDER BY a.curso IS NULL, a.curso, a.semestre_inicio, a.codigo, rel.id LIMIT ? OFFSET ?",
        [*params, limit, offset],
    )


def count_relations(
    conn: sqlite3.Connection,
    *,
    asignatura_id: int | None,
    asignatura_codigo: str | None,
    origen: str | None,
) -> int:
    where, params = _where_relaciones(asignatura_id, asignatura_codigo, origen)
    return fetch_value(
        conn,
        "SELECT COUNT(*) FROM relacion_asignatura_resultado rel "
        f"JOIN asignatura a ON a.id = rel.asignatura_id {where}",
        params,
        default=0,
    )
