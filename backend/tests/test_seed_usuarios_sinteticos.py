"""Pruebas del seed de usuarios y asignaciones sinteticas (tarea 2.7).

Ejecuta `seed_usuarios_sinteticos` sobre una BD SQLite en memoria con las
migraciones 001-007 ya aplicadas (solo se necesita la 001, pero se
aplican todas para reflejar el entorno real) y verifica el criterio de
finalizacion EXACTO de la tarea: una consulta sobre `asignacion` muestra
6 asignaciones de Mentor 1 y 1 de Mentor 2, todas `activa=1`.

Requisitos: REQ-01, REQ-20, REQ-23.
"""

from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations
from app.db.seed_usuarios_sinteticos import (
    ErrorSeedUsuariosSinteticos,
    seed_usuarios_sinteticos,
)

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"
SEEDS_DIR = Path(__file__).resolve().parent.parent.parent / "seeds" / "sintetico"

NOMBRES_ESTUDIANTES_ESPERADOS = {
    "estudiante_a": "Lucía",
    "estudiante_b": "Marcos",
    "estudiante_c": "Sofía",
    "estudiante_d": "Daniel",
    "estudiante_e": "Elena",
    "estudiante_f": "Pablo",
    "estudiante_g": "Irene",
}


@pytest.fixture()
def conn():
    """Conexion en memoria con las migraciones 001-007 ya aplicadas."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    assert all(r.applied for r in resultados)
    yield connection
    connection.close()


def test_seed_usuarios_sinteticos_sobre_bd_en_memoria(conn):
    """El loader se aplica sin error sobre una BD con solo la migracion 001 necesaria."""
    resumen = seed_usuarios_sinteticos(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    assert resumen.total_mentores == 2
    assert resumen.total_estudiantes == 7
    assert resumen.total_asignaciones == 7


def test_dos_mentores_y_siete_estudiantes_sinteticos_insertados(conn):
    """Mentor 1, Mentor 2 y los Estudiantes A-G, todos `es_sintetico=1`."""
    seed_usuarios_sinteticos(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    mentores = conn.execute(
        "SELECT nombre_demo, es_sintetico FROM usuario WHERE rol = 'mentor' ORDER BY id"
    ).fetchall()
    estudiantes = conn.execute(
        "SELECT nombre_demo, es_sintetico FROM usuario WHERE rol = 'estudiante' ORDER BY id"
    ).fetchall()

    assert [m["nombre_demo"] for m in mentores] == ["Mentor 1", "Mentor 2"]
    assert all(m["es_sintetico"] == 1 for m in mentores)

    nombres_estudiantes = {e["nombre_demo"] for e in estudiantes}
    assert nombres_estudiantes == set(NOMBRES_ESTUDIANTES_ESPERADOS.values())
    assert all(e["es_sintetico"] == 1 for e in estudiantes)


def test_criterio_de_finalizacion_seis_asignaciones_mentor1_una_mentor2_activas(conn):
    """Criterio de finalizacion EXACTO de la tarea 2.7."""
    seed_usuarios_sinteticos(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    filas = conn.execute(
        """
        SELECT um.nombre_demo AS mentor, COUNT(*) AS total, SUM(a.activa) AS total_activas
        FROM asignacion a
        JOIN usuario um ON um.id = a.mentor_id
        GROUP BY um.nombre_demo
        ORDER BY um.nombre_demo
        """
    ).fetchall()

    por_mentor = {f["mentor"]: (f["total"], f["total_activas"]) for f in filas}

    assert por_mentor == {"Mentor 1": (6, 6), "Mentor 2": (1, 1)}


def test_mentor_2_no_esta_asignado_a_ningun_estudiante_distinto_de_marcos(conn):
    """Ningun otro cruce: Mentor 2 solo ve a Marcos (Estudiante B)."""
    seed_usuarios_sinteticos(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    estudiantes_de_mentor_2 = conn.execute(
        """
        SELECT ue.nombre_demo
        FROM asignacion a
        JOIN usuario um ON um.id = a.mentor_id
        JOIN usuario ue ON ue.id = a.estudiante_id
        WHERE um.nombre_demo = 'Mentor 2'
        """
    ).fetchall()

    assert [f["nombre_demo"] for f in estudiantes_de_mentor_2] == ["Marcos"]


def test_mentor_1_asignado_exactamente_a_a_c_d_e_f_g(conn):
    """Mentor 1 ve a Lucía, Sofía, Daniel, Elena, Pablo e Irene (no a Marcos)."""
    seed_usuarios_sinteticos(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    estudiantes_de_mentor_1 = conn.execute(
        """
        SELECT ue.nombre_demo
        FROM asignacion a
        JOIN usuario um ON um.id = a.mentor_id
        JOIN usuario ue ON ue.id = a.estudiante_id
        WHERE um.nombre_demo = 'Mentor 1'
        """
    ).fetchall()

    nombres = {f["nombre_demo"] for f in estudiantes_de_mentor_1}
    assert nombres == {"Lucía", "Sofía", "Daniel", "Elena", "Pablo", "Irene"}
    assert "Marcos" not in nombres


def test_ids_por_clave_del_resumen_permite_referenciar_a_cada_persona(conn):
    """El resumen expone `clave -> id` para que los seeds 2.8-2.12 puedan usarlo."""
    resumen = seed_usuarios_sinteticos(conn, seeds_dir=SEEDS_DIR)
    conn.commit()

    assert set(resumen.ids_por_clave) == {"mentor_1", "mentor_2", *NOMBRES_ESTUDIANTES_ESPERADOS}

    fila_pablo = conn.execute(
        "SELECT nombre_demo FROM usuario WHERE id = ?",
        (resumen.ids_por_clave["estudiante_f"],),
    ).fetchone()
    assert fila_pablo["nombre_demo"] == "Pablo"


def test_falla_explicitamente_si_falta_el_yaml(conn, tmp_path):
    """Sin `usuarios_asignaciones.yaml` en el directorio de seeds, falla de forma explícita."""
    seeds_dir_vacio = tmp_path / "sintetico_vacio"
    seeds_dir_vacio.mkdir()

    with pytest.raises(ErrorSeedUsuariosSinteticos):
        seed_usuarios_sinteticos(conn, seeds_dir=seeds_dir_vacio)


def test_falla_si_falta_un_estudiante(conn, tmp_path):
    """Si el YAML no define los 7 Estudiantes A-G exactos, falla."""
    seeds_dir_incompleto = tmp_path / "sintetico_incompleto"
    seeds_dir_incompleto.mkdir()
    (seeds_dir_incompleto / "usuarios_asignaciones.yaml").write_text(
        """
