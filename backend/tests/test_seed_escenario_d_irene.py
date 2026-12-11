"""Pruebas del seed de necesidades funcionales de Irene, Escenario D (tarea 2.12).

Criterio de finalizacion EXACTO: la consulta muestra exactamente los dos
codigos para Irene y ninguna fila de texto libre asociada.

Requisitos: REQ-13, REQ-14, REQ-27; Escenario D.
"""

from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_escenario_d_irene import (
    CODIGOS_NECESIDADES_IRENE,
    ErrorSeedEscenarioDIrene,
    seed_escenario_d_irene,
)
from app.db.seed_usuarios_sinteticos import seed_usuarios_sinteticos

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_SINTETICO_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "sintetico"


@pytest.fixture()
def conn_con_usuarios():
    """BD en memoria con migraciones + usuarios sinteticos. Devuelve `(conn, estudiante_g_id)`."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)
    resumen = seed_usuarios_sinteticos(connection, seeds_dir=SEEDS_SINTETICO_DIR)
    yield connection, resumen.ids_por_clave["estudiante_g"]
    connection.close()


def test_exactamente_dos_codigos_para_irene(conn_con_usuarios):
    conn, g_id = conn_con_usuarios

    resumen = seed_escenario_d_irene(conn, g_id)
    conn.commit()

    codigos = [
        f["codigo"]
        for f in conn.execute(
            "SELECT codigo FROM necesidad_funcional WHERE estudiante_id = ? ORDER BY codigo",
            (g_id,),
        ).fetchall()
    ]
    assert codigos == ["objetivos_pequenos", "recordatorios_frecuentes"]
    assert set(codigos) == set(CODIGOS_NECESIDADES_IRENE)
    assert resumen.total_necesidades == 2


def test_no_hay_columnas_de_texto_libre_en_necesidad_funcional(conn_con_usuarios):
    conn, g_id = conn_con_usuarios

    seed_escenario_d_irene(conn, g_id)

    columnas = {f["name"] for f in conn.execute("PRAGMA table_info(necesidad_funcional)")}
    assert columnas == {"estudiante_id", "codigo", "actualizado_en"}


def test_visibilidad_necesidades_funcionales_desactivada(conn_con_usuarios):
    conn, g_id = conn_con_usuarios

    seed_escenario_d_irene(conn, g_id)

    filas = conn.execute(
        "SELECT categoria, visible_mentor FROM visibilidad_categoria WHERE estudiante_id = ?",
        (g_id,),
    ).fetchall()
    assert [(f["categoria"], f["visible_mentor"]) for f in filas] == [
        ("necesidades_funcionales", 0)
    ]


def test_sin_historial_ni_otras_tablas_de_contexto(conn_con_usuarios):
    conn, g_id = conn_con_usuarios

    seed_escenario_d_irene(conn, g_id)

    for tabla in (
        "experiencia",
        "competencia_estudiante",
        "objetivo",
        "disponibilidad",
        "preferencia_aprendizaje",
        "historial_version",
    ):
        n = conn.execute(
            f"SELECT COUNT(*) AS n FROM {tabla} WHERE estudiante_id = ?", (g_id,)
        ).fetchone()["n"]
        assert n == 0, tabla


def test_falla_explicitamente_con_codigo_inexistente(conn_con_usuarios):
    conn, g_id = conn_con_usuarios
    conn.execute("DELETE FROM catalogo_necesidad WHERE codigo = 'objetivos_pequenos'")

    with pytest.raises(ErrorSeedEscenarioDIrene):
        seed_escenario_d_irene(conn, g_id)

    n = conn.execute("SELECT COUNT(*) AS n FROM necesidad_funcional").fetchone()["n"]
    assert n == 0
