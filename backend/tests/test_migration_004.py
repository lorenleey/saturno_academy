"""Pruebas de la migracion 004: expediente sintetico.

Cubre la tarea 1.8: la migracion se aplica sin error sobre una BD en
memoria (con las migraciones 001-003 ya aplicadas) y las restricciones de
design.md se cumplen, en particular:

- `matricula.asignatura_id` debe existir en `asignatura` (FK).
- `matricula.creditos_estado` debe ser coherente con
  `asignatura.ects_estado` (RN-23): si la asignatura tiene ECTS
  verificados, la matricula debe quedar `coincide_catalogo` con
  `creditos = asignatura.ects`; si no, debe quedar `provisional_sintetico`.
- `autoevaluacion_resultado` no tiene FK a `acreditacion` ni a
  `competencia_estudiante` (esas tablas aun no existen) y exige
  exactamente uno de `resultado_id`/`resultado_asignatura_id` (RN-24).
"""

import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"


@pytest.fixture()
def conn():
    """Conexion en memoria con las migraciones 001-004 ya aplicadas."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    versiones_aplicadas = {r.version for r in resultados if r.applied}
    assert "001_usuarios_asignaciones" in versiones_aplicadas
    assert "002_catalogo_ufv" in versiones_aplicadas
    assert "003_taxonomia_prototipo" in versiones_aplicadas
    assert "004_expediente_sintetico" in versiones_aplicadas
    yield connection
    connection.close()


def _crear_estudiante(conn: sqlite3.Connection, nombre: str = "Estudiante Demo") -> int:
    cursor = conn.execute(
        "INSERT INTO usuario (nombre_demo, rol) VALUES (?, 'estudiante')",
        (nombre,),
    )
    return cursor.lastrowid


def _crear_fuente_plan(conn: sqlite3.Connection) -> int:
    cursor = conn.execute(
        "INSERT INTO fuente_catalogo (codigo_fuente, tipo, url) "
        "VALUES ('F1', 'plan', 'https://ufv.example/f1')"
    )
    return cursor.lastrowid


def _crear_grado(conn: sqlite3.Connection, fuente_id: int) -> int:
    cursor = conn.execute(
        "INSERT INTO grado (nombre, institucion, ects_totales, duracion_anios, fuente_id) "
        "VALUES ('Grado en Ingenieria Informatica', 'UFV', 240, 4, ?)",
        (fuente_id,),
    )
    return cursor.lastrowid


def _crear_asignatura_verificada(
    conn: sqlite3.Connection, grado_id: int, fuente_id: int, codigo: str = "8800", ects: int = 6
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO asignatura (
            grado_id, codigo, nombre, curso, cuatrimestre,
            semestre_inicio, semestre_fin, ects, tipologia, idioma,
            codigo_estado, curso_estado, cuatrimestre_estado,
            ects_estado, tipologia_estado, idioma_estado, fuente_id
        ) VALUES (
            ?, ?, 'Fundamentos de Programacion', 1, '1',
            1, 1, ?, 'formacion_basica', 'es',
            'verificado', 'verificado', 'verificado',
            'verificado', 'verificado', 'verificado', ?
        )
        """,
        (grado_id, codigo, ects, fuente_id),
    )
    return cursor.lastrowid


def _crear_asignatura_solo_f4(
    conn: sqlite3.Connection, grado_id: int, fuente_id: int, nombre: str = "Asignatura solo en F4"
) -> int:
    cursor = conn.execute(
        "INSERT INTO asignatura (grado_id, nombre, fuente_id) VALUES (?, ?, ?)",
        (grado_id, nombre, fuente_id),
    )
    return cursor.lastrowid


def test_migracion_se_aplica_sin_error(conn):
    """Tras aplicar la migracion existen las dos tablas esperadas."""
    tablas = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }

    assert {"matricula", "autoevaluacion_resultado"} <= tablas


def test_insertar_matricula_con_asignatura_inexistente_falla_por_fk(conn):
    """Criterio de finalizacion de la tarea 1.8: FK de `matricula.asignatura_id`."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO matricula (
                estudiante_id, asignatura_id, estado, creditos, creditos_estado
            ) VALUES (?, 999, 'aprobada', 6, 'coincide_catalogo')
            """,
            (estudiante_id,),
        )


