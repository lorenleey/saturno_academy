"""Pruebas de la migracion 003: taxonomia del prototipo y reglas de inferencia.

Cubre la tarea 1.7: la migracion se aplica sin error sobre una BD en
memoria (con las migraciones 001 y 002 ya aplicadas) y las restricciones
de design.md se cumplen, en particular:

- `competencia.ambito` solo admite 'prototipo'.
- `asignatura_competencia.origen` solo admite 'inferida' (RN-25, REQ-30
  AC5): toda relacion entre una asignatura del catalogo oficial y la
  taxonomia del prototipo es inferida, nunca documentada.
"""

import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"


@pytest.fixture()
def conn():
    """Conexion en memoria con las migraciones 001-003 ya aplicadas."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    versiones_aplicadas = {r.version for r in resultados if r.applied}
    assert "001_usuarios_asignaciones" in versiones_aplicadas
    assert "002_catalogo_ufv" in versiones_aplicadas
    assert "003_taxonomia_prototipo" in versiones_aplicadas
    yield connection
    connection.close()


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


def _crear_asignatura(conn: sqlite3.Connection, grado_id: int, fuente_id: int) -> int:
    cursor = conn.execute(
        "INSERT INTO asignatura (grado_id, nombre, fuente_id) VALUES (?, 'Asignatura demo', ?)",
        (grado_id, fuente_id),
    )
    return cursor.lastrowid


def _crear_competencia(conn: sqlite3.Connection, codigo: str = "DESARROLLO_WEB") -> int:
    cursor = conn.execute(
        "INSERT INTO competencia (codigo, nombre) VALUES (?, 'Desarrollo Web')",
        (codigo,),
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
        "competencia",
        "competencia_relacion",
        "asignatura_competencia",
        "regla_inferencia",
        "experiencia_tema",
    } <= tablas


def test_insertar_competencia_prototipo_valida(conn):
    """Una competencia con `ambito='prototipo'` (valor por defecto) se inserta."""
    competencia_id = _crear_competencia(conn)
    conn.commit()

    fila = conn.execute(
        "SELECT codigo, ambito FROM competencia WHERE id = ?", (competencia_id,)
    ).fetchone()
    assert dict(fila) == {"codigo": "DESARROLLO_WEB", "ambito": "prototipo"}


def test_insertar_competencia_con_ambito_distinto_falla_por_check(conn):
    """`ambito` distinto de 'prototipo' debe fallar por CHECK (REQ-30)."""
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO competencia (codigo, nombre, ambito) "
            "VALUES ('OFICIAL1', 'Competencia oficial', 'oficial')"
        )


def test_insertar_asignatura_competencia_con_origen_inferida_se_inserta(conn):
    """`asignatura_competencia` con `origen='inferida'` (valor por defecto) funciona."""
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura(conn, grado_id, fuente_id)
    competencia_id = _crear_competencia(conn)

    conn.execute(
        "INSERT INTO asignatura_competencia (asignatura_id, competencia_id) VALUES (?, ?)",
        (asignatura_id, competencia_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT origen, peso FROM asignatura_competencia WHERE asignatura_id = ?",
        (asignatura_id,),
    ).fetchone()
    assert dict(fila) == {"origen": "inferida", "peso": 1}


def test_insertar_asignatura_competencia_con_origen_distinto_de_inferida_falla_por_check(conn):
    """RN-25 / REQ-30 AC5: `origen != 'inferida'` debe fallar por CHECK."""
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura(conn, grado_id, fuente_id)
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO asignatura_competencia (asignatura_id, competencia_id, origen) "
            "VALUES (?, ?, 'documentada')",
            (asignatura_id, competencia_id),
        )


def test_insertar_asignatura_competencia_con_asignatura_inexistente_falla_por_fk(conn):
    """`asignatura_competencia.asignatura_id` debe existir en `asignatura` (FK)."""
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO asignatura_competencia (asignatura_id, competencia_id) VALUES (999, ?)",
            (competencia_id,),
        )


def test_insertar_regla_inferencia_valida(conn):
    """Una regla con `fuente_tipo` valido y `peso >= 1` se inserta (R-WEB-01)."""
    competencia_id = _crear_competencia(conn)

    conn.execute(
        "INSERT INTO regla_inferencia (fuente_tipo, criterio_json, competencia_id, peso) "
        "VALUES ('experiencia', '{\"tema\": \"desarrollo_web\"}', ?, 1)",
        (competencia_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT fuente_tipo, peso, activa FROM regla_inferencia"
    ).fetchone()
    assert dict(fila) == {"fuente_tipo": "experiencia", "peso": 1, "activa": 1}


def test_insertar_regla_inferencia_con_fuente_tipo_invalido_falla_por_check(conn):
    """`fuente_tipo` fuera de la lista cerrada debe fallar por CHECK."""
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO regla_inferencia (fuente_tipo, criterio_json, competencia_id, peso) "
            "VALUES ('matricula', '{}', ?, 1)",
            (competencia_id,),
        )


def test_insertar_competencia_relacion_valida(conn):
    """`competencia_relacion` con `tipo` valido entre dos competencias distintas."""
    origen_id = _crear_competencia(conn, codigo="DESARROLLO_WEB")
    destino_id = _crear_competencia(conn, codigo="GESTION_PROYECTOS")

    conn.execute(
        "INSERT INTO competencia_relacion (origen_id, destino_id, tipo) VALUES (?, ?, 'relacionada')",
        (origen_id, destino_id),
    )
    conn.commit()

    fila = conn.execute("SELECT tipo FROM competencia_relacion").fetchone()
    assert dict(fila) == {"tipo": "relacionada"}


def test_insertar_competencia_relacion_consigo_misma_falla_por_check(conn):
    """Una competencia no puede relacionarse consigo misma."""
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO competencia_relacion (origen_id, destino_id, tipo) VALUES (?, ?, 'relacionada')",
            (competencia_id, competencia_id),
        )


def test_insertar_experiencia_tema(conn):
    """`experiencia_tema` acepta un tema de lista cerrada para una experiencia.

    El runner de migraciones aplica todos los ficheros `.sql` del
    directorio, no solo los de la migracion bajo prueba, asi que la FK de
    `experiencia_id` hacia `experiencia(id)` (añadida en la migracion 005,
    tarea 1.9, pendiente desde esta migracion 003) ya esta activa aqui.
    Por eso se crea un usuario y una experiencia reales en vez de usar un
    id arbitrario.
    """
    estudiante_id = conn.execute(
        "INSERT INTO usuario (nombre_demo, rol) VALUES ('Estudiante Demo', 'estudiante')"
    ).lastrowid
    experiencia_id = conn.execute(
        "INSERT INTO experiencia (estudiante_id, tipo, titulo) VALUES (?, 'proyecto', 'Proyecto web personal')",
        (estudiante_id,),
    ).lastrowid

    conn.execute(
        "INSERT INTO experiencia_tema (experiencia_id, tema) VALUES (?, 'desarrollo_web')",
        (experiencia_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT experiencia_id, tema FROM experiencia_tema WHERE experiencia_id = ?",
        (experiencia_id,),
    ).fetchone()
    assert dict(fila) == {"experiencia_id": experiencia_id, "tema": "desarrollo_web"}
