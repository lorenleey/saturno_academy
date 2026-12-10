"""Pruebas del seed del catalogo real: grado y asignaturas 1o-3o (tarea 2.2).

Ejecuta `seed_catalogo_real` sobre una BD SQLite en memoria con las
migraciones 001-007 ya aplicadas y verifica el criterio de finalizacion
de la tarea: 34 asignaturas verificadas y 180 ECTS en 1o-3o curso, y
COMP1 con `estado='pendiente_de_verificar'`.

Requisitos: REQ-29 (AC1-AC4, AC6-AC8), RN-22, RN-23.
"""

from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_catalogo_real import (
    ErrorSeedCatalogoReal,
    seed_catalogo_real,
)

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "catalogo_real"


@pytest.fixture()
def conn():
    """Conexion en memoria con las migraciones 001-007 ya aplicadas."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)
    yield connection
    connection.close()


def test_seed_catalogo_real_sobre_bd_en_memoria(conn):
    """El loader se aplica sin error e informa los totales esperados."""
    resumen = seed_catalogo_real(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    assert resumen.total_asignaturas == 34
    assert resumen.total_resultados == 26


def test_treinta_y_cuatro_asignaturas_verificadas_y_180_ects_en_1o_a_3o(conn):
    """Criterio de finalizacion: 34 asignaturas verificadas, 180 ECTS (1o-3o)."""
    seed_catalogo_real(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    fila = conn.execute(
        """
        SELECT COUNT(*) AS total_asignaturas, SUM(ects) AS total_ects
        FROM asignatura
        WHERE curso BETWEEN 1 AND 3
            AND codigo_estado = 'verificado'
            AND ects_estado = 'verificado'
        """
    ).fetchone()

    assert dict(fila) == {"total_asignaturas": 34, "total_ects": 180}


def test_comp1_queda_pendiente_de_verificar_sin_texto(conn):
    """Criterio de finalizacion: COMP1 con `estado='pendiente_de_verificar'`."""
    seed_catalogo_real(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    fila = conn.execute(
        "SELECT codigo, texto, estado FROM resultado_aprendizaje WHERE codigo = 'COMP1'"
    ).fetchone()

    assert dict(fila) == {"codigo": "COMP1", "texto": None, "estado": "pendiente_de_verificar"}


def test_los_otros_veinticinco_resultados_quedan_verificados_con_texto(conn):
    """El resto de resultados globales (25) quedan verificados y con texto."""
    seed_catalogo_real(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        "SELECT estado, texto FROM resultado_aprendizaje WHERE codigo != 'COMP1'"
    ).fetchall()

    assert len(filas) == 25
    assert all(f["estado"] == "verificado" and f["texto"] for f in filas)


def test_curso_atribucion_guia_docente_1o_2o_maquetacion_plan_3o(conn):
    """1o y 2o curso usan `curso_atribucion='guia_docente'`; 3o, `'maquetacion_plan'`."""
    seed_catalogo_real(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    atribuciones = {
        row["curso"]: row["curso_atribucion"]
        for row in conn.execute(
            "SELECT DISTINCT curso, curso_atribucion FROM asignatura"
        ).fetchall()
    }

    assert atribuciones == {1: "guia_docente", 2: "guia_docente", 3: "maquetacion_plan"}


def test_asignatura_anual_8805_abarca_dos_semestres_consecutivos(conn):
    """8805 (Anual, curso 1) deriva `semestre_inicio=1`, `semestre_fin=2`."""
    seed_catalogo_real(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    fila = conn.execute(
        "SELECT cuatrimestre, semestre_inicio, semestre_fin FROM asignatura WHERE codigo = '8805'"
    ).fetchone()

    assert dict(fila) == {"cuatrimestre": "anual", "semestre_inicio": 1, "semestre_fin": 2}


def test_fuente_catalogo_f1_y_f2_quedan_registradas(conn):
    """Se registran las filas de `fuente_catalogo` para F1 y F2."""
    seed_catalogo_real(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        "SELECT codigo_fuente, tipo FROM fuente_catalogo ORDER BY codigo_fuente"
    ).fetchall()

    assert [dict(f) for f in filas] == [
        {"codigo_fuente": "F1", "tipo": "plan"},
        {"codigo_fuente": "F2", "tipo": "resultados_grado"},
    ]


def test_falla_explicitamente_si_falta_el_csv_de_asignaturas(conn, tmp_path):
    """Sin `asignaturas.csv` en el directorio de seeds, falla de forma explicita."""
    seeds_dir_vacio = tmp_path / "catalogo_real_vacio"
    seeds_dir_vacio.mkdir()
    (seeds_dir_vacio / "resultados_aprendizaje.csv").write_text(
        "codigo,texto\nCONT1,Texto de prueba\n", encoding="utf-8"
    )

    with pytest.raises(ErrorSeedCatalogoReal):
        seed_catalogo_real(conn, seeds_dir=seeds_dir_vacio)
