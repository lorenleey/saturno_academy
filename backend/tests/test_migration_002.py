"""Pruebas de la migracion 002: catalogo oficial UFV.

Cubre la tarea 1.6: la migracion se aplica sin error sobre una BD en
memoria (con la migracion 001 ya aplicada) y las restricciones de
design.md se cumplen, en particular:

- `asignatura.ects_estado` solo admite `verificado` o
  `pendiente_de_verificar`.
- Una `relacion_asignatura_resultado` con `origen='documentada'` exige una
  `fuente_catalogo.tipo='guia_docente'` de esa misma asignatura (RN-25).
"""

import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"


@pytest.fixture()
def conn():
    """Conexion en memoria con las migraciones 001 y 002 ya aplicadas."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    versiones_aplicadas = {r.version for r in resultados if r.applied}
    assert "001_usuarios_asignaciones" in versiones_aplicadas
    assert "002_catalogo_ufv" in versiones_aplicadas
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


def _crear_asignatura_verificada(
    conn: sqlite3.Connection, grado_id: int, fuente_id: int, codigo: str = "8800"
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
            1, 1, 6, 'formacion_basica', 'es',
            'verificado', 'verificado', 'verificado',
            'verificado', 'verificado', 'verificado', ?
        )
        """,
        (grado_id, codigo, fuente_id),
    )
    return cursor.lastrowid


def _crear_fuente_guia_docente(
    conn: sqlite3.Connection, asignatura_id: int
) -> int:
    cursor = conn.execute(
        "INSERT INTO fuente_catalogo (codigo_fuente, tipo, asignatura_id, url) "
        "VALUES ('F3', 'guia_docente', ?, 'https://ufv.example/f3')",
        (asignatura_id,),
    )
    return cursor.lastrowid


def test_migracion_se_aplica_sin_error(conn):
    """Tras aplicar la migracion existen las seis tablas esperadas."""
    tablas = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }

    assert {
        "fuente_catalogo",
        "grado",
        "asignatura",
        "resultado_aprendizaje",
        "resultado_asignatura",
        "relacion_asignatura_resultado",
    } <= tablas


def test_insertar_asignatura_verificada_correctamente(conn):
    """Una asignatura con todos los campos verificados se inserta sin error."""
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id)
    conn.commit()

    fila = conn.execute(
        "SELECT ects, ects_estado FROM asignatura WHERE id = ?", (asignatura_id,)
    ).fetchone()
    assert dict(fila) == {"ects": 6, "ects_estado": "verificado"}


def test_insertar_asignatura_con_ects_estado_invalido_falla_por_check(conn):
    """`ects_estado` fuera de (verificado, pendiente_de_verificar) falla."""
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO asignatura (
                grado_id, codigo, nombre, curso, cuatrimestre,
                semestre_inicio, semestre_fin, ects, tipologia, idioma,
                codigo_estado, curso_estado, cuatrimestre_estado,
                ects_estado, tipologia_estado, idioma_estado, fuente_id
            ) VALUES (
                ?, '8801', 'Calculo', 1, '1',
                1, 1, 6, 'formacion_basica', 'es',
                'verificado', 'verificado', 'verificado',
                'desconocido', 'verificado', 'verificado', ?
            )
            """,
            (grado_id, fuente_id),
        )


def test_insertar_asignatura_pendiente_con_campos_nulos(conn):
    """Un campo con estado `pendiente_de_verificar` admite valor NULL."""
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)

    cursor = conn.execute(
        """
        INSERT INTO asignatura (
            grado_id, nombre, fuente_id
        ) VALUES (?, 'Asignatura solo en F4', ?)
        """,
        (grado_id, fuente_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT codigo, codigo_estado, ects_estado FROM asignatura WHERE id = ?",
        (cursor.lastrowid,),
    ).fetchone()
    assert dict(fila) == {
        "codigo": None,
        "codigo_estado": "pendiente_de_verificar",
        "ects_estado": "pendiente_de_verificar",
    }


def test_insertar_asignatura_verificada_sin_codigo_falla_por_check(conn):
    """Un campo marcado `verificado` no puede quedar en NULL."""
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO asignatura (
                grado_id, codigo, nombre, codigo_estado, fuente_id
            ) VALUES (?, NULL, 'Asignatura sin codigo', 'verificado', ?)
            """,
            (grado_id, fuente_id),
        )


