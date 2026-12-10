"""Pruebas de la migracion 005: experiencias, evidencias y competencias del
estudiante.

Cubre la tarea 1.9: la migracion se aplica sin error sobre una BD en
memoria (con las migraciones 001-005 ya aplicadas) y las restricciones de
design.md se cumplen, en particular:

- `acreditacion.evidencia_id` debe referenciar una evidencia con
  `tipo_evidencia='de_competencia'` (RN-24, criterio de finalizacion de la
  tarea 1.9).
- `competencia_estudiante`: una fila `inferida` exige
  `estado_inferencia`/`grado_confianza`/`explicacion` y no admite `nivel`
  (RN-04, RN-05); una fila no inferida no admite `estado_inferencia` ni
  `grado_confianza`.
- `evidencia`: cada `tipo_evidencia` exige su propia referencia
  (`de_experiencia` -> `experiencia_id`, `de_competencia` ->
  `competencia_estudiante_id`, `academica` -> `matricula_id`).
- `experiencia_tema.experiencia_id` recibe aqui su FK real hacia
  `experiencia(id)`, pendiente desde la migracion 003 (tarea 1.7).
"""

import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"


@pytest.fixture()
def conn():
    """Conexion en memoria con las migraciones 001-005 ya aplicadas."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    versiones_aplicadas = {r.version for r in resultados if r.applied}
    assert "001_usuarios_asignaciones" in versiones_aplicadas
    assert "002_catalogo_ufv" in versiones_aplicadas
    assert "003_taxonomia_prototipo" in versiones_aplicadas
    assert "004_expediente_sintetico" in versiones_aplicadas
    assert "005_experiencias_competencias" in versiones_aplicadas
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


def _crear_experiencia(
    conn: sqlite3.Connection, estudiante_id: int, titulo: str = "Proyecto web personal"
) -> int:
    cursor = conn.execute(
        "INSERT INTO experiencia (estudiante_id, tipo, titulo) VALUES (?, 'proyecto', ?)",
        (estudiante_id, titulo),
    )
    return cursor.lastrowid


def _crear_competencia_estudiante_acreditada(
    conn: sqlite3.Connection, estudiante_id: int, competencia_id: int
) -> int:
    cursor = conn.execute(
        "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen) "
        "VALUES (?, ?, 'acreditada')",
        (estudiante_id, competencia_id),
    )
    return cursor.lastrowid


def _crear_evidencia_de_competencia(
    conn: sqlite3.Connection, estudiante_id: int, competencia_estudiante_id: int
) -> int:
    cursor = conn.execute(
        "INSERT INTO evidencia (estudiante_id, tipo_evidencia, subtipo, titulo, competencia_estudiante_id) "
        "VALUES (?, 'de_competencia', 'titulo', 'Titulo oficial', ?)",
        (estudiante_id, competencia_estudiante_id),
    )
    return cursor.lastrowid


def _crear_evidencia_de_experiencia(
    conn: sqlite3.Connection, estudiante_id: int, experiencia_id: int
) -> int:
    cursor = conn.execute(
        "INSERT INTO evidencia (estudiante_id, tipo_evidencia, titulo, experiencia_id) "
        "VALUES (?, 'de_experiencia', 'Certificado de participacion', ?)",
        (estudiante_id, experiencia_id),
    )
    return cursor.lastrowid


def test_migracion_se_aplica_sin_error(conn):
    """Tras aplicar la migracion existen las siete tablas esperadas."""
    tablas = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }

    assert {
        "experiencia",
        "evidencia",
        "competencia_estudiante",
        "conflicto_competencia",
        "inferencia_evidencia",
        "inferencia_evento",
        "acreditacion",
    } <= tablas


def test_insertar_experiencia_con_tipo_invalido_falla_por_check(conn):
    """`experiencia.tipo` fuera de la lista cerrada debe fallar por CHECK."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO experiencia (estudiante_id, tipo, titulo) VALUES (?, 'practicas', 'Practicas')",
            (estudiante_id,),
        )


