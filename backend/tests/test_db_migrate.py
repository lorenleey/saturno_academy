"""Pruebas del gestor de conexion SQLite y del runner de migraciones.

Cubre la tarea 1.4: PRAGMAs aplicados en `app.db.connection` y el
comportamiento idempotente de `app.db.migrate.run_migrations`.
"""

from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations


@pytest.fixture()
def conn():
    connection = get_connection(":memory:")
    yield connection
    connection.close()


def test_pragmas_aplicados(conn):
    """`get_connection` debe activar foreign_keys y secure_delete."""
    foreign_keys = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    secure_delete = conn.execute("PRAGMA secure_delete").fetchone()[0]

    assert foreign_keys == 1
    assert secure_delete == 1


def test_runner_sobre_bd_vacia_sin_migraciones(conn, tmp_path):
    """Ejecutar el runner sobre un directorio sin migraciones no falla."""
    vacio = tmp_path / "migrations_vacio"
    vacio.mkdir()

    resultados = run_migrations(conn, migrations_dir=vacio)

    assert resultados == []


def test_runner_aplica_migraciones_en_orden_y_registra(conn, tmp_path):
    """El runner aplica los `.sql` en orden numerico y los registra."""
    migrations_dir = tmp_path / "migrations"
    migrations_dir.mkdir()
    (migrations_dir / "001_crear_tabla.sql").write_text(
        "CREATE TABLE ejemplo (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL);",
        encoding="utf-8",
    )
    (migrations_dir / "002_insertar_fila.sql").write_text(
        "INSERT INTO ejemplo (nombre) VALUES ('primero');",
        encoding="utf-8",
    )

    resultados = run_migrations(conn, migrations_dir=migrations_dir)

    assert [(r.version, r.applied) for r in resultados] == [
        ("001_crear_tabla", True),
        ("002_insertar_fila", True),
    ]

    fila = conn.execute("SELECT nombre FROM ejemplo").fetchone()
    assert fila["nombre"] == "primero"

    versiones_registradas = {
        row[0] for row in conn.execute("SELECT version FROM schema_migrations")
    }
    assert versiones_registradas == {"001_crear_tabla", "002_insertar_fila"}


def test_runner_es_idempotente(conn, tmp_path):
    """Volver a ejecutar el runner no reaplica migraciones ya registradas."""
    migrations_dir = tmp_path / "migrations"
    migrations_dir.mkdir()
    (migrations_dir / "001_crear_tabla.sql").write_text(
        "CREATE TABLE contador (id INTEGER PRIMARY KEY);",
        encoding="utf-8",
    )

    primera_pasada = run_migrations(conn, migrations_dir=migrations_dir)
    segunda_pasada = run_migrations(conn, migrations_dir=migrations_dir)

    assert [(r.version, r.applied) for r in primera_pasada] == [
        ("001_crear_tabla", True)
    ]
    assert [(r.version, r.applied) for r in segunda_pasada] == [
        ("001_crear_tabla", False)
    ]

    # La tabla `contador` solo debe haberse creado una vez (sin error de
    # "table already exists" en la segunda pasada).
    total = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='contador'"
    ).fetchone()[0]
    assert total == 1


def test_runner_sobre_migrations_dir_real_no_falla():
    """Aplicar las migraciones reales de `backend/app/db/migrations/` no falla.

    Desde la tarea 1.5 el directorio ya no esta vacio (incluye
    `001_usuarios_asignaciones.sql`), por lo que esta prueba verifica que
    el runner las aplica todas sin error, en lugar de asumir una lista
    vacia.
    """
    migrations_dir = (
        Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
    )
    conn = get_connection(":memory:")
    try:
        resultados = run_migrations(conn, migrations_dir=migrations_dir)
    finally:
        conn.close()

    assert all(resultado.applied for resultado in resultados)
    assert "001_usuarios_asignaciones" in {r.version for r in resultados}
