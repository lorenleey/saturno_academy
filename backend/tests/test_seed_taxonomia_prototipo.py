"""Pruebas del seed de la taxonomía del prototipo y reglas de inferencia (tarea 2.5).

Ejecuta `seed_taxonomia_prototipo` sobre una BD SQLite en memoria con las
migraciones 001-007 ya aplicadas (solo se necesita la 003, pero se
aplican todas para reflejar el entorno real) y verifica el criterio de
finalización de la tarea: la consulta SQL lista las competencias del
prototipo (entre 12 y 15, incluidas `Desarrollo_Web` y
`Gestión_de_proyectos`) y al menos 2 reglas `regla_inferencia` activas,
incluida `R-WEB-01` con los parámetros exactos del ejemplo trabajado de
`design.md` (Escenario G).

Requisitos: REQ-30 (AC5), RN-05, RN-25.
"""

import json
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_taxonomia_prototipo import (
    ErrorSeedTaxonomiaPrototipo,
    seed_taxonomia_prototipo,
)

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "prototipo"


@pytest.fixture()
def conn():
    """Conexión en memoria con las migraciones 001-007 ya aplicadas."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)
    yield connection
    connection.close()


def test_seed_taxonomia_prototipo_sobre_bd_en_memoria(conn):
    """El loader se aplica sin error sobre una BD con solo la migración 003 necesaria."""
    resumen = seed_taxonomia_prototipo(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    assert 12 <= resumen.total_competencias <= 15
    assert resumen.total_reglas_inferencia >= 2


def test_competencias_del_prototipo_entre_12_y_15_incluidas_desarrollo_web_y_gestion_proyectos(
    conn,
):
    """Criterio de finalización: lista de competencias del prototipo (12-15)."""
    seed_taxonomia_prototipo(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        "SELECT codigo, nombre, ambito FROM competencia ORDER BY codigo"
    ).fetchall()

    assert 12 <= len(filas) <= 15
    assert all(f["ambito"] == "prototipo" for f in filas)

    codigos = {f["codigo"] for f in filas}
    assert "Desarrollo_Web" in codigos
    assert "Gestión_de_proyectos" in codigos


def test_al_menos_dos_reglas_de_inferencia_activas(conn):
    """Criterio de finalización: al menos 2 reglas `regla_inferencia` activas."""
    seed_taxonomia_prototipo(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    total_activas = conn.execute(
        "SELECT COUNT(*) FROM regla_inferencia WHERE activa = 1"
    ).fetchone()[0]

    assert total_activas >= 2


def test_regla_r_web_01_coincide_con_el_ejemplo_trabajado_de_design(conn):
    """R-WEB-01: fuente_tipo='experiencia', tema='desarrollo_web', peso=1, activa."""
    seed_taxonomia_prototipo(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    fila = conn.execute(
        """
        SELECT ri.fuente_tipo, ri.criterio_json, ri.peso, ri.activa, c.codigo AS competencia
        FROM regla_inferencia ri
        JOIN competencia c ON c.id = ri.competencia_id
        WHERE json_extract(ri.criterio_json, '$.regla_codigo') = 'R-WEB-01'
        """
    ).fetchone()

    assert fila is not None, "No se encontró la regla R-WEB-01"
    assert fila["fuente_tipo"] == "experiencia"
    assert json.loads(fila["criterio_json"])["tema"] == "desarrollo_web"
    assert fila["competencia"] == "Desarrollo_Web"
    assert fila["peso"] == 1
    assert fila["activa"] == 1


def test_al_menos_una_regla_para_gestion_de_proyectos(conn):
    """Criterio de la tarea: al menos una regla sustenta la competencia Gestión_de_proyectos."""
    seed_taxonomia_prototipo(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    total = conn.execute(
        """
        SELECT COUNT(*)
        FROM regla_inferencia ri
        JOIN competencia c ON c.id = ri.competencia_id
        WHERE c.codigo = 'Gestión_de_proyectos' AND ri.activa = 1
        """
    ).fetchone()[0]

    assert total >= 1


def test_no_inserta_filas_en_asignatura_competencia(conn):
    """La tarea 2.5 es independiente del catálogo real: no toca `asignatura_competencia`."""
    seed_taxonomia_prototipo(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM asignatura_competencia").fetchone()[0]
    assert total == 0


def test_falla_explicitamente_si_falta_el_yaml(conn, tmp_path):
    """Sin `taxonomia.yaml` en el directorio de seeds, falla de forma explícita."""
    seeds_dir_vacio = tmp_path / "prototipo_vacio"
    seeds_dir_vacio.mkdir()

    with pytest.raises(ErrorSeedTaxonomiaPrototipo):
        seed_taxonomia_prototipo(conn, seeds_dir=seeds_dir_vacio)


def test_falla_si_faltan_competencias_obligatorias(conn, tmp_path):
    """Si el YAML no incluye 'Desarrollo_Web' o 'Gestión_de_proyectos', falla."""
    seeds_dir_incompleto = tmp_path / "prototipo_incompleto"
    seeds_dir_incompleto.mkdir()
    (seeds_dir_incompleto / "taxonomia.yaml").write_text(
        """
competencias:
%s
reglas_inferencia:
  - id_regla: R-X-01
    version: 1
    fuente_tipo: experiencia
    criterio:
      tema: x
    competencia: Competencia_1
    peso: 1
    activa: true
  - id_regla: R-X-02
    version: 1
    fuente_tipo: experiencia
    criterio:
      tema: y
    competencia: Competencia_2
    peso: 1
    activa: true
"""
        % "\n".join(
            f"  - codigo: Competencia_{i}\n    nombre: Competencia_{i}"
            for i in range(1, 13)
        ),
        encoding="utf-8",
    )

    with pytest.raises(ErrorSeedTaxonomiaPrototipo):
        seed_taxonomia_prototipo(conn, seeds_dir=seeds_dir_incompleto)
