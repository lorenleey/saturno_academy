"""Pruebas de la migracion 006: informacion temporal y opcional.

Cubre la tarea 1.10: la migracion se aplica sin error sobre una BD en
memoria (con las migraciones 001-005 ya aplicadas) y las restricciones de
design.md se cumplen, en particular:

- `necesidad_funcional.codigo` debe existir en `catalogo_necesidad` (FK,
  criterio de finalizacion de la tarea 1.10): sin texto libre de
  diagnostico (RN-09, RN-10, RN-11).
- `visibilidad_categoria`: `visible_mentor` queda `0` (desactivado) por
  defecto y solo admite las cuatro categorias opcionales (REQ-27, RN-21).
- `objetivo_competencia`: relaciona un `objetivo` propio con una
  `competencia` de la taxonomia del prototipo (migracion 003).
- `disponibilidad`/`preferencia_aprendizaje`: enumeraciones cerradas,
  incluida la validacion por `json_each` de los arrays `franjas_json` y
  `estrategias_json`.

La fixture copia a un directorio temporal solo las migraciones 001-005 y
006 (sin la 007, que se desarrolla en paralelo en otra tarea): ninguna
tabla de esta migracion depende de las de la 007.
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
MIGRACION_006 = "006_informacion_temporal.sql"


@pytest.fixture()
def conn(tmp_path):
    """Conexion en memoria con las migraciones 001-005 y 006 aplicadas.

    Deliberadamente no incluye la 007 (en desarrollo en paralelo en otra
    tarea): ninguna tabla de esta migracion depende de sus tablas.
    """
    migrations_dir = tmp_path / "migrations"
    migrations_dir.mkdir()
    for nombre in (*MIGRACIONES_PREVIAS, MIGRACION_006):
        shutil.copy(REAL_MIGRATIONS_DIR / nombre, migrations_dir / nombre)

    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=migrations_dir)
    versiones_aplicadas = {r.version for r in resultados if r.applied}
    assert "005_experiencias_competencias" in versiones_aplicadas
    assert "006_informacion_temporal" in versiones_aplicadas
    yield connection
    connection.close()


def _crear_estudiante(conn: sqlite3.Connection, nombre: str = "Estudiante Demo") -> int:
    cursor = conn.execute(
        "INSERT INTO usuario (nombre_demo, rol) VALUES (?, 'estudiante')",
        (nombre,),
    )
    return cursor.lastrowid


def _crear_competencia(conn: sqlite3.Connection, codigo: str = "DESARROLLO_WEB") -> int:
    cursor = conn.execute(
        "INSERT INTO competencia (codigo, nombre) VALUES (?, 'Desarrollo Web')",
        (codigo,),
    )
    return cursor.lastrowid


def _crear_objetivo(conn: sqlite3.Connection, estudiante_id: int, titulo: str = "Mejorar en desarrollo web") -> int:
    cursor = conn.execute(
        "INSERT INTO objetivo (estudiante_id, titulo) VALUES (?, ?)",
        (estudiante_id, titulo),
    )
    return cursor.lastrowid


def test_migracion_se_aplica_sin_error(conn):
    """Tras aplicar la migracion existen las nueve tablas esperadas."""
    tablas = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }

    assert {
        "interes",
        "objetivo",
        "objetivo_competencia",
        "disponibilidad",
        "preferencia_aprendizaje",
        "catalogo_necesidad",
        "necesidad_funcional",
        "visibilidad_categoria",
        "catalogo_finalidad_dato",
    } <= tablas


def test_insertar_necesidad_funcional_con_codigo_fuera_de_catalogo_falla_por_fk(conn):
    """Criterio de finalizacion de la tarea 1.10: un codigo que no existe en
    `catalogo_necesidad` debe fallar por FK."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO necesidad_funcional (estudiante_id, codigo) VALUES (?, 'diagnostico_tdah')",
            (estudiante_id,),
        )


def test_insertar_necesidad_funcional_con_codigo_del_catalogo_se_inserta(conn):
    """Un codigo real del catalogo cerrado (sembrado por esta misma
    migracion) se inserta sin error."""
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        "INSERT INTO necesidad_funcional (estudiante_id, codigo) VALUES (?, 'recordatorios_frecuentes')",
        (estudiante_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT estudiante_id, codigo FROM necesidad_funcional WHERE estudiante_id = ?",
        (estudiante_id,),
    ).fetchone()
    assert dict(fila) == {"estudiante_id": estudiante_id, "codigo": "recordatorios_frecuentes"}


def test_catalogo_necesidad_tiene_los_cuatro_codigos_iniciales(conn):
    """La propia migracion siembra los 4 codigos iniciales (REQ-13 AC1)."""
    codigos = {
        row["codigo"] for row in conn.execute("SELECT codigo FROM catalogo_necesidad").fetchall()
    }
    assert codigos == {
        "recordatorios_frecuentes",
        "objetivos_pequenos",
        "mayor_flexibilidad",
        "seguimiento_frecuente",
    }


def test_visibilidad_categoria_queda_desactivada_por_defecto(conn):
    """REQ-27 AC2 / RN-21: `visible_mentor` es 0 por defecto."""
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        "INSERT INTO visibilidad_categoria (estudiante_id, categoria) VALUES (?, 'intereses')",
        (estudiante_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT visible_mentor FROM visibilidad_categoria WHERE estudiante_id = ?",
        (estudiante_id,),
    ).fetchone()
    assert dict(fila) == {"visible_mentor": 0}


