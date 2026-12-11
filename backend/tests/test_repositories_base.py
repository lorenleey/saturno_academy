"""Pruebas de los helpers de repositorio y de usuario_repo (tarea 3.7)."""

from __future__ import annotations

import sqlite3

import pytest

from app.db.connection import get_connection
from app.repositories import base, usuario_repo


@pytest.fixture()
def conn(seeded_db_path):
    c = get_connection(seeded_db_path)
    try:
        yield c
    finally:
        c.close()


def test_get_by_id_devuelve_una_fila_con_parametros(conn):
    fila = usuario_repo.get_by_id(conn, 3)
    assert fila is not None
    assert fila["nombre_demo"] == "Lucía"
    assert fila["rol"] == "estudiante"


def test_get_by_id_inexistente_devuelve_none(conn):
    assert usuario_repo.get_by_id(conn, 99999) is None


def test_un_valor_malicioso_viaja_como_parametro_y_no_como_sql(conn):
    malicioso = "1 OR 1=1; DROP TABLE usuario; --"
    assert usuario_repo.get_by_id(conn, malicioso) is None
    # La tabla sigue intacta
    assert base.fetch_value(conn, "SELECT COUNT(*) FROM usuario") == 9


def test_se_rechaza_sql_con_numero_de_parametros_incoherente(conn):
    with pytest.raises(ValueError):
        base.fetch_one(conn, "SELECT id FROM usuario WHERE id = ?", ())
    with pytest.raises(ValueError):
        base.fetch_all(conn, "SELECT id FROM usuario", (1,))


def test_fetch_value_usa_default_cuando_no_hay_fila(conn):
    assert base.fetch_value(conn, "SELECT id FROM usuario WHERE id = ?", (0,), default=-1) == -1


def test_placeholders():
    assert base.placeholders(3) == "?, ?, ?"
    with pytest.raises(ValueError):
        base.placeholders(0)


def test_rows_to_dicts(conn):
    filas = base.fetch_all(conn, "SELECT id, rol FROM usuario WHERE id IN (?, ?) ORDER BY id", (1, 3))
    assert base.rows_to_dicts(filas) == [
        {"id": 1, "rol": "mentor"},
        {"id": 3, "rol": "estudiante"},
    ]


def test_asignacion_activa_solo_entre_mentor_y_estudiante_asignado(conn):
    assert usuario_repo.has_active_assignment(conn, 1, 3) is True  # Mentor 1 - Lucia
    assert usuario_repo.has_active_assignment(conn, 2, 3) is False  # Mentor 2 - Lucia
    assert usuario_repo.has_active_assignment(conn, 2, 4) is True  # Mentor 2 - Marcos


def test_estudiantes_asignados_paginados(conn):
    assert usuario_repo.count_assigned_students(conn, 1) == 6
    primera = usuario_repo.list_assigned_students(conn, 1, limit=4, offset=0)
    segunda = usuario_repo.list_assigned_students(conn, 1, limit=4, offset=4)
    assert len(primera) == 4 and len(segunda) == 2
    assert [f["nombre_demo"] for f in usuario_repo.list_assigned_students(conn, 2, 50, 0)] == ["Marcos"]


def test_log_de_acceso_guarda_solo_metadatos(conn):
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute(
        "CREATE TABLE acceso_mentor_log (id INTEGER PRIMARY KEY, mentor_id INTEGER, "
        "estudiante_id_solicitado INTEGER, recurso TEXT, resultado TEXT, "
        "fecha TEXT DEFAULT CURRENT_TIMESTAMP)"
    )
    usuario_repo.log_mentor_access(c, 1, 3, "summary", "permitido")
    fila = c.execute("SELECT * FROM acceso_mentor_log").fetchone()
    assert (fila["mentor_id"], fila["estudiante_id_solicitado"], fila["recurso"], fila["resultado"]) == (
        1,
        3,
        "summary",
        "permitido",
    )
