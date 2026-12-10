"""Pruebas del seed de expedientes y disponibilidad del Escenario A (tarea 2.8).

Ejecuta `seed_escenario_a` sobre una BD SQLite en memoria con las
migraciones 001-007, `seed_catalogo_real` (2.2) y
`seed_usuarios_sinteticos` (2.7) ya aplicados, y verifica el criterio de
finalizacion EXACTO de la tarea: la suma de `matricula.creditos` de
Lucia (Estudiante A) es 60 y la de Marcos (Estudiante B) es 66, ambos con
`creditos_estado='coincide_catalogo'` en todas sus filas.

Requisitos: REQ-02 (AC5, AC6), REQ-11, RN-23; Escenario A.
"""

import json
import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_catalogo_real import seed_catalogo_real
from app.db.seed_escenario_a import (
    CODIGOS_1_CURSO,
    CODIGOS_ESTUDIANTE_B,
    ErrorSeedEscenarioA,
    seed_escenario_a,
)
from app.db.seed_usuarios_sinteticos import seed_usuarios_sinteticos

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_CATALOGO_REAL_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "catalogo_real"
SEEDS_SINTETICO_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "sintetico"


@pytest.fixture()
def conn_con_catalogo_y_usuarios():
    """BD en memoria con migraciones + catalogo real + usuarios sinteticos ya cargados.

    Devuelve `(conn, estudiante_a_id, estudiante_b_id)`.
    """
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)

    seed_catalogo_real(connection, seeds_dir=SEEDS_CATALOGO_REAL_DIR)
    resumen_usuarios = seed_usuarios_sinteticos(connection, seeds_dir=SEEDS_SINTETICO_DIR)

    yield (
        connection,
        resumen_usuarios.ids_por_clave["estudiante_a"],
        resumen_usuarios.ids_por_clave["estudiante_b"],
    )
    connection.close()


def test_seed_escenario_a_se_aplica_sin_error_e_informa_los_totales(conn_con_catalogo_y_usuarios):
    conn, estudiante_a_id, estudiante_b_id = conn_con_catalogo_y_usuarios

    resumen = seed_escenario_a(conn, estudiante_a_id, estudiante_b_id)
    conn.commit()

    assert resumen.total_matriculas_estudiante_a == len(CODIGOS_1_CURSO)
    assert resumen.total_creditos_estudiante_a == 60
    assert resumen.nota_media_estudiante_a == pytest.approx(7.5)

    assert resumen.total_matriculas_estudiante_b == len(CODIGOS_ESTUDIANTE_B)
    assert resumen.total_creditos_estudiante_b == 66
    assert resumen.nota_media_estudiante_b == pytest.approx(7.3)


def test_criterio_de_finalizacion_60_y_66_creditos_coincide_catalogo(
    conn_con_catalogo_y_usuarios,
):
    """Criterio de finalizacion EXACTO de la tarea 2.8."""
    conn, estudiante_a_id, estudiante_b_id = conn_con_catalogo_y_usuarios

    seed_escenario_a(conn, estudiante_a_id, estudiante_b_id)
    conn.commit()

    fila_a = conn.execute(
        """
        SELECT SUM(creditos) AS total_creditos,
               SUM(CASE WHEN creditos_estado != 'coincide_catalogo' THEN 1 ELSE 0 END) AS no_coincide
        FROM matricula
        WHERE estudiante_id = ?
        """,
        (estudiante_a_id,),
    ).fetchone()
    fila_b = conn.execute(
        """
        SELECT SUM(creditos) AS total_creditos,
               SUM(CASE WHEN creditos_estado != 'coincide_catalogo' THEN 1 ELSE 0 END) AS no_coincide
        FROM matricula
        WHERE estudiante_id = ?
        """,
        (estudiante_b_id,),
    ).fetchone()

    assert fila_a["total_creditos"] == 60
    assert fila_a["no_coincide"] == 0
    assert fila_b["total_creditos"] == 66
    assert fila_b["no_coincide"] == 0


def test_marcos_incluye_estadistica_ii_ademas_del_1o_curso_completo_de_lucia(
    conn_con_catalogo_y_usuarios,
):
    """Marcos cursa las mismas 11 asignaturas de 1o que Lucia mas 8821 (2o curso)."""
    conn, estudiante_a_id, estudiante_b_id = conn_con_catalogo_y_usuarios

    seed_escenario_a(conn, estudiante_a_id, estudiante_b_id)
    conn.commit()

    codigos_a = {
        fila["codigo"]
        for fila in conn.execute(
            """
            SELECT a.codigo AS codigo
            FROM matricula m
            JOIN asignatura a ON a.id = m.asignatura_id
            WHERE m.estudiante_id = ?
            """,
            (estudiante_a_id,),
        ).fetchall()
    }
    codigos_b = {
        fila["codigo"]
        for fila in conn.execute(
            """
            SELECT a.codigo AS codigo
            FROM matricula m
            JOIN asignatura a ON a.id = m.asignatura_id
            WHERE m.estudiante_id = ?
            """,
            (estudiante_b_id,),
        ).fetchall()
    }

    assert codigos_a == set(CODIGOS_1_CURSO)
    assert codigos_b == set(CODIGOS_ESTUDIANTE_B)
    assert codigos_b - codigos_a == {"8821"}


def test_disponibilidad_de_lucia_12_horas_tardes_carga_alta(conn_con_catalogo_y_usuarios):
    conn, estudiante_a_id, estudiante_b_id = conn_con_catalogo_y_usuarios

    seed_escenario_a(conn, estudiante_a_id, estudiante_b_id)
    conn.commit()

    fila = conn.execute(
        "SELECT horas_semanales, franjas_json, carga_deseada FROM disponibilidad WHERE estudiante_id = ?",
        (estudiante_a_id,),
    ).fetchone()

    assert fila["horas_semanales"] == 12
    assert json.loads(fila["franjas_json"]) == ["tardes"]
    assert fila["carga_deseada"] == "alta"


def test_disponibilidad_de_marcos_4_horas_fines_de_semana_carga_baja(conn_con_catalogo_y_usuarios):
    conn, estudiante_a_id, estudiante_b_id = conn_con_catalogo_y_usuarios

    seed_escenario_a(conn, estudiante_a_id, estudiante_b_id)
    conn.commit()

    fila = conn.execute(
        "SELECT horas_semanales, franjas_json, carga_deseada FROM disponibilidad WHERE estudiante_id = ?",
        (estudiante_b_id,),
    ).fetchone()

    assert fila["horas_semanales"] == 4
    assert json.loads(fila["franjas_json"]) == ["fines_de_semana"]
    assert fila["carga_deseada"] == "baja"


def test_falla_explicitamente_si_falta_una_asignatura_del_catalogo(conn_con_catalogo_y_usuarios):
    """Sin el catalogo cargado, el loader falla en vez de insertar matriculas incoherentes."""
    estudiante_a_id, estudiante_b_id = 1, 2

    connection = get_connection(":memory:")
    try:
        resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
        assert all(r.applied for r in resultados)
        connection.execute(
            "INSERT INTO usuario (id, nombre_demo, rol) VALUES (1, 'Lucia', 'estudiante')"
        )
        connection.execute(
            "INSERT INTO usuario (id, nombre_demo, rol) VALUES (2, 'Marcos', 'estudiante')"
        )

        with pytest.raises(ErrorSeedEscenarioA):
            seed_escenario_a(connection, estudiante_a_id, estudiante_b_id)
    finally:
        connection.close()