def test_visibilidad_categoria_con_categoria_invalida_falla_por_check(conn):
    """Solo las cuatro categorias opcionales son validas."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO visibilidad_categoria (estudiante_id, categoria) VALUES (?, 'objetivos')",
            (estudiante_id,),
        )


def test_visibilidad_categoria_no_duplica_estudiante_y_categoria(conn):
    """`UNIQUE(estudiante_id, categoria)`: una sola fila por categoria y estudiante."""
    estudiante_id = _crear_estudiante(conn)
    conn.execute(
        "INSERT INTO visibilidad_categoria (estudiante_id, categoria) VALUES (?, 'intereses')",
        (estudiante_id,),
    )
    conn.commit()

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO visibilidad_categoria (estudiante_id, categoria) VALUES (?, 'intereses')",
            (estudiante_id,),
        )


def test_objetivo_competencia_relaciona_objetivo_con_competencia(conn):
    """REQ-10 AC4: un objetivo se relaciona con una competencia del prototipo."""
    estudiante_id = _crear_estudiante(conn)
    objetivo_id = _crear_objetivo(conn, estudiante_id)
    competencia_id = _crear_competencia(conn)

    conn.execute(
        "INSERT INTO objetivo_competencia (objetivo_id, competencia_id) VALUES (?, ?)",
        (objetivo_id, competencia_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT objetivo_id, competencia_id FROM objetivo_competencia"
    ).fetchone()
    assert dict(fila) == {"objetivo_id": objetivo_id, "competencia_id": competencia_id}


def test_objetivo_competencia_con_objetivo_inexistente_falla_por_fk(conn):
    """`objetivo_competencia.objetivo_id` debe existir en `objetivo` (FK)."""
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO objetivo_competencia (objetivo_id, competencia_id) VALUES (999, ?)",
            (competencia_id,),
        )


def test_insertar_disponibilidad_valida(conn):
    """Una disponibilidad coherente con el REQ-11 se inserta sin error."""
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        """
        INSERT INTO disponibilidad (
            estudiante_id, horas_semanales, franjas_json, modalidad, carga_deseada
        ) VALUES (?, 10, '["mañanas", "tardes"]', 'online', 'moderada')
        """,
        (estudiante_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT horas_semanales, modalidad, carga_deseada FROM disponibilidad WHERE estudiante_id = ?",
        (estudiante_id,),
    ).fetchone()
    assert dict(fila) == {"horas_semanales": 10, "modalidad": "online", "carga_deseada": "moderada"}


def test_insertar_disponibilidad_con_franja_invalida_falla_por_trigger(conn):
    """`franjas_json` fuera de la enumeracion cerrada debe fallar."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO disponibilidad (
                estudiante_id, horas_semanales, franjas_json, modalidad, carga_deseada
            ) VALUES (?, 10, '["madrugada"]', 'online', 'moderada')
            """,
            (estudiante_id,),
        )


def test_insertar_disponibilidad_con_modalidad_invalida_falla_por_check(conn):
    """`modalidad` fuera de (presencial, online, hibrido) debe fallar por CHECK."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO disponibilidad (
                estudiante_id, horas_semanales, franjas_json, modalidad, carga_deseada
            ) VALUES (?, 10, '["mañanas"]', 'remoto', 'moderada')
            """,
            (estudiante_id,),
        )


def test_insertar_preferencia_aprendizaje_valida(conn):
    """Estrategias y formato validos (REQ-12 AC1, AC3) se insertan sin error."""
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        """
        INSERT INTO preferencia_aprendizaje (
            estudiante_id, estrategias_json, formato_sesion
        ) VALUES (?, '["proyectos_practicos", "trabajo_colaborativo"]', 'sesiones_cortas')
        """,
        (estudiante_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT formato_sesion FROM preferencia_aprendizaje WHERE estudiante_id = ?",
        (estudiante_id,),
    ).fetchone()
    assert dict(fila) == {"formato_sesion": "sesiones_cortas"}


def test_insertar_preferencia_aprendizaje_con_estrategia_rigida_falla_por_trigger(conn):
    """RN-18: categorias rigidas (visual/auditivo/kinestesico) no son validas."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO preferencia_aprendizaje (
                estudiante_id, estrategias_json, formato_sesion
            ) VALUES (?, '["visual"]', 'sesiones_cortas')
            """,
            (estudiante_id,),
        )


def test_insertar_interes_valido(conn):
    """Un interes con texto libre legitimo se inserta sin error (REQ-09)."""
    estudiante_id = _crear_estudiante(conn)

    conn.execute(
        "INSERT INTO interes (estudiante_id, texto) VALUES (?, 'IA aplicada a la salud')",
        (estudiante_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT texto FROM interes WHERE estudiante_id = ?", (estudiante_id,)
    ).fetchone()
    assert dict(fila) == {"texto": "IA aplicada a la salud"}


def test_catalogo_finalidad_dato_tiene_las_cuatro_categorias(conn):
    """REQ-28: las 4 categorias opcionales tienen su fila de finalidad sembrada
    por esta misma migracion."""
    categorias = {
        row["categoria"]
        for row in conn.execute("SELECT categoria FROM catalogo_finalidad_dato").fetchall()
    }
    assert categorias == {
        "contexto_disponibilidad",
        "preferencias_aprendizaje",
        "necesidades_funcionales",
        "intereses",
    }
