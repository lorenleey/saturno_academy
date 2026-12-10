"""Pruebas de la migracion 001: usuarios y asignaciones.

Cubre la tarea 1.5: la migracion se aplica sin error sobre una BD en
memoria y las restricciones de design.md (`CHECK rol`, triggers de rol en
`asignacion`, `UNIQUE(mentor_id, estudiante_id)`) se cumplen.
"""

import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"


@pytest.fixture()
def conn():
    """Conexion en memoria con la migracion 001 ya aplicada."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert any(
        r.version == "001_usuarios_asignaciones" and r.applied for r in resultados
    )
    yield connection
    connection.close()


def test_migracion_se_aplica_sin_error(conn):
    """Tras aplicar la migracion existen las tres tablas esperadas."""
    tablas = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }

    assert {"usuario", "asignacion", "perfil_estudiante"} <= tablas


def test_insertar_usuario_con_rol_valido(conn):
    """Insertar un usuario con `rol` en ('estudiante', 'mentor') funciona."""
    conn.execute(
        "INSERT INTO usuario (nombre_demo, rol) VALUES ('Pablo', 'estudiante')"
    )
    conn.execute("INSERT INTO usuario (nombre_demo, rol) VALUES ('Mentor 1', 'mentor')")
    conn.commit()

    filas = conn.execute("SELECT nombre_demo, rol FROM usuario ORDER BY id").fetchall()
    assert [dict(fila) for fila in filas] == [
        {"nombre_demo": "Pablo", "rol": "estudiante"},
        {"nombre_demo": "Mentor 1", "rol": "mentor"},
    ]


def test_insertar_usuario_con_rol_invalido_falla_por_check(conn):
    """Un `rol` fuera de ('estudiante', 'mentor') debe fallar por CHECK."""
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO usuario (nombre_demo, rol) VALUES ('Impostor', 'admin')"
        )


def test_insertar_usuario_no_sintetico_falla_por_check(conn):
    """`es_sintetico` distinto de 1 debe fallar por CHECK (REQ-01, REQ-23)."""
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO usuario (nombre_demo, rol, es_sintetico) "
            "VALUES ('Real', 'estudiante', 0)"
        )


def test_asignacion_valida_se_inserta(conn):
    """Una asignacion mentor->estudiante con roles correctos se inserta."""
    conn.execute("INSERT INTO usuario (id, nombre_demo, rol) VALUES (1, 'Mentor 1', 'mentor')")
    conn.execute(
        "INSERT INTO usuario (id, nombre_demo, rol) VALUES (2, 'Pablo', 'estudiante')"
    )
    conn.execute(
        "INSERT INTO asignacion (mentor_id, estudiante_id) VALUES (1, 2)"
    )
    conn.commit()

    fila = conn.execute("SELECT mentor_id, estudiante_id, activa FROM asignacion").fetchone()
    assert dict(fila) == {"mentor_id": 1, "estudiante_id": 2, "activa": 1}


def test_asignacion_con_roles_invertidos_falla_por_trigger(conn):
    """`mentor_id` debe ser un usuario con rol=mentor, no al reves."""
    conn.execute("INSERT INTO usuario (id, nombre_demo, rol) VALUES (1, 'Mentor 1', 'mentor')")
    conn.execute(
        "INSERT INTO usuario (id, nombre_demo, rol) VALUES (2, 'Pablo', 'estudiante')"
    )

    with pytest.raises(sqlite3.IntegrityError):
        # Roles invertidos: mentor_id apunta a un estudiante.
        conn.execute("INSERT INTO asignacion (mentor_id, estudiante_id) VALUES (2, 1)")


def test_asignacion_duplicada_falla_por_unique(conn):
    """`UNIQUE(mentor_id, estudiante_id)` impide duplicar la asignacion."""
    conn.execute("INSERT INTO usuario (id, nombre_demo, rol) VALUES (1, 'Mentor 1', 'mentor')")
    conn.execute(
        "INSERT INTO usuario (id, nombre_demo, rol) VALUES (2, 'Pablo', 'estudiante')"
    )
    conn.execute("INSERT INTO asignacion (mentor_id, estudiante_id) VALUES (1, 2)")
    conn.commit()

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO asignacion (mentor_id, estudiante_id) VALUES (1, 2)")


def test_perfil_estudiante_referencia_usuario_existente(conn):
    """`perfil_estudiante.usuario_id` acepta un usuario existente."""
    conn.execute(
        "INSERT INTO usuario (id, nombre_demo, rol) VALUES (1, 'Pablo', 'estudiante')"
    )
    conn.execute("INSERT INTO perfil_estudiante (usuario_id) VALUES (1)")
    conn.commit()

    fila = conn.execute(
        "SELECT usuario_id, graph_version FROM perfil_estudiante"
    ).fetchone()
    assert dict(fila) == {"usuario_id": 1, "graph_version": 0}


def test_perfil_estudiante_con_usuario_inexistente_falla_por_fk(conn):
    """`perfil_estudiante.usuario_id` debe existir en `usuario` (FK)."""
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO perfil_estudiante (usuario_id) VALUES (999)")