def test_relacion_documentada_con_guia_docente_de_la_asignatura_se_inserta(conn):
    """`origen='documentada'` con fuente guia_docente de esa asignatura funciona."""
    fuente_plan_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_plan_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_plan_id)
    fuente_guia_id = _crear_fuente_guia_docente(conn, asignatura_id)

    resultado_cursor = conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, texto, fuente_id, estado) "
        "VALUES ('CONT1', 'CONT', 'Texto de ejemplo', ?, 'verificado')",
        (fuente_plan_id,),
    )
    resultado_id = resultado_cursor.lastrowid

    conn.execute(
        """
        INSERT INTO relacion_asignatura_resultado (
            asignatura_id, resultado_id, origen, fuente_id, metodo_vinculo
        ) VALUES (?, ?, 'documentada', ?, 'texto_identico')
        """,
        (asignatura_id, resultado_id, fuente_guia_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT origen, metodo_vinculo FROM relacion_asignatura_resultado"
    ).fetchone()
    assert dict(fila) == {"origen": "documentada", "metodo_vinculo": "texto_identico"}


def test_relacion_documentada_sin_fuente_guia_docente_falla_por_trigger(conn):
    """RN-25: `documentada` sin `fuente_catalogo.tipo='guia_docente'` de esa
    asignatura debe fallar."""
    fuente_plan_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_plan_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_plan_id)

    resultado_cursor = conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, texto, fuente_id, estado) "
        "VALUES ('CONT1', 'CONT', 'Texto de ejemplo', ?, 'verificado')",
        (fuente_plan_id,),
    )
    resultado_id = resultado_cursor.lastrowid

    with pytest.raises(sqlite3.IntegrityError):
        # fuente_plan_id es de tipo 'plan', no 'guia_docente'.
        conn.execute(
            """
            INSERT INTO relacion_asignatura_resultado (
                asignatura_id, resultado_id, origen, fuente_id, metodo_vinculo
            ) VALUES (?, ?, 'documentada', ?, 'texto_identico')
            """,
            (asignatura_id, resultado_id, fuente_plan_id),
        )


def test_relacion_documentada_con_guia_docente_de_otra_asignatura_falla_por_trigger(conn):
    """RN-25: la guia docente debe ser de la *misma* asignatura."""
    fuente_plan_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_plan_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_plan_id, codigo="8800")
    otra_asignatura_id = _crear_asignatura_verificada(
        conn, grado_id, fuente_plan_id, codigo="8801"
    )
    # Guia docente que pertenece a otra_asignatura_id, no a asignatura_id.
    fuente_guia_otra_id = _crear_fuente_guia_docente(conn, otra_asignatura_id)

    resultado_cursor = conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, texto, fuente_id, estado) "
        "VALUES ('CONT1', 'CONT', 'Texto de ejemplo', ?, 'verificado')",
        (fuente_plan_id,),
    )
    resultado_id = resultado_cursor.lastrowid

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO relacion_asignatura_resultado (
                asignatura_id, resultado_id, origen, fuente_id, metodo_vinculo
            ) VALUES (?, ?, 'documentada', ?, 'texto_identico')
            """,
            (asignatura_id, resultado_id, fuente_guia_otra_id),
        )


def test_relacion_inferida_no_requiere_guia_docente(conn):
    """`origen='inferida'` no exige una fuente guia_docente ni metodo_vinculo."""
    fuente_plan_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_plan_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_plan_id)

    resultado_cursor = conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, texto, fuente_id, estado) "
        "VALUES ('CONT1', 'CONT', 'Texto de ejemplo', ?, 'verificado')",
        (fuente_plan_id,),
    )
    resultado_id = resultado_cursor.lastrowid

    conn.execute(
        """
        INSERT INTO relacion_asignatura_resultado (
            asignatura_id, resultado_id, origen
        ) VALUES (?, ?, 'inferida')
        """,
        (asignatura_id, resultado_id),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT origen, fuente_id, metodo_vinculo FROM relacion_asignatura_resultado"
    ).fetchone()
    assert dict(fila) == {"origen": "inferida", "fuente_id": None, "metodo_vinculo": None}


def test_resultado_aprendizaje_comp1_pendiente_sin_texto(conn):
    """COMP1 puede quedar con `texto NULL` mientras este `pendiente_de_verificar`."""
    fuente_id = _crear_fuente_plan(conn)

    conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, fuente_id, estado) "
        "VALUES ('COMP1', 'COMP', ?, 'pendiente_de_verificar')",
        (fuente_id,),
    )
    conn.commit()

    fila = conn.execute(
        "SELECT codigo, texto, estado FROM resultado_aprendizaje"
    ).fetchone()
    assert dict(fila) == {"codigo": "COMP1", "texto": None, "estado": "pendiente_de_verificar"}


def test_resultado_aprendizaje_verificado_sin_texto_falla_por_check(conn):
    """Un resultado `verificado` sin texto debe fallar por CHECK."""
    fuente_id = _crear_fuente_plan(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO resultado_aprendizaje (codigo, tipo, fuente_id, estado) "
            "VALUES ('COMP2', 'COMP', ?, 'verificado')",
            (fuente_id,),
        )
