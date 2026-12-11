"""Helpers de acceso SQL parametrizado (tarea 3.7, design.md "Capas del backend").

Todos los repositorios usan estos helpers. Los valores del usuario viajan
SIEMPRE como parametros ``?``; nunca se concatenan en el SQL. Los helpers
comprueban que el numero de ``?`` coincide con el de parametros, de modo que
un valor concatenado por error en lugar de pasarse como parametro falle en
las pruebas. (Los SQL con ``IN`` dinamico construyen solo la lista de ``?``
con :func:`placeholders`, nunca valores.)
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from typing import Any

Params = Sequence[Any]


def _validar_sql(sql: str, params: Params) -> None:
    if sql.count("?") != len(params):
        raise ValueError(
            f"El SQL espera {sql.count('?')} parametros y se recibieron {len(params)}"
        )


def fetch_one(conn: sqlite3.Connection, sql: str, params: Params = ()) -> sqlite3.Row | None:
    """Devuelve la primera fila o ``None``."""
    _validar_sql(sql, params)
    return conn.execute(sql, tuple(params)).fetchone()


def fetch_all(conn: sqlite3.Connection, sql: str, params: Params = ()) -> list[sqlite3.Row]:
    """Devuelve todas las filas."""
    _validar_sql(sql, params)
    return conn.execute(sql, tuple(params)).fetchall()


def fetch_value(conn: sqlite3.Connection, sql: str, params: Params = (), default: Any = None) -> Any:
    """Devuelve la primera columna de la primera fila (o ``default``)."""
    fila = fetch_one(conn, sql, params)
    if fila is None or fila[0] is None:
        return default
    return fila[0]


def execute(conn: sqlite3.Connection, sql: str, params: Params = ()) -> sqlite3.Cursor:
    """Ejecuta una sentencia de escritura. El commit lo decide el servicio."""
    _validar_sql(sql, params)
    return conn.execute(sql, tuple(params))


def placeholders(n: int) -> str:
    """``'?, ?, ?'`` para ``n`` parametros (clausulas ``IN``)."""
    if n < 1:
        raise ValueError("placeholders requiere n >= 1")
    return ", ".join("?" for _ in range(n))


def rows_to_dicts(filas: Iterable[sqlite3.Row]) -> list[dict]:
    return [dict(fila) for fila in filas]
