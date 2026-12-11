"""Gestor de conexion SQLite para el Sistema 01 (Saturno Academy UFV).

Centraliza la apertura de conexiones a la base de datos SQLite aplicando
los PRAGMAs requeridos por design.md (RN-22, RN-23, RN-26):

- ``PRAGMA foreign_keys = ON``: las claves foraneas se validan siempre.
- ``PRAGMA secure_delete = ON``: sobrescribe con ceros el contenido borrado
  en las paginas de la base (mejor esfuerzo de no recuperabilidad, RN-26).
- Modo WAL (``PRAGMA journal_mode = WAL``): mejora la concurrencia de
  lectura/escritura en el prototipo local.

La ruta de la base de datos se puede configurar con la variable de entorno
``SATURNO_DB_PATH``. Si no se define, se usa ``backend/data/saturno.db``.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

# backend/app/db/connection.py -> backend/
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "saturno.db"


def get_db_path() -> Path:
    """Devuelve la ruta configurada de la base de datos SQLite.

    Lee ``SATURNO_DB_PATH`` del entorno; si no esta definida, usa la ruta
    por defecto dentro de ``backend/data/``.
    """
    env_path = os.environ.get("SATURNO_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_connection(
    db_path: str | Path | None = None, *, check_same_thread: bool = True
) -> sqlite3.Connection:
    """Abre una conexion SQLite con los PRAGMAs requeridos ya aplicados.

    Args:
        db_path: ruta al fichero de base de datos. Si es ``None``, se usa
            :func:`get_db_path`. Se admite ``":memory:"`` para pruebas.
        check_same_thread: la API FastAPI abre la conexion en un hilo del
            pool y la usa en otro (dependencias y endpoints sincronos), por
            lo que la capa web la abre con ``False``. Una conexion nunca se
            comparte entre peticiones concurrentes.

    Returns:
        Una conexion sqlite3 lista para usar, con ``row_factory`` en
        ``sqlite3.Row`` para poder acceder a las columnas por nombre.
    """
    resolved_path: str
    if db_path is None:
        resolved_path = str(get_db_path())
    else:
        resolved_path = str(db_path)

    if resolved_path != ":memory:":
        Path(resolved_path).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(resolved_path, check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA secure_delete = ON")
    # El modo WAL no esta soportado en bases de datos en memoria.
    if resolved_path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")

    return conn
