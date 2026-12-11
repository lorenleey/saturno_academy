"""Pruebas del seed de los perfiles de Daniel y Pablo (tarea 2.11).

Verifica el criterio de finalizacion: Pablo (y Daniel) tienen una fila en
`competencia_estudiante` con origen='inferida', estado_inferencia='pendiente',
grado_confianza='bajo' y una fila asociada en `inferencia_evidencia`.

Requisitos: REQ-06, REQ-07; Escenarios C, G.
"""

from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_escenario_cg import (
    CODIGO_COMPETENCIA_DANIEL,
    CODIGO_COMPETENCIA_PABLO,
    CODIGO_REGLA_DANIEL,
    CODIGO_REGLA_PABLO,
    ErrorSeedEscenarioCG,
    seed_escenario_cg,
)
from app.db.seed_taxonomia_prototipo import seed_taxonomia_prototipo
from app.db.seed_usuarios_sinteticos import seed_usuarios_sinteticos

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_SINTETICO_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "sintetico"

EXPLICACION_PABLO = (
    "Inferida porque declaraste un proyecto web personal. "
    "Confianza bajo: 1 evidencia, 0 verificadas."
)


@pytest.fixture()
def conn_con_taxonomia_y_usuarios():
    """Devuelve `(conn, estudiante_d_id, estudiante_f_id)`."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)
    seed_taxonomia_prototipo(connection)
    resumen = seed_usuarios_sinteticos(connection, seeds_dir=SEEDS_SINTETICO_DIR)
    yield (
        connection,
        resumen.ids_por_clave["estudiante_d"],
        resumen.ids_por_clave["estudiante_f"],
    )
    connection.close()


@pytest.fixture()
def sembrado(conn_con_taxonomia_y_usuarios):
    conn, d_id, f_id = conn_con_taxonomia_y_usuarios
    resumen = seed_escenario_cg(conn, d_id, f_id)
    conn.commit()
    return conn, d_id, f_id, resumen


def _filas_competencia(conn, estudiante_id, codigo):
    return conn.execute(
        """
        SELECT ce.*, ie.puntos AS puntos, ie.regla_id AS regla_id
        FROM competencia_estudiante ce
        JOIN competencia c ON c.id = ce.competencia_id
        JOIN inferencia_evidencia ie ON ie.competencia_estudiante_id = ce.id
        WHERE ce.estudiante_id = ? AND c.codigo = ?
        """,
        (estudiante_id, codigo),
    ).fetchall()


@pytest.mark.parametrize(
    "indice,codigo",
    [(1, CODIGO_COMPETENCIA_PABLO), (0, CODIGO_COMPETENCIA_DANIEL)],
)
def test_criterio_de_finalizacion_inferida_pendiente_bajo_con_evidencia(
    sembrado, indice, codigo
):
    conn, d_id, f_id, _ = sembrado
    estudiante_id = (d_id, f_id)[indice]

    filas = _filas_competencia(conn, estudiante_id, codigo)

    assert len(filas) == 1
    fila = filas[0]
    assert fila["origen"] == "inferida"
    assert fila["estado_inferencia"] == "pendiente"
    assert fila["grado_confianza"] == "bajo"


def test_experiencia_de_pablo(sembrado):
    conn, _, f_id, resumen = sembrado

    exp = conn.execute(
        "SELECT * FROM experiencia WHERE estudiante_id = ?", (f_id,)
    ).fetchall()
    assert len(exp) == 1
    assert exp[0]["titulo"] == "Proyecto web personal"
    assert exp[0]["estado_verificacion"] == "declarada"

    temas = conn.execute(
        "SELECT tema FROM experiencia_tema WHERE experiencia_id = ?", (exp[0]["id"],)
    ).fetchall()
    assert [t["tema"] for t in temas] == ["desarrollo_web"]
    assert exp[0]["id"] == resumen.pablo_experiencia_id


def test_explicacion_de_pablo_es_exacta(sembrado):
    conn, _, f_id, _ = sembrado

    filas = _filas_competencia(conn, f_id, CODIGO_COMPETENCIA_PABLO)

    assert filas[0]["explicacion"] == EXPLICACION_PABLO


@pytest.mark.parametrize(
    "indice,codigo,regla",
    [
        (0, CODIGO_COMPETENCIA_DANIEL, CODIGO_REGLA_DANIEL),
        (1, CODIGO_COMPETENCIA_PABLO, CODIGO_REGLA_PABLO),
    ],
)
def test_inferencia_evidencia_referencia_la_regla_correcta(sembrado, indice, codigo, regla):
    conn, d_id, f_id, _ = sembrado
    estudiante_id = (d_id, f_id)[indice]

    filas = _filas_competencia(conn, estudiante_id, codigo)
    regla_fila = conn.execute(
        "SELECT json_extract(criterio_json, '$.regla_codigo') AS codigo "
        "FROM regla_inferencia WHERE id = ?",
        (filas[0]["regla_id"],),
    ).fetchone()

    assert regla_fila["codigo"] == regla
    assert filas[0]["puntos"] == 1


def test_ninguna_competencia_queda_acreditada_ni_confirmada(sembrado):
    conn, d_id, f_id, _ = sembrado

    filas = conn.execute(
        "SELECT origen, estado_inferencia FROM competencia_estudiante "
        "WHERE estudiante_id IN (?, ?)",
        (d_id, f_id),
    ).fetchall()

    assert len(filas) == 2
    for fila in filas:
        assert fila["origen"] != "acreditada"
        assert fila["estado_inferencia"] not in ("confirmada", "acreditada")
        assert fila["estado_inferencia"] == "pendiente"


def test_falla_explicitamente_si_no_se_cargo_la_taxonomia():
    connection = get_connection(":memory:")
    try:
        run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
        resumen = seed_usuarios_sinteticos(connection, seeds_dir=SEEDS_SINTETICO_DIR)

        with pytest.raises(ErrorSeedEscenarioCG):
            seed_escenario_cg(
                connection,
                resumen.ids_por_clave["estudiante_d"],
                resumen.ids_por_clave["estudiante_f"],
            )
    finally:
        connection.close()
