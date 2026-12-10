"""Pruebas del seed del expediente del Escenario F - Elena (tarea 2.9).

Ejecuta `seed_escenario_f_elena` sobre una BD SQLite en memoria con las
migraciones 001-007, `seed_catalogo_real` (2.2) y
`seed_usuarios_sinteticos` (2.7) ya aplicados, y verifica el criterio de
finalizacion EXACTO de la tarea: la suma de `matricula.creditos` de
Elena (Estudiante E) es 30, con `creditos_estado='coincide_catalogo'` en
todas sus filas, y 0 filas en `experiencia`, `competencia_estudiante`
(origen declarada/inferida) y `objetivo` para ella.

Requisitos: REQ-02, REQ-24; Escenario F.
"""

import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_catalogo_real import seed_catalogo_real
from app.db.seed_escenario_f_elena import (
    CODIGOS_ESTUDIANTE_E,
    ErrorSeedEscenarioFElena,
    seed_escenario_f_elena,
)
from app.db.seed_usuarios_sinteticos import seed_usuarios_sinteticos

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_CATALOGO_REAL_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "catalogo_real"
SEEDS_SINTETICO_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "sintetico"


@pytest.fixture()
def conn_con_catalogo_y_usuarios():
    """BD en memoria con migraciones + catalogo real + usuarios sinteticos ya cargados.

    Devuelve `(conn, estudiante_e_id)`.
    """
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)

    seed_catalogo_real(connection, seeds_dir=SEEDS_CATALOGO_REAL_DIR)
    resumen_usuarios = seed_usuarios_sinteticos(connection, seeds_dir=SEEDS_SINTETICO_DIR)

    yield connection, resumen_usuarios.ids_por_clave["estudiante_e"]
    connection.close()


def test_seed_escenario_f_elena_se_aplica_sin_error_e_informa_los_totales(
    conn_con_catalogo_y_usuarios,
):
    conn, estudiante_e_id = conn_con_catalogo_y_usuarios

    resumen = seed_escenario_f_elena(conn, estudiante_e_id)
    conn.commit()

    assert resumen.total_matriculas_estudiante_e == len(CODIGOS_ESTUDIANTE_E)
    assert resumen.total_creditos_estudiante_e == 30
    assert resumen.nota_media_estudiante_e == pytest.approx(7.0)


def test_criterio_de_finalizacion_30_creditos_coincide_catalogo(conn_con_catalogo_y_usuarios):
    """Criterio de finalizacion EXACTO de la tarea 2.9 (parte de creditos)."""
    conn, estudiante_e_id = conn_con_catalogo_y_usuarios

    seed_escenario_f_elena(conn, estudiante_e_id)
    conn.commit()

    fila = conn.execute(
        """
        SELECT SUM(creditos) AS total_creditos,
               SUM(CASE WHEN creditos_estado != 'coincide_catalogo' THEN 1 ELSE 0 END) AS no_coincide
        FROM matricula
        WHERE estudiante_id = ?
        """,
        (estudiante_e_id,),
    ).fetchone()

    assert fila["total_creditos"] == 30
    assert fila["no_coincide"] == 0


def test_criterio_de_finalizacion_sin_experiencias_competencias_ni_objetivos(
    conn_con_catalogo_y_usuarios,
):
    """Criterio de finalizacion EXACTO de la tarea 2.9 (parte de ausencia de datos)."""
    conn, estudiante_e_id = conn_con_catalogo_y_usuarios

    seed_escenario_f_elena(conn, estudiante_e_id)
    conn.commit()

    total_experiencias = conn.execute(
        "SELECT COUNT(*) AS n FROM experiencia WHERE estudiante_id = ?",
        (estudiante_e_id,),
    ).fetchone()["n"]
    total_competencias = conn.execute(
        "SELECT COUNT(*) AS n FROM competencia_estudiante "
        "WHERE estudiante_id = ? AND origen IN ('declarada', 'inferida')",
        (estudiante_e_id,),
    ).fetchone()["n"]
    total_objetivos = conn.execute(
        "SELECT COUNT(*) AS n FROM objetivo WHERE estudiante_id = ?",
        (estudiante_e_id,),
    ).fetchone()["n"]

    assert total_experiencias == 0
    assert total_competencias == 0
    assert total_objetivos == 0


def test_sin_disponibilidad_preferencia_aprendizaje_ni_necesidad_funcional(
    conn_con_catalogo_y_usuarios,
):
    """El Escenario F tambien exige ausencia de contexto (mas alla del criterio de la tarea)."""
    conn, estudiante_e_id = conn_con_catalogo_y_usuarios

    seed_escenario_f_elena(conn, estudiante_e_id)
    conn.commit()

    total_disponibilidad = conn.execute(
        "SELECT COUNT(*) AS n FROM disponibilidad WHERE estudiante_id = ?",
        (estudiante_e_id,),
    ).fetchone()["n"]
    total_preferencia = conn.execute(
        "SELECT COUNT(*) AS n FROM preferencia_aprendizaje WHERE estudiante_id = ?",
        (estudiante_e_id,),
    ).fetchone()["n"]
    total_necesidad = conn.execute(
        "SELECT COUNT(*) AS n FROM necesidad_funcional WHERE estudiante_id = ?",
        (estudiante_e_id,),
    ).fetchone()["n"]

    assert total_disponibilidad == 0
    assert total_preferencia == 0
    assert total_necesidad == 0


def test_elena_cursa_exactamente_las_6_asignaturas_del_escenario_f(conn_con_catalogo_y_usuarios):
    conn, estudiante_e_id = conn_con_catalogo_y_usuarios

    seed_escenario_f_elena(conn, estudiante_e_id)
    conn.commit()

    codigos = {
        fila["codigo"]
        for fila in conn.execute(
            """
            SELECT a.codigo AS codigo
            FROM matricula m
            JOIN asignatura a ON a.id = m.asignatura_id
            WHERE m.estudiante_id = ?
            """,
            (estudiante_e_id,),
        ).fetchall()
    }

    assert codigos == set(CODIGOS_ESTUDIANTE_E)


def test_falla_explicitamente_si_falta_una_asignatura_del_catalogo():
    """Sin el catalogo cargado, el loader falla en vez de insertar matriculas incoherentes."""
    estudiante_e_id = 1

    connection = get_connection(":memory:")
    try:
        resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
        assert all(r.applied for r in resultados)
        connection.execute(
            "INSERT INTO usuario (id, nombre_demo, rol) VALUES (1, 'Elena', 'estudiante')"
        )

        with pytest.raises(ErrorSeedEscenarioFElena):
            seed_escenario_f_elena(connection, estudiante_e_id)
    finally:
        connection.close()