def test_insertar_matricula_con_estudiante_inexistente_falla_por_fk(conn):
    """`matricula.estudiante_id` debe existir en `usuario` (FK)."""
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO matricula (
                estudiante_id, asignatura_id, estado, creditos, creditos_estado
            ) VALUES (999, ?, 'aprobada', 6, 'coincide_catalogo')
            """,
            (asignatura_id,),
        )


def test_insertar_matricula_con_ects_verificados_coincide_catalogo(conn):
    """RN-23: asignatura con ECTS verificados exige `coincide_catalogo` y
    `creditos = asignatura.ects`."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id, ects=6)

    conn.execute(
        """
        INSERT INTO matricula (
            estudiante_id, asignatura_id, estado, nota, creditos, creditos_estado
        ) VALUES (?, ?, 'aprobada', 7.5, 6, 'coincide_catalogo')
        """,
        (estudiante_id, asignatura_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT creditos, creditos_estado FROM matricula WHERE estudiante_id = ?",
        (estudiante_id,),
    ).fetchone()
    assert dict(fila) == {"creditos": 6, "creditos_estado": "coincide_catalogo"}


def test_insertar_matricula_con_ects_verificados_y_creditos_distintos_falla_por_trigger(conn):
    """RN-23: `creditos` debe coincidir exactamente con `asignatura.ects`."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id, ects=6)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO matricula (
                estudiante_id, asignatura_id, estado, creditos, creditos_estado
            ) VALUES (?, ?, 'aprobada', 3, 'coincide_catalogo')
            """,
            (estudiante_id, asignatura_id),
        )


def test_insertar_matricula_con_ects_verificados_marcada_provisional_falla_por_trigger(conn):
    """RN-23: una asignatura con ECTS verificados no puede quedar `provisional_sintetico`."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id, ects=6)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO matricula (
                estudiante_id, asignatura_id, estado, creditos, creditos_estado
            ) VALUES (?, ?, 'aprobada', 6, 'provisional_sintetico')
            """,
            (estudiante_id, asignatura_id),
        )


def test_insertar_matricula_sin_ects_verificados_provisional_sintetico(conn):
    """RN-23: asignatura solo-F4 (sin ECTS verificados) exige `provisional_sintetico`."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_solo_f4(conn, grado_id, fuente_id)

    conn.execute(
        """
        INSERT INTO matricula (
            estudiante_id, asignatura_id, estado, creditos, creditos_estado
        ) VALUES (?, ?, 'aprobada', 6, 'provisional_sintetico')
        """,
        (estudiante_id, asignatura_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT creditos_estado FROM matricula WHERE estudiante_id = ?",
        (estudiante_id,),
    ).fetchone()
    assert dict(fila) == {"creditos_estado": "provisional_sintetico"}


def test_insertar_matricula_sin_ects_verificados_marcada_coincide_catalogo_falla_por_trigger(conn):
    """RN-23: sin ECTS verificados, no puede quedar `coincide_catalogo`."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_solo_f4(conn, grado_id, fuente_id)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO matricula (
                estudiante_id, asignatura_id, estado, creditos, creditos_estado
            ) VALUES (?, ?, 'aprobada', 6, 'coincide_catalogo')
            """,
            (estudiante_id, asignatura_id),
        )


def test_insertar_matricula_con_estado_invalido_falla_por_check(conn):
    """`estado` fuera de la lista cerrada debe fallar por CHECK."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id, ects=6)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO matricula (
                estudiante_id, asignatura_id, estado, creditos, creditos_estado
            ) VALUES (?, ?, 'matriculada_sin_cursar', 6, 'coincide_catalogo')
            """,
            (estudiante_id, asignatura_id),
        )


def _crear_matricula(
    conn: sqlite3.Connection, estudiante_id: int, asignatura_id: int, ects: int = 6
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO matricula (
            estudiante_id, asignatura_id, estado, creditos, creditos_estado
        ) VALUES (?, ?, 'aprobada', ?, 'coincide_catalogo')
        """,
        (estudiante_id, asignatura_id, ects),
    )
    return cursor.lastrowid


