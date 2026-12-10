"""Pruebas de la migracion 007: historial, trazabilidad y auditoria.

Cubre la tarea 1.11: la migracion se aplica sin error sobre una BD en
memoria (con las migraciones 001, 002, 003, 004 y 005 ya aplicadas) y las
cinco tablas (`historial_version`, `registro_modificacion`,
`registro_eliminacion`, `acceso_mentor_log`, `grafo_proyeccion_estado`)
aceptan una fila minima valida cada una.

La fixture copia a un directorio temporal solo las migraciones 001-005 y
007 (sin la 006, que se desarrolla en paralelo en otra tarea): la 007 no
depende de ninguna de sus tablas, asi que no es necesario esperarla para
probarla de forma aislada.
"""

import shutil
import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations

REAL_MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"

MIGRACIONES_PREVIAS = (
    "001_usuarios_asignaciones.sql",
    "002_catalogo_ufv.sql",
    "003_taxonomia_prototipo.sql",
    "004_expediente_sintetico.sql",
    "005_experiencias_competencias.sql",
)
MIGRACION_007 = "007_historial_trazabilidad.sql"


@pytest.fixture()
def conn(tmp_path):
    """Conexion en memoria con las migraciones 001-005 y 007 aplicadas.

    Deliberadamente no incluye la 006 (en desarrollo en paralelo): la 007
    no debe depender de sus tablas.
    """
    migrations_dir = tmp_path / "migrations"
    migrations_dir.mkdir()
    for nombre in (*MIGRACIONES_PREVIAS, MIGRACION_007):
        shutil.copy(REAL_MIGRATIONS_DIR / nombre, migrations_dir / nombre)

    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=migrations_dir)
    versiones_aplicadas = {r.version for r in resultados if r.applied}
    assert "005_experiencias_competencias" in versiones_aplicadas
    assert "007_historial_trazabilidad" in versiones_aplicadas
    yield connection
    connection.close()


def _crear_estudiante(conn: sqlite3.Connection, nombre: str = "Estudiante Demo") -> int:
    cursor = conn.execute(
        "INSERT INTO usuario (nombre_demo, rol) VALUES (?, 'estudiante')",
        (nombre,),
    )
    return cursor.lastrowid


def _crear_mentor(conn: sqlite3.Connection, nombre: str = "Mentor Demo") -> int:
    cursor = conn.execute(
        "INSERT INTO usuario (nombre_demo, rol) VALUES (?, 'mentor')",
        (nombre,),
    )
    return cursor.lastrowid


def test_migracion_se_aplica_sin_error(conn):
    """Tras aplicar la migracion existen las cinco tablas esperadas."""
    tablas = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }

    assert {
        "historial_version",
        "registro_modificacion",
        "registro_eliminacion",
        "acceso_mentor_log",
        "grafo_proyeccion_estado",
    } <= tablas


def test_historial_version_acepta_fila_minima_valida(conn):
    """`historial_version` acepta una version de un dato temporal."""
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        """
        INSERT INTO historial_version (
            estudiante_id, categoria, entidad_id, version_n, snapshot_json
        ) VALUES (?, 'contexto_disponibilidad', 1, 1, '{"horas_semanales": 10}')
        """,
        (estudiante_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT estudiante_id, categoria, entidad_id, version_n FROM historial_version"
    ).fetchone()
    assert dict(fila) == {
        "estudiante_id": estudiante_id,
        "categoria": "contexto_disponibilidad",
        "entidad_id": 1,
        "version_n": 1,
    }


def test_historial_version_con_categoria_fuera_de_lista_falla_por_check(conn):
    """`historial_version.categoria` solo admite informacion temporal."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO historial_version (
                estudiante_id, categoria, entidad_id, version_n, snapshot_json
            ) VALUES (?, 'necesidades_funcionales', 1, 1, '{}')
            """,
            (estudiante_id,),
        )


