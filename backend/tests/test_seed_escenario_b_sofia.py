"""Pruebas del seed del perfil del Escenario B - Sofía (tarea 2.10).

Ejecuta `seed_escenario_b_sofia` sobre una BD SQLite en memoria con las
migraciones 001-007, `seed_taxonomia_prototipo` (2.5) y
`seed_usuarios_sinteticos` (2.7) ya aplicados, y verifica el criterio de
finalizacion EXACTO de la tarea: una consulta a `disponibilidad` para
Sofía devuelve el valor de 2024-09-10 (3h, fines_de_semana, baja), y
`historial_version` conserva el valor de 2024-01-15 (10h,
mañanas_y_tardes, moderada).

Requisitos: REQ-11, REQ-14, REQ-16; Escenario B.
"""

import json
import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_escenario_b_sofia import (
    CODIGOS_COMPETENCIAS_ACREDITADAS,
    DISPONIBILIDAD_ACTUAL,
    DISPONIBILIDAD_ANTERIOR,
    EXPERIENCIAS,
    ErrorSeedEscenarioBSofia,
    seed_escenario_b_sofia,
)
from app.db.seed_taxonomia_prototipo import seed_taxonomia_prototipo
from app.db.seed_usuarios_sinteticos import seed_usuarios_sinteticos

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_SINTETICO_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "sintetico"


@pytest.fixture()
def conn_con_taxonomia_y_usuarios():
    """BD en memoria con migraciones + taxonomia del prototipo + usuarios
    sinteticos ya cargados.

    Devuelve `(conn, estudiante_c_id)`.
    """
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)

    seed_taxonomia_prototipo(connection)
    resumen_usuarios = seed_usuarios_sinteticos(connection, seeds_dir=SEEDS_SINTETICO_DIR)

    yield connection, resumen_usuarios.ids_por_clave["estudiante_c"]
    connection.close()


def test_seed_escenario_b_sofia_se_aplica_sin_error_e_informa_los_totales(
    conn_con_taxonomia_y_usuarios,
):
    conn, estudiante_c_id = conn_con_taxonomia_y_usuarios

    resumen = seed_escenario_b_sofia(conn, estudiante_c_id)
    conn.commit()

    assert resumen.horas_semanales_version_anterior == 10
    assert resumen.horas_semanales_actual == 3
    assert resumen.total_experiencias == len(EXPERIENCIAS)
    assert resumen.total_competencias_acreditadas == len(CODIGOS_COMPETENCIAS_ACREDITADAS)


def test_criterio_de_finalizacion_disponibilidad_actual_y_version_anterior(
    conn_con_taxonomia_y_usuarios,
):
    """Criterio de finalizacion EXACTO de la tarea 2.10: `disponibilidad`
    devuelve el valor de 2024-09-10 y `historial_version` conserva el de
    2024-01-15."""
    conn, estudiante_c_id = conn_con_taxonomia_y_usuarios

    seed_escenario_b_sofia(conn, estudiante_c_id)
    conn.commit()

    fila_actual = conn.execute(
        """
        SELECT horas_semanales, franjas_json, modalidad, carga_deseada, actualizado_en
        FROM disponibilidad WHERE estudiante_id = ?
        """,
        (estudiante_c_id,),
    ).fetchone()
    assert fila_actual["horas_semanales"] == DISPONIBILIDAD_ACTUAL["horas_semanales"]
    assert json.loads(fila_actual["franjas_json"]) == DISPONIBILIDAD_ACTUAL["franjas"]
    assert fila_actual["carga_deseada"] == DISPONIBILIDAD_ACTUAL["carga_deseada"]
    assert fila_actual["actualizado_en"] == "2024-09-10"

    fila_historial = conn.execute(
        """
        SELECT estudiante_id, categoria, version_n, snapshot_json, valido_desde, valido_hasta
        FROM historial_version
        WHERE estudiante_id = ? AND categoria = 'contexto_disponibilidad'
        """,
        (estudiante_c_id,),
    ).fetchone()
    assert fila_historial is not None
    snapshot = json.loads(fila_historial["snapshot_json"])
    assert snapshot["horas_semanales"] == DISPONIBILIDAD_ANTERIOR["horas_semanales"] == 10
    assert snapshot["franjas"] == DISPONIBILIDAD_ANTERIOR["franjas"] == ["mañanas", "tardes"]
    assert snapshot["carga_deseada"] == DISPONIBILIDAD_ANTERIOR["carga_deseada"] == "moderada"
    assert fila_historial["valido_desde"] == "2024-01-15"
    assert fila_historial["valido_hasta"] == "2024-09-10"


def test_sofia_tiene_3_experiencias(conn_con_taxonomia_y_usuarios):
    conn, estudiante_c_id = conn_con_taxonomia_y_usuarios

    seed_escenario_b_sofia(conn, estudiante_c_id)
    conn.commit()

    filas = conn.execute(
        "SELECT tipo, titulo FROM experiencia WHERE estudiante_id = ?",
        (estudiante_c_id,),
    ).fetchall()

    assert len(filas) == 3
    tipos = {fila["tipo"] for fila in filas}
    assert tipos == {"laboral", "proyecto", "voluntariado"}


def test_sofia_tiene_5_competencias_acreditadas_con_evidencia_y_acreditacion(
    conn_con_taxonomia_y_usuarios,
):
    conn, estudiante_c_id = conn_con_taxonomia_y_usuarios

    seed_escenario_b_sofia(conn, estudiante_c_id)
    conn.commit()

    filas = conn.execute(
        """
        SELECT ce.id AS competencia_estudiante_id, c.codigo AS codigo,
               e.id AS evidencia_id, e.tipo_evidencia AS tipo_evidencia,
               a.competencia_estudiante_id AS acreditacion_competencia_estudiante_id,
               a.evidencia_id AS acreditacion_evidencia_id
        FROM competencia_estudiante ce
        JOIN competencia c ON c.id = ce.competencia_id
        JOIN acreditacion a ON a.competencia_estudiante_id = ce.id
        JOIN evidencia e ON e.id = a.evidencia_id
        WHERE ce.estudiante_id = ? AND ce.origen = 'acreditada'
        """,
        (estudiante_c_id,),
    ).fetchall()

    assert len(filas) == len(CODIGOS_COMPETENCIAS_ACREDITADAS)
    codigos = {fila["codigo"] for fila in filas}
    assert codigos == set(CODIGOS_COMPETENCIAS_ACREDITADAS)
    for fila in filas:
        assert fila["tipo_evidencia"] == "de_competencia"
        assert fila["acreditacion_competencia_estudiante_id"] == fila["competencia_estudiante_id"]
        assert fila["acreditacion_evidencia_id"] == fila["evidencia_id"]


def test_falla_explicitamente_si_falta_una_competencia_de_la_taxonomia():
    """Sin la taxonomia cargada, el loader falla en vez de insertar una
    acreditacion sobre una competencia inexistente."""
    estudiante_c_id = 1

    connection = get_connection(":memory:")
    try:
        resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
        assert all(r.applied for r in resultados)
        connection.execute(
            "INSERT INTO usuario (id, nombre_demo, rol) VALUES (1, 'Sofía', 'estudiante')"
        )

        with pytest.raises(ErrorSeedEscenarioBSofia):
            seed_escenario_b_sofia(connection, estudiante_c_id)
    finally:
        connection.close()
