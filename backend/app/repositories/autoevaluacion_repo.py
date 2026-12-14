"""Autoevaluacion de resultados de aprendizaje (SQL parametrizado)."""

from __future__ import annotations

import sqlite3

from app.repositories.base import execute, fetch_one, fetch_value


def get_matricula(conn: sqlite3.Connection, estudiante_id: int, matricula_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT id, asignatura_id FROM matricula WHERE id = ? AND estudiante_id = ?",
        (matricula_id, estudiante_id),
    )


def resultado_global_de_asignatura(conn: sqlite3.Connection, asignatura_id: int, resultado_id: int) -> bool:
    """El resultado global esta relacionado con la asignatura (documentada o inferida)."""
    return (
        fetch_value(
            conn,
            "SELECT 1 FROM relacion_asignatura_resultado WHERE asignatura_id = ? AND resultado_id = ? LIMIT 1",
            (asignatura_id, resultado_id),
        )
        is not None
    )


def resultado_propio_de_asignatura(conn: sqlite3.Connection, asignatura_id: int, resultado_id: int) -> bool:
    return (
        fetch_value(
            conn,
            "SELECT 1 FROM resultado_asignatura WHERE id = ? AND asignatura_id = ?",
            (resultado_id, asignatura_id),
        )
        is not None
    )


def get_autoevaluacion(
    conn: sqlite3.Connection, estudiante_id: int, matricula_id: int, ambito: str, resultado_id: int
) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT au.id, au.matricula_id, au.resultado_id, au.resultado_asignatura_id, au.autoevaluado_en, "
        "g.codigo AS codigo_global, g.texto AS texto_global, p.texto AS texto_propio "
        "FROM autoevaluacion_resultado au "
        "LEFT JOIN resultado_aprendizaje g ON g.id = au.resultado_id "
        "LEFT JOIN resultado_asignatura p ON p.id = au.resultado_asignatura_id "
        "WHERE au.estudiante_id = ? AND au.matricula_id = ? AND "
        "((? = 'global' AND au.resultado_id = ?) OR (? = 'asignatura' AND au.resultado_asignatura_id = ?))",
        (estudiante_id, matricula_id, ambito, resultado_id, ambito, resultado_id),
    )


def insert_autoevaluacion(
    conn: sqlite3.Connection, estudiante_id: int, matricula_id: int, ambito: str, resultado_id: int, ahora: str
) -> int:
    global_ = ambito == "global"
    cur = execute(
        conn,
        "INSERT INTO autoevaluacion_resultado (estudiante_id, matricula_id, resultado_id, resultado_asignatura_id, autoevaluado_en) "
        "VALUES (?, ?, ?, ?, ?)",
        (estudiante_id, matricula_id, resultado_id if global_ else None, None if global_ else resultado_id, ahora),
    )
    return cur.lastrowid


def delete_autoevaluacion(conn: sqlite3.Connection, autoevaluacion_id: int) -> None:
    execute(conn, "DELETE FROM autoevaluacion_resultado WHERE id = ?", (autoevaluacion_id,))