def test_historial_version_no_duplica_misma_version_de_la_misma_entidad(conn):
    """`UNIQUE(categoria, entidad_id, version_n)` impide registrar dos veces
    la misma version de la misma entidad."""
    estudiante_id = _crear_estudiante(conn)
    conn.execute(
        """
        INSERT INTO historial_version (
            estudiante_id, categoria, entidad_id, version_n, snapshot_json
        ) VALUES (?, 'intereses', 5, 1, '{}')
        """,
        (estudiante_id,),
    )
    conn.commit()

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO historial_version (
                estudiante_id, categoria, entidad_id, version_n, snapshot_json
            ) VALUES (?, 'intereses', 5, 1, '{}')
            """,
            (estudiante_id,),
        )


def test_registro_modificacion_acepta_fila_minima_valida(conn):
    """`registro_modificacion` solo guarda fecha, categoria y usuario."""
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        "INSERT INTO registro_modificacion (categoria, usuario_id) VALUES ('experiencias', ?)",
        (estudiante_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT categoria, usuario_id FROM registro_modificacion"
    ).fetchone()
    assert dict(fila) == {"categoria": "experiencias", "usuario_id": estudiante_id}


def test_registro_eliminacion_acepta_fila_minima_valida(conn):
    """`registro_eliminacion` solo guarda fecha, categoria y usuario."""
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        "INSERT INTO registro_eliminacion (categoria, usuario_id) VALUES ('intereses', ?)",
        (estudiante_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT categoria, usuario_id FROM registro_eliminacion"
    ).fetchone()
    assert dict(fila) == {"categoria": "intereses", "usuario_id": estudiante_id}


def test_acceso_mentor_log_acepta_fila_minima_valida(conn):
    """`acceso_mentor_log` registra un acceso permitido a un estudiante real."""
    mentor_id = _crear_mentor(conn)
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        """
        INSERT INTO acceso_mentor_log (
            mentor_id, estudiante_id_solicitado, recurso, resultado
        ) VALUES (?, ?, '/mentor/students/summary', 'permitido')
        """,
        (mentor_id, estudiante_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT mentor_id, estudiante_id_solicitado, resultado FROM acceso_mentor_log"
    ).fetchone()
    assert dict(fila) == {
        "mentor_id": mentor_id,
        "estudiante_id_solicitado": estudiante_id,
        "resultado": "permitido",
    }


def test_acceso_mentor_log_registra_denegado_sobre_estudiante_inexistente(conn):
    """`estudiante_id_solicitado` no lleva FK: debe aceptar un id que no
    corresponde a ningun usuario real (REQ-20 AC3, respuesta uniforme)."""
    mentor_id = _crear_mentor(conn)

    conn.execute(
        """
        INSERT INTO acceso_mentor_log (
            mentor_id, estudiante_id_solicitado, recurso, resultado
        ) VALUES (?, 999999, '/mentor/students/999999/summary', 'denegado')
        """,
        (mentor_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT estudiante_id_solicitado, resultado FROM acceso_mentor_log"
    ).fetchone()
    assert dict(fila) == {"estudiante_id_solicitado": 999999, "resultado": "denegado"}


def test_acceso_mentor_log_con_resultado_invalido_falla_por_check(conn):
    """`resultado` fuera de ('permitido', 'denegado') debe fallar por CHECK."""
    mentor_id = _crear_mentor(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO acceso_mentor_log (
                mentor_id, estudiante_id_solicitado, recurso, resultado
            ) VALUES (?, 1, '/mentor/students/1/summary', 'parcial')
            """,
            (mentor_id,),
        )


def test_grafo_proyeccion_estado_acepta_fila_minima_valida(conn):
    """`grafo_proyeccion_estado` acepta una fila por defecto (`pendiente`)."""
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        "INSERT INTO grafo_proyeccion_estado (estudiante_id) VALUES (?)",
        (estudiante_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT estudiante_id, version_proyectada, estado FROM grafo_proyeccion_estado"
    ).fetchone()
    assert dict(fila) == {
        "estudiante_id": estudiante_id,
        "version_proyectada": 0,
        "estado": "pendiente",
    }


def test_grafo_proyeccion_estado_con_estado_invalido_falla_por_check(conn):
    """`estado` fuera de la lista cerrada debe fallar por CHECK."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO grafo_proyeccion_estado (estudiante_id, estado) VALUES (?, 'desconocido')",
            (estudiante_id,),
        )