usuarios:
  mentores:
    - clave: mentor_1
      nombre_demo: "Mentor 1"
    - clave: mentor_2
      nombre_demo: "Mentor 2"
  estudiantes:
    - clave: estudiante_a
      nombre_demo: "Lucía"
asignaciones:
  - mentor: mentor_1
    estudiante: estudiante_a
    activa: true
""",
        encoding="utf-8",
    )

    with pytest.raises(ErrorSeedUsuariosSinteticos):
        seed_usuarios_sinteticos(conn, seeds_dir=seeds_dir_incompleto)


def test_falla_si_mentor_2_tiene_una_asignacion_cruzada_inesperada(conn, tmp_path):
    """Si Mentor 2 queda asignado a alguien distinto de B, falla (ningun otro cruce)."""
    seeds_dir_cruzado = tmp_path / "sintetico_cruzado"
    seeds_dir_cruzado.mkdir()
    base = (SEEDS_DIR / "usuarios_asignaciones.yaml").read_text(encoding="utf-8")
    cruzado = base.replace(
        "  - mentor: mentor_2\n    estudiante: estudiante_b\n    activa: true\n",
        "  - mentor: mentor_2\n    estudiante: estudiante_b\n    activa: true\n"
        "  - mentor: mentor_2\n    estudiante: estudiante_a\n    activa: true\n",
    )
    assert cruzado != base  # la sustitucion encontro el bloque esperado
    (seeds_dir_cruzado / "usuarios_asignaciones.yaml").write_text(cruzado, encoding="utf-8")

    with pytest.raises(ErrorSeedUsuariosSinteticos):
        seed_usuarios_sinteticos(conn, seeds_dir=seeds_dir_cruzado)
