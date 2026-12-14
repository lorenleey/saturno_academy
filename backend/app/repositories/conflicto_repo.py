"""Acceso a datos de ``conflicto_competencia`` (SQL parametrizado)."""

from __future__ import annotations

import sqlite3

from app.repositories.base import execute, fetch_all, fetch_one

_SELECT = (
    "SELECT cc.id, cc.estado, cc.detectado_en, cc.revisado_en, cc.competencia_id, "
    "c.codigo AS competencia_codigo, c.nombre AS competencia_nombre, "
    "cc.declarada_id, cc.acreditada_id, d.nivel AS nivel_declarado, a.nivel AS nivel_acreditado "
    "FROM conflicto_competencia cc "
    "JOIN competencia c ON c.id = cc.competencia_id "
    "JOIN competencia_estudiante d ON d.id = cc.declarada_id "
    "JOIN competencia_estudiante a ON a.id = cc.acreditada_id "
)


def list_conflictos(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(conn, _SELECT + "WHERE cc.estudiante_id = ? ORDER BY cc.id", (estudiante_id,))


def get_conflicto(conn: sqlite3.Connection, estudiante_id: int, conflicto_id: int) -> sqlite3.Row | None:
    return fetch_one(conn, _SELECT + "WHERE cc.id = ? AND cc.estudiante_id = ?", (conflicto_id, estudiante_id))


def declarada_de(conn: sqlite3.Connection, estudiante_id: int, competencia_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT id, nivel FROM competencia_estudiante WHERE estudiante_id = ? AND competencia_id = ? "
        "AND origen = 'declarada'",
        (estudiante_id, competencia_id),
    )


def acreditada_con_evidencia(conn: sqlite3.Connection, estudiante_id: int, competencia_id: int) -> sqlite3.Row | None:
    """Acreditada vigente: solo cuenta si tiene una evidencia de competencia asociada."""
    return fetch_one(
        conn,
        "SELECT ce.id, ce.nivel FROM competencia_estudiante ce "
        "JOIN acreditacion ac ON ac.competencia_estudiante_id = ce.id "
        "JOIN evidencia ev ON ev.id = ac.evidencia_id AND ev.tipo_evidencia = 'de_competencia' "
        "WHERE ce.estudiante_id = ? AND ce.competencia_id = ? AND ce.origen = 'acreditada' LIMIT 1",
        (estudiante_id, competencia_id),
    )


def conflicto_de(conn: sqlite3.Connection, declarada_id: int, acreditada_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT id, estado FROM conflicto_competencia WHERE declarada_id = ? AND acreditada_id = ?",
        (declarada_id, acreditada_id),
    )


def insert_conflicto(
    conn: sqlite3.Connection, estudiante_id: int, competencia_id: int, declarada_id: int, acreditada_id: int, ahora: str
) -> int:
    cur = execute(
        conn,
        "INSERT INTO conflicto_competencia (estudiante_id, competencia_id, declarada_id, acreditada_id, estado, detectado_en) "
        "VALUES (?, ?, ?, ?, 'pendiente', ?)",
        (estudiante_id, competencia_id, declarada_id, acreditada_id, ahora),
    )
    return cur.lastrowid


def reabrir(conn: sqlite3.Connection, conflicto_id: int, ahora: str) -> None:
    execute(
        conn,
        "UPDATE conflicto_competencia SET estado = 'pendiente', revisado_en = NULL, detectado_en = ? WHERE id = ?",
        (ahora, conflicto_id),
    )


def marcar_revisado(conn: sqlite3.Connection, conflicto_id: int, ahora: str) -> None:
    execute(
        conn,
        "UPDATE conflicto_competencia SET estado = 'revisado_por_estudiante', revisado_en = ? WHERE id = ?",
        (ahora, conflicto_id),
    )


def delete_de_competencia(conn: sqlite3.Connection, estudiante_id: int, competencia_id: int) -> None:
    execute(
        conn,
        "DELETE FROM conflicto_competencia WHERE estudiante_id = ? AND competencia_id = ?",
        (estudiante_id, competencia_id),
    )