def test_insertar_experiencia_valida_queda_declarada_por_defecto(conn):
    """Una experiencia nueva queda `estado_verificacion='declarada'` por defecto."""
    estudiante_id = _crear_estudiante(conn)
    experiencia_id = _crear_experiencia(conn, estudiante_id)
    conn.commit()

    fila = conn.execute(
        "SELECT estado_verificacion FROM experiencia WHERE id = ?", (experiencia_id,)
    ).fetchone()
    assert dict(fila) == {"estado_verificacion": "declarada"}


def test_insertar_evidencia_de_experiencia_sin_experiencia_id_falla_por_check(conn):
    """Coherencia de `evidencia`: `de_experiencia` exige `experiencia_id`."""
    estudiante_id = _crear_estudiante(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO evidencia (estudiante_id, tipo_evidencia, titulo) "
            "VALUES (?, 'de_experiencia', 'Certificado de participacion')",
            (estudiante_id,),
        )


def test_insertar_evidencia_de_competencia_sin_subtipo_falla_por_check(conn):
    """Coherencia de `evidencia`: `de_competencia` exige `subtipo` valido."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)
    competencia_estudiante_id = _crear_competencia_estudiante_acreditada(
        conn, estudiante_id, competencia_id
    )

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO evidencia (estudiante_id, tipo_evidencia, titulo, competencia_estudiante_id) "
            "VALUES (?, 'de_competencia', 'Titulo oficial', ?)",
            (estudiante_id, competencia_estudiante_id),
        )


def test_insertar_evidencia_de_experiencia_valida(conn):
    """Una evidencia `de_experiencia` coherente se inserta sin error."""
    estudiante_id = _crear_estudiante(conn)
    experiencia_id = _crear_experiencia(conn, estudiante_id)

    evidencia_id = _crear_evidencia_de_experiencia(conn, estudiante_id, experiencia_id)
    conn.commit()

    fila = conn.execute(
        "SELECT tipo_evidencia, experiencia_id FROM evidencia WHERE id = ?", (evidencia_id,)
    ).fetchone()
    assert dict(fila) == {"tipo_evidencia": "de_experiencia", "experiencia_id": experiencia_id}


def test_insertar_competencia_estudiante_inferida_valida(conn):
    """Una `competencia_estudiante` inferida exige estado, confianza y explicacion, sin nivel."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)

    conn.execute(
        """
        INSERT INTO competencia_estudiante (
            estudiante_id, competencia_id, origen, estado_inferencia,
            grado_confianza, score, explicacion
        ) VALUES (?, ?, 'inferida', 'pendiente', 'bajo', 1, 'Inferida porque ...')
        """,
        (estudiante_id, competencia_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT origen, estado_inferencia, grado_confianza, nivel FROM competencia_estudiante "
        "WHERE estudiante_id = ?",
        (estudiante_id,),
    ).fetchone()
    assert dict(fila) == {
        "origen": "inferida",
        "estado_inferencia": "pendiente",
        "grado_confianza": "bajo",
        "nivel": None,
    }


def test_insertar_competencia_estudiante_inferida_con_nivel_falla_por_check(conn):
    """RN-05: una inferida muestra confianza, no nivel; `nivel` debe quedar NULL."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO competencia_estudiante (
                estudiante_id, competencia_id, origen, nivel, estado_inferencia,
                grado_confianza, explicacion
            ) VALUES (?, ?, 'inferida', 'intermedio', 'pendiente', 'bajo', 'Inferida porque ...')
            """,
            (estudiante_id, competencia_id),
        )


def test_insertar_competencia_estudiante_inferida_sin_explicacion_falla_por_check(conn):
    """RN-05: toda inferencia debe ser explicable; `explicacion` es obligatoria."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO competencia_estudiante (
                estudiante_id, competencia_id, origen, estado_inferencia, grado_confianza
            ) VALUES (?, ?, 'inferida', 'pendiente', 'bajo')
            """,
            (estudiante_id, competencia_id),
        )