def test_insertar_autoevaluacion_resultado_global_se_inserta(conn):
    """`autoevaluacion_resultado` con `resultado_id` (global) se inserta."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id, ects=6)
    matricula_id = _crear_matricula(conn, estudiante_id, asignatura_id, ects=6)

    resultado_cursor = conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, texto, fuente_id, estado) "
        "VALUES ('CONT1', 'CONT', 'Texto de ejemplo', ?, 'verificado')",
        (fuente_id,),
    )
    resultado_id = resultado_cursor.lastrowid

    conn.execute(
        """
        INSERT INTO autoevaluacion_resultado (
            estudiante_id, matricula_id, resultado_id
        ) VALUES (?, ?, ?)
        """,
        (estudiante_id, matricula_id, resultado_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT origen FROM autoevaluacion_resultado WHERE estudiante_id = ?",
        (estudiante_id,),
    ).fetchone()
    assert dict(fila) == {"origen": "autoevaluado"}


def test_insertar_autoevaluacion_resultado_con_ambos_resultados_falla_por_check(conn):
    """RN-24: exactamente uno de `resultado_id`/`resultado_asignatura_id`."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id, ects=6)
    matricula_id = _crear_matricula(conn, estudiante_id, asignatura_id, ects=6)

    resultado_cursor = conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, texto, fuente_id, estado) "
        "VALUES ('CONT1', 'CONT', 'Texto de ejemplo', ?, 'verificado')",
        (fuente_id,),
    )
    resultado_id = resultado_cursor.lastrowid

    resultado_asignatura_cursor = conn.execute(
        "INSERT INTO resultado_asignatura (asignatura_id, texto) VALUES (?, 'Resultado propio')",
        (asignatura_id,),
    )
    resultado_asignatura_id = resultado_asignatura_cursor.lastrowid

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO autoevaluacion_resultado (
                estudiante_id, matricula_id, resultado_id, resultado_asignatura_id
            ) VALUES (?, ?, ?, ?)
            """,
            (estudiante_id, matricula_id, resultado_id, resultado_asignatura_id),
        )


def test_insertar_autoevaluacion_resultado_sin_ninguno_falla_por_check(conn):
    """RN-24: sin `resultado_id` ni `resultado_asignatura_id` debe fallar."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id, ects=6)
    matricula_id = _crear_matricula(conn, estudiante_id, asignatura_id, ects=6)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO autoevaluacion_resultado (estudiante_id, matricula_id) VALUES (?, ?)",
            (estudiante_id, matricula_id),
        )


def test_insertar_autoevaluacion_resultado_con_matricula_inexistente_falla_por_fk(conn):
    """`autoevaluacion_resultado.matricula_id` debe existir en `matricula` (FK)."""
    estudiante_id = _crear_estudiante(conn)
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id, ects=6)

    resultado_cursor = conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, texto, fuente_id, estado) "
        "VALUES ('CONT1', 'CONT', 'Texto de ejemplo', ?, 'verificado')",
        (fuente_id,),
    )
    resultado_id = resultado_cursor.lastrowid

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO autoevaluacion_resultado (
                estudiante_id, matricula_id, resultado_id
            ) VALUES (?, 999, ?)
            """,
            (estudiante_id, resultado_id),
        )


def test_autoevaluacion_resultado_no_tiene_fk_a_acreditacion_ni_competencia_estudiante(conn):
    """RN-24: la tabla no referencia `acreditacion` ni `competencia_estudiante`
    (todavia no existen; se crean en la migracion 005, tarea 1.9)."""
    columnas = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(autoevaluacion_resultado)").fetchall()
    }
    assert "acreditacion_id" not in columnas
    assert "competencia_estudiante_id" not in columnas

    fks_destino = {
        row["table"]
        for row in conn.execute("PRAGMA foreign_key_list(autoevaluacion_resultado)").fetchall()
    }
    assert "acreditacion" not in fks_destino
    assert "competencia_estudiante" not in fks_destino
