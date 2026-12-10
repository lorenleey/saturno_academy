"""Pruebas del seed de asignaturas solo-F4 (tarea 2.4).

Ejecuta `seed_asignaturas_solo_f4` sobre una BD SQLite en memoria con las
migraciones 001-007 y el grado/asignaturas de la tarea 2.2 ya cargados, y
verifica el criterio de finalizacion de la tarea: ninguna de las 20 filas
tiene `ects_estado='verificado'`.

Requisitos: REQ-29 (AC5, AC6).
"""

from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_asignaturas_solo_f4 import (
    ASIGNATURAS_SOLO_F4,
    ErrorSeedAsignaturasSoloF4,
    seed_asignaturas_solo_f4,
)
from app.db.seed_catalogo_real import seed_catalogo_real

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "catalogo_real"


@pytest.fixture()
def conn():
    """Conexion en memoria con las migraciones aplicadas y el grado de 2.2 cargado."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)
    seed_catalogo_real(connection, seeds_dir=SEEDS_DIR)
    connection.commit()
    yield connection
    connection.close()


def test_lista_tiene_veinte_asignaturas():
    """El Anexo A.1 solo-F4 documenta exactamente 20 asignaturas."""
    assert len(ASIGNATURAS_SOLO_F4) == 20


def test_seed_asignaturas_solo_f4_sobre_bd_en_memoria(conn):
    """El loader se aplica sin error e informa los totales esperados."""
    resumen = seed_asignaturas_solo_f4(conn)
    conn.commit()

    assert resumen.total_asignaturas == 20
    assert resumen.total_con_idioma_verificado == 5


def test_veinte_asignaturas_insertadas_con_nombre_exacto(conn):
    """Las 20 filas quedan insertadas con el nombre exacto del Anexo A.1."""
    seed_asignaturas_solo_f4(conn)
    conn.commit()

    nombres_bd = {
        row["nombre"]
        for row in conn.execute(
            """
            SELECT a.nombre FROM asignatura a
            JOIN fuente_catalogo f ON f.id = a.fuente_id
            WHERE f.codigo_fuente = 'F4'
            """
        ).fetchall()
    }

    assert nombres_bd == {a.nombre for a in ASIGNATURAS_SOLO_F4}
    assert len(nombres_bd) == 20


def test_ninguna_fila_solo_f4_tiene_ects_verificado(conn):
    """Criterio de finalizacion: ninguna fila solo-F4 tiene `ects_estado='verificado'`."""
    seed_asignaturas_solo_f4(conn)
    conn.commit()

    fila = conn.execute(
        """
        SELECT COUNT(*) AS total
        FROM asignatura a
        JOIN fuente_catalogo f ON f.id = a.fuente_id
        WHERE f.codigo_fuente = 'F4' AND a.ects_estado = 'verificado'
        """
    ).fetchone()

    assert fila["total"] == 0


def test_codigo_curso_ects_tipologia_cuatrimestre_quedan_pendientes_de_verificar(conn):
    """`codigo`, `curso`, `ects`, `tipologia` y `cuatrimestre` quedan NULL/pendientes."""
    seed_asignaturas_solo_f4(conn)
    conn.commit()

    filas = conn.execute(
        """
        SELECT codigo, codigo_estado, curso, curso_estado, ects, ects_estado,
               tipologia, tipologia_estado, cuatrimestre, cuatrimestre_estado,
               curso_atribucion
        FROM asignatura a
        JOIN fuente_catalogo f ON f.id = a.fuente_id
        WHERE f.codigo_fuente = 'F4'
        """
    ).fetchall()

    assert len(filas) == 20
    for fila in filas:
        assert fila["codigo"] is None
        assert fila["codigo_estado"] == "pendiente_de_verificar"
        assert fila["curso"] is None
        assert fila["curso_estado"] == "pendiente_de_verificar"
        assert fila["ects"] is None
        assert fila["ects_estado"] == "pendiente_de_verificar"
        assert fila["tipologia"] is None
        assert fila["tipologia_estado"] == "pendiente_de_verificar"
        assert fila["cuatrimestre"] is None
        assert fila["cuatrimestre_estado"] == "pendiente_de_verificar"
        assert fila["curso_atribucion"] is None


def test_exactamente_cinco_con_idioma_verificado_en_ingles(conn):
    """Solo las 5 asignaturas con marca de ingles quedan con `idioma='en'` verificado."""
    seed_asignaturas_solo_f4(conn)
    conn.commit()

    verificadas = conn.execute(
        """
        SELECT nombre, idioma FROM asignatura a
        JOIN fuente_catalogo f ON f.id = a.fuente_id
        WHERE f.codigo_fuente = 'F4' AND a.idioma_estado = 'verificado'
        """
    ).fetchall()
    pendientes = conn.execute(
        """
        SELECT COUNT(*) AS total FROM asignatura a
        JOIN fuente_catalogo f ON f.id = a.fuente_id
        WHERE f.codigo_fuente = 'F4' AND a.idioma_estado = 'pendiente_de_verificar'
        """
    ).fetchone()

    assert len(verificadas) == 5
    assert all(f["idioma"] == "en" for f in verificadas)
    assert {f["nombre"] for f in verificadas} == {
        "Procesamiento de Lenguaje Natural",
        "Procesamiento de Imagen y Visión Artificial",
        "Inteligencia Artificial as a Service",
        "Emprendimiento e Innovación de Empresas de Inteligencia Artificial",
        "Implantación de Sistemas de Inteligencia Artificial",
    }
    assert pendientes["total"] == 15


def test_fuente_catalogo_f4_queda_registrada_como_pagina_grado(conn):
    """Se registra una fila `fuente_catalogo` F4 de tipo `pagina_grado`."""
    seed_asignaturas_solo_f4(conn)
    conn.commit()

    fila = conn.execute(
        "SELECT codigo_fuente, tipo FROM fuente_catalogo WHERE codigo_fuente = 'F4'"
    ).fetchone()

    assert dict(fila) == {"codigo_fuente": "F4", "tipo": "pagina_grado"}


def test_falla_explicitamente_si_no_existe_el_grado_de_2_2():
    """Sin el grado de la tarea 2.2 ya cargado, falla de forma explicita."""
    connection = get_connection(":memory:")
    try:
        run_migrations(connection, migrations_dir=MIGRATIONS_DIR)

        with pytest.raises(ErrorSeedAsignaturasSoloF4):
            seed_asignaturas_solo_f4(connection)
    finally:
        connection.close()