def test_insertar_competencia_estudiante_declarada_con_estado_inferencia_falla_por_check(conn):
    """Una fila no inferida no admite `estado_inferencia` ni `grado_confianza`."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO competencia_estudiante (
                estudiante_id, competencia_id, origen, estado_inferencia
            ) VALUES (?, ?, 'declarada', 'pendiente')
            """,
            (estudiante_id, competencia_id),
        )


def test_insertar_competencia_estudiante_declarada_valida(conn):
    """Una `competencia_estudiante` declarada no requiere los campos del motor."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)

    conn.execute(
        "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen, nivel) "
        "VALUES (?, ?, 'declarada', 'intermedio')",
        (estudiante_id, competencia_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT origen, nivel FROM competencia_estudiante WHERE estudiante_id = ?",
        (estudiante_id,),
    ).fetchone()
    assert dict(fila) == {"origen": "declarada", "nivel": "intermedio"}


def test_insertar_acreditacion_con_evidencia_de_competencia_se_inserta(conn):
    """Una acreditacion con evidencia `tipo_evidencia='de_competencia'` se inserta."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)
    competencia_estudiante_id = _crear_competencia_estudiante_acreditada(
        conn, estudiante_id, competencia_id
    )
    evidencia_id = _crear_evidencia_de_competencia(
        conn, estudiante_id, competencia_estudiante_id
    )

    conn.execute(
        "INSERT INTO acreditacion (competencia_estudiante_id, evidencia_id) VALUES (?, ?)",
        (competencia_estudiante_id, evidencia_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT competencia_estudiante_id, evidencia_id FROM acreditacion"
    ).fetchone()
    assert dict(fila) == {
        "competencia_estudiante_id": competencia_estudiante_id,
        "evidencia_id": evidencia_id,
    }


def test_insertar_acreditacion_con_evidencia_de_experiencia_falla_por_trigger(conn):
    """RN-24 / criterio de finalizacion de la tarea 1.9: una acreditacion no
    puede apoyarse en una evidencia con `tipo_evidencia != 'de_competencia'`."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)
    competencia_estudiante_id = _crear_competencia_estudiante_acreditada(
        conn, estudiante_id, competencia_id
    )
    experiencia_id = _crear_experiencia(conn, estudiante_id)
    evidencia_id = _crear_evidencia_de_experiencia(conn, estudiante_id, experiencia_id)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO acreditacion (competencia_estudiante_id, evidencia_id) VALUES (?, ?)",
            (competencia_estudiante_id, evidencia_id),
        )


def test_insertar_acreditacion_con_evidencia_academica_falla_por_trigger(conn):
    """RN-24: aprobar una asignatura (Evidencia_Academica) jamas acredita."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)
    competencia_estudiante_id = _crear_competencia_estudiante_acreditada(
        conn, estudiante_id, competencia_id
    )

    fuente_id = conn.execute(
        "INSERT INTO fuente_catalogo (codigo_fuente, tipo, url) "
        "VALUES ('F1', 'plan', 'https://ufv.example/f1')"
    ).lastrowid
    grado_id = conn.execute(
        "INSERT INTO grado (nombre, institucion, ects_totales, duracion_anios, fuente_id) "
        "VALUES ('Grado en Ingenieria Informatica', 'UFV', 240, 4, ?)",
        (fuente_id,),
    ).lastrowid
    asignatura_id = conn.execute(
        "INSERT INTO asignatura (grado_id, nombre, fuente_id) VALUES (?, 'Asignatura demo', ?)",
        (grado_id, fuente_id),
    ).lastrowid
    matricula_id = conn.execute(
        """
        INSERT INTO matricula (
            estudiante_id, asignatura_id, estado, creditos, creditos_estado
        ) VALUES (?, ?, 'aprobada', 6, 'provisional_sintetico')
        """,
        (estudiante_id, asignatura_id),
    ).lastrowid
    evidencia_id = conn.execute(
        "INSERT INTO evidencia (estudiante_id, tipo_evidencia, titulo, matricula_id) "
        "VALUES (?, 'academica', 'Nota de asignatura', ?)",
        (estudiante_id, matricula_id),
    ).lastrowid

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO acreditacion (competencia_estudiante_id, evidencia_id) VALUES (?, ?)",
            (competencia_estudiante_id, evidencia_id),
        )


