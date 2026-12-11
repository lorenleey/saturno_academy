"""Dependencias comunes de la API: conexion SQLite por peticion."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

from app.db.connection import get_connection


def get_db() -> Iterator[sqlite3.Connection]:
    """Abre una conexion por peticion y la cierra al terminar.

    La ruta de la base se resuelve en cada peticion (``SATURNO_DB_PATH``), por
    lo que las pruebas pueden apuntar a una base temporal. Si el endpoint
    termina con error, se revierte cualquier cambio sin confirmar.
    """
    conn = get_connection(check_same_thread=False)
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
