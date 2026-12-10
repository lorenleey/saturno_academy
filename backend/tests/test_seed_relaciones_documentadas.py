"""Pruebas del seed de relaciones documentadas y resultados propios (tarea 2.3).

Ejecuta `seed_relaciones_documentadas` sobre una BD SQLite en memoria con
las migraciones 001-007 y el seed de la tarea 2.2 ya aplicados, y
verifica el criterio de finalizacion de la tarea: las 23 asignaturas de
1o y 2o curso tienen cada una al menos una relacion `documentada` (52
filas en total en `relacion_asignatura_resultado`) y cero relaciones
`documentada` para asignaturas de 3o curso.

Requisitos: REQ-29 (AC9), REQ-30 (AC3), RN-25.
"""

from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_catalogo_real import seed_catalogo_real
from app.db.seed_relaciones_documentadas import (
    CODIGOS_ASIGNATURAS_CON_GUIA,
    ErrorSeedRelacionesDocumentadas,
    seed_relaciones_documentadas,
)

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "catalogo_real"


@pytest.fixture()
def conn():
    """Conexion en memoria con migraciones y seed 2.2 (catalogo real) ya aplicados."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)
    seed_catalogo_real(connection, seeds_dir=SEEDS_DIR)
    connection.commit()
    yield connection
    connection.close()


def test_seed_relaciones_documentadas_sobre_bd_en_memoria(conn):
    """El loader se aplica sin error e informa los totales esperados."""
    resumen = seed_relaciones_documentadas(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    assert resumen.total_fuentes_guia_docente == 23
    assert resumen.total_relaciones == 52
    assert resumen.total_resultados_propios == 7  # 5 (8826) + 1 (8805) + 1 (8807)


def test_veintitres_asignaturas_de_1o_y_2o_tienen_al_menos_una_relacion_documentada(conn):
    """Criterio de finalizacion: 23 asignaturas con >=1 relacion, 52 filas en total."""
    seed_relaciones_documentadas(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        """
        SELECT a.codigo, COUNT(*) AS total
        FROM relacion_asignatura_resultado r
        JOIN asignatura a ON a.id = r.asignatura_id
        WHERE r.origen = 'documentada'
        GROUP BY a.codigo
        """
    ).fetchall()

    por_codigo = {f["codigo"]: f["total"] for f in filas}
    assert set(por_codigo) == set(CODIGOS_ASIGNATURAS_CON_GUIA)
    assert all(total >= 1 for total in por_codigo.values())
    assert sum(por_codigo.values()) == 52


def test_cero_relaciones_documentadas_para_asignaturas_de_3o_curso(conn):
    """Criterio de finalizacion: 0 relaciones `documentada` en 3o curso."""
    seed_relaciones_documentadas(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    fila = conn.execute(
        """
        SELECT COUNT(*) AS total
        FROM relacion_asignatura_resultado r
        JOIN asignatura a ON a.id = r.asignatura_id
        WHERE r.origen = 'documentada' AND a.curso = 3
        """
    ).fetchone()

    assert fila["total"] == 0


def test_8804_tiene_las_cinco_relaciones_del_anexo_a3(conn):
    """8804 (Lógica y Pensamiento Crítico) tiene CONT6, HAB6, HAB8, COMP3, COMP7."""
    seed_relaciones_documentadas(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        """
        SELECT ra.codigo
        FROM relacion_asignatura_resultado r
        JOIN asignatura a ON a.id = r.asignatura_id
        JOIN resultado_aprendizaje ra ON ra.id = r.resultado_id
        WHERE a.codigo = '8804' AND r.origen = 'documentada'
        ORDER BY ra.codigo
        """
    ).fetchall()

    assert sorted(f["codigo"] for f in filas) == ["COMP3", "COMP7", "CONT6", "HAB6", "HAB8"]


def test_8822_y_8825_quedan_con_revision_manual(conn):
    """8822 y 8825 llevan `revision_manual=1` (salvedad del Anexo A.3)."""
    seed_relaciones_documentadas(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        """
        SELECT a.codigo, r.revision_manual
        FROM relacion_asignatura_resultado r
        JOIN asignatura a ON a.id = r.asignatura_id
        WHERE a.codigo IN ('8822', '8825')
        """
    ).fetchall()

    assert len(filas) == 4  # 2 relaciones cada una
    assert all(f["revision_manual"] == 1 for f in filas)


def test_las_demas_relaciones_no_llevan_revision_manual(conn):
    """Solo 8822 y 8825 llevan `revision_manual=1`; el resto, 0."""
    seed_relaciones_documentadas(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        """
        SELECT a.codigo
        FROM relacion_asignatura_resultado r
        JOIN asignatura a ON a.id = r.asignatura_id
        WHERE r.revision_manual = 1
        """
    ).fetchall()

    assert sorted({f["codigo"] for f in filas}) == ["8822", "8825"]


def test_toda_relacion_documentada_tiene_fuente_guia_docente_de_la_misma_asignatura(conn):
    """RN-25: cada relacion `documentada` referencia una guia docente de su propia asignatura."""
    seed_relaciones_documentadas(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    fila = conn.execute(
        """
        SELECT COUNT(*) AS total
        FROM relacion_asignatura_resultado r
        JOIN fuente_catalogo f ON f.id = r.fuente_id
        WHERE r.origen = 'documentada'
            AND f.tipo = 'guia_docente'
            AND f.asignatura_id = r.asignatura_id
        """
    ).fetchone()

    assert fila["total"] == 52


def test_resultados_propios_de_8826_coinciden_literalmente_con_el_anexo_a3(conn):
    """Los 5 resultados propios de 8826 coinciden literalmente con el Anexo A.3."""
    seed_relaciones_documentadas(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        """
        SELECT ra.texto
        FROM resultado_asignatura ra
        JOIN asignatura a ON a.id = ra.asignatura_id
        WHERE a.codigo = '8826'
        ORDER BY ra.orden
        """
    ).fetchall()

    textos = [f["texto"] for f in filas]
    assert textos == [
        "Conoce los fundamentos del aprendizaje automático.",
        "Aprende a aplicar correctamente las técnicas de aprendizaje "
        "automático para obtener resultados fiables y significativos.",
        "Conoce las técnicas más representativas de aprendizaje no "
        "supervisado, y supervisado.",
        "Aplica la técnica de aprendizaje automático adecuada según sea "
        "un problema de clasificación o regresión.",
        "Implementa algoritmos básicos de aprendizaje automático con Python.",
    ]


def test_8805_y_8807_tienen_al_menos_un_resultado_propio(conn):
    """8805 y 8807 tienen al menos un `resultado_asignatura` de ejemplo."""
    seed_relaciones_documentadas(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        """
        SELECT a.codigo, COUNT(*) AS total
        FROM resultado_asignatura ra
        JOIN asignatura a ON a.id = ra.asignatura_id
        WHERE a.codigo IN ('8805', '8807')
        GROUP BY a.codigo
        """
    ).fetchall()

    por_codigo = {f["codigo"]: f["total"] for f in filas}
    assert por_codigo == {"8805": 1, "8807": 1}


def test_falla_explicitamente_si_falta_el_csv_de_relaciones(conn, tmp_path):
    """Sin `relaciones_asignatura_resultado.csv`, falla de forma explicita."""
    seeds_dir_vacio = tmp_path / "catalogo_real_vacio"
    seeds_dir_vacio.mkdir()

    with pytest.raises(ErrorSeedRelacionesDocumentadas):
        seed_relaciones_documentadas(conn, seeds_dir=seeds_dir_vacio)