def test_insertar_experiencia_tema_con_experiencia_existente_se_inserta(conn):
    """FK pendiente de la migracion 003 (tarea 1.7), resuelta aqui: con
    `experiencia` ya creada, `experiencia_tema.experiencia_id` acepta una
    experiencia que existe."""
    estudiante_id = _crear_estudiante(conn)
    experiencia_id = _crear_experiencia(conn, estudiante_id)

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


def test_insertar_experiencia_tema_con_experiencia_inexistente_falla_por_fk(conn):
    """FK pendiente de la migracion 003 (tarea 1.7), resuelta aqui: ahora
    `experiencia_tema.experiencia_id` exige que la experiencia exista."""
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO experiencia_tema (experiencia_id, tema) VALUES (999, 'desarrollo_web')"
        )


def test_experiencia_tema_tiene_fk_a_experiencia(conn):
    """Comprobacion directa de que la FK quedo declarada tras recrear la tabla."""
    fks = conn.execute("PRAGMA foreign_key_list(experiencia_tema)").fetchall()
    tablas_referenciadas = {row["table"] for row in fks}
    assert "experiencia" in tablas_referenciadas


def test_insertar_conflicto_competencia_con_misma_fila_en_ambos_lados_falla_por_check(conn):
    """RN-20: `declarada_id` y `acreditada_id` deben ser filas distintas."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)
    competencia_estudiante_id = _crear_competencia_estudiante_acreditada(
        conn, estudiante_id, competencia_id
    )

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO conflicto_competencia (
                estudiante_id, competencia_id, declarada_id, acreditada_id
            ) VALUES (?, ?, ?, ?)
            """,
            (estudiante_id, competencia_id, competencia_estudiante_id, competencia_estudiante_id),
        )


def test_insertar_inferencia_evidencia_duplicada_falla_por_pk(conn):
    """`inferencia_evidencia` no tiene `id` propio: su clave natural impide
    que la misma evidencia sustentante cuente dos veces para la misma
    competencia (design.md)."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)
    competencia_estudiante_id = conn.execute(
        """
        INSERT INTO competencia_estudiante (
            estudiante_id, competencia_id, origen, estado_inferencia,
            grado_confianza, score, explicacion
        ) VALUES (?, ?, 'inferida', 'pendiente', 'bajo', 1, 'Inferida porque ...')
        """,
        (estudiante_id, competencia_id),
    ).lastrowid
    regla_id = conn.execute(
        "INSERT INTO regla_inferencia (fuente_tipo, criterio_json, competencia_id, peso) "
        "VALUES ('experiencia', '{\"tema\": \"desarrollo_web\"}', ?, 1)",
        (competencia_id,),
    ).lastrowid
    experiencia_id = _crear_experiencia(conn, estudiante_id)

    conn.execute(
        """
        INSERT INTO inferencia_evidencia (
            competencia_estudiante_id, tipo_fuente, fuente_id, regla_id, puntos
        ) VALUES (?, 'experiencia', ?, ?, 1)
        """,
        (competencia_estudiante_id, experiencia_id, regla_id),
    )
    conn.commit()

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO inferencia_evidencia (
                competencia_estudiante_id, tipo_fuente, fuente_id, regla_id, puntos
            ) VALUES (?, 'experiencia', ?, ?, 2)
            """,
            (competencia_estudiante_id, experiencia_id, regla_id),
        )


def test_insertar_inferencia_evento_con_accion_invalida_falla_por_check(conn):
    """`inferencia_evento.accion` fuera de la lista cerrada debe fallar por CHECK."""
    estudiante_id = _crear_estudiante(conn)
    competencia_id = _crear_competencia(conn)
    competencia_estudiante_id = _crear_competencia_estudiante_acreditada(
        conn, estudiante_id, competencia_id
    )

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO inferencia_evento (competencia_estudiante_id, accion, usuario_id) "
            "VALUES (?, 'anulada', ?)",
            (competencia_estudiante_id, estudiante_id),
        )
