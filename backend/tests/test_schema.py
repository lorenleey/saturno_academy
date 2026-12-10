"""Pruebas de esquema consolidadas (migraciones 001-007).

Cubre la tarea 1.12: aplica las migraciones 001-007 completas sobre una
BD en memoria y verifica, en un unico fichero, al menos un `CHECK` o
trigger clave por cada tabla con una restriccion relevante.

Este fichero es una capa de humo consolidada y deliberadamente NO
reemplaza ni duplica exhaustivamente las pruebas detalladas que ya
existen en `test_migration_001.py` a `test_migration_007.py` (esas
cubren, para cada migracion, bastantes mas casos: insercion valida,
distintos tipos de FK, columnas derivadas, etc.). Aqui solo se
selecciona, por tabla, el caso que mejor demuestra que su restriccion
principal esta activa cuando TODAS las migraciones estan aplicadas
juntas (lo que `test_migration_NNN.py` no comprueba siempre: varios de
ellos aplican solo un subconjunto de migraciones para probar una en
aislamiento).

Requisitos: REQ-29, REQ-30, RN-22, RN-23.
"""

import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import run_migrations

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "app" / "db" / "migrations"

VERSIONES_ESPERADAS = {
    "001_usuarios_asignaciones",
    "002_catalogo_ufv",
    "003_taxonomia_prototipo",
    "004_expediente_sintetico",
    "005_experiencias_competencias",
    "006_informacion_temporal",
    "007_historial_trazabilidad",
}


@pytest.fixture()
def conn():
    """Conexion en memoria con las migraciones 001-007 ya aplicadas."""
    connection = get_connection(":memory:")
    resultados = run_migrations(connection, migrations_dir=MIGRATIONS_DIR)
    versiones_aplicadas = {r.version for r in resultados if r.applied}
    assert VERSIONES_ESPERADAS <= versiones_aplicadas
    yield connection
    connection.close()


# ---------------------------------------------------------------------------
# Helpers de fixtures (replican el patron de los test_migration_NNN.py).
# ---------------------------------------------------------------------------


def _crear_usuario(conn: sqlite3.Connection, rol: str, nombre: str = "Estudiante Demo") -> int:
    return conn.execute(
        "INSERT INTO usuario (nombre_demo, rol) VALUES (?, ?)", (nombre, rol)
    ).lastrowid


def _crear_fuente_plan(conn: sqlite3.Connection) -> int:
    return conn.execute(
        "INSERT INTO fuente_catalogo (codigo_fuente, tipo, url) "
        "VALUES ('F1', 'plan', 'https://ufv.example/f1')"
    ).lastrowid


def _crear_fuente_guia_docente(conn: sqlite3.Connection, asignatura_id: int) -> int:
    return conn.execute(
        "INSERT INTO fuente_catalogo (codigo_fuente, tipo, asignatura_id, url) "
        "VALUES ('F3', 'guia_docente', ?, 'https://ufv.example/f3')",
        (asignatura_id,),
    ).lastrowid


def _crear_grado(conn: sqlite3.Connection, fuente_id: int) -> int:
    return conn.execute(
        "INSERT INTO grado (nombre, institucion, ects_totales, duracion_anios, fuente_id) "
        "VALUES ('Grado en Ingenieria Informatica', 'UFV', 240, 4, ?)",
        (fuente_id,),
    ).lastrowid


def _crear_asignatura_verificada(
    conn: sqlite3.Connection, grado_id: int, fuente_id: int, codigo: str = "8800", ects: int = 6
) -> int:
    return conn.execute(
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
    ).lastrowid


def _crear_competencia(conn: sqlite3.Connection, codigo: str = "DESARROLLO_WEB") -> int:
    return conn.execute(
        "INSERT INTO competencia (codigo, nombre) VALUES (?, 'Desarrollo Web')", (codigo,)
    ).lastrowid


def _crear_experiencia(conn: sqlite3.Connection, estudiante_id: int) -> int:
    return conn.execute(
        "INSERT INTO experiencia (estudiante_id, tipo, titulo) "
        "VALUES (?, 'proyecto', 'Proyecto web personal')",
        (estudiante_id,),
    ).lastrowid


def _crear_competencia_estudiante_acreditada(
    conn: sqlite3.Connection, estudiante_id: int, competencia_id: int
) -> int:
    return conn.execute(
        "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen) "
        "VALUES (?, ?, 'acreditada')",
        (estudiante_id, competencia_id),
    ).lastrowid


def _crear_evidencia_de_competencia(
    conn: sqlite3.Connection, estudiante_id: int, competencia_estudiante_id: int
) -> int:
    return conn.execute(
        "INSERT INTO evidencia (estudiante_id, tipo_evidencia, subtipo, titulo, competencia_estudiante_id) "
        "VALUES (?, 'de_competencia', 'titulo', 'Titulo oficial', ?)",
        (estudiante_id, competencia_estudiante_id),
    ).lastrowid


def _crear_matricula(conn: sqlite3.Connection, estudiante_id: int, asignatura_id: int, ects: int) -> int:
    return conn.execute(
        """
        INSERT INTO matricula (
            estudiante_id, asignatura_id, estado, creditos, creditos_estado
        ) VALUES (?, ?, 'aprobada', ?, 'coincide_catalogo')
        """,
        (estudiante_id, asignatura_id, ects),
    ).lastrowid


# ---------------------------------------------------------------------------
# Las migraciones se aplican todas juntas, sin error.
# ---------------------------------------------------------------------------


def test_migraciones_001_a_007_se_aplican_todas_juntas_sin_error(conn):
    """Smoke test global: las 7 migraciones estan aplicadas y sus tablas existen."""
    tablas = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }

    assert {
        "usuario", "asignacion", "perfil_estudiante",
        "fuente_catalogo", "grado", "asignatura", "resultado_aprendizaje",
        "resultado_asignatura", "relacion_asignatura_resultado",
        "competencia", "competencia_relacion", "asignatura_competencia",
        "regla_inferencia", "experiencia_tema",
        "matricula", "autoevaluacion_resultado",
        "experiencia", "evidencia", "competencia_estudiante",
        "conflicto_competencia", "inferencia_evidencia", "inferencia_evento",
        "acreditacion",
        "interes", "objetivo", "objetivo_competencia", "disponibilidad",
        "preferencia_aprendizaje", "catalogo_necesidad", "necesidad_funcional",
        "visibilidad_categoria", "catalogo_finalidad_dato",
        "historial_version", "registro_modificacion", "registro_eliminacion",
        "acceso_mentor_log", "grafo_proyeccion_estado",
    } <= tablas


# ---------------------------------------------------------------------------
# Migracion 001: usuarios y asignaciones.
# ---------------------------------------------------------------------------


def test_usuario_rol_invalido_falla_por_check(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO usuario (nombre_demo, rol) VALUES ('Impostor', 'admin')")


def test_asignacion_roles_invertidos_falla_por_trigger(conn):
    mentor_id = _crear_usuario(conn, "mentor", "Mentor 1")
    estudiante_id = _crear_usuario(conn, "estudiante", "Pablo")

    with pytest.raises(sqlite3.IntegrityError):
        # mentor_id apunta a un estudiante y viceversa: roles invertidos.
        conn.execute(
            "INSERT INTO asignacion (mentor_id, estudiante_id) VALUES (?, ?)",
            (estudiante_id, mentor_id),
        )


def test_perfil_estudiante_con_usuario_inexistente_falla_por_fk(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO perfil_estudiante (usuario_id) VALUES (999)")


# ---------------------------------------------------------------------------
# Migracion 002: catalogo oficial UFV.
# ---------------------------------------------------------------------------


def test_fuente_catalogo_tipo_invalido_falla_por_check(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO fuente_catalogo (codigo_fuente, tipo, url) "
            "VALUES ('F1', 'resumen', 'https://ufv.example/f1')"
        )


def test_asignatura_ects_estado_invalido_falla_por_check(conn):
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO asignatura (
                grado_id, codigo, nombre, ects, ects_estado, fuente_id
            ) VALUES (?, '8801', 'Calculo', 6, 'desconocido', ?)
            """,
            (grado_id, fuente_id),
        )


def test_resultado_aprendizaje_verificado_sin_texto_falla_por_check(conn):
    fuente_id = _crear_fuente_plan(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO resultado_aprendizaje (codigo, tipo, fuente_id, estado) "
            "VALUES ('COMP2', 'COMP', ?, 'verificado')",
            (fuente_id,),
        )


def test_relacion_documentada_sin_fuente_guia_docente_falla_por_trigger(conn):
    """RN-25: una relacion `documentada` exige `fuente_catalogo.tipo='guia_docente'`
    de la misma asignatura."""
    fuente_plan_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_plan_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_plan_id)
    resultado_id = conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, texto, fuente_id, estado) "
        "VALUES ('CONT1', 'CONT', 'Texto de ejemplo', ?, 'verificado')",
        (fuente_plan_id,),
    ).lastrowid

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


# ---------------------------------------------------------------------------
# Migracion 003: taxonomia del prototipo y reglas de inferencia.
# ---------------------------------------------------------------------------


def test_competencia_con_ambito_distinto_de_prototipo_falla_por_check(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO competencia (codigo, nombre, ambito) "
            "VALUES ('OFICIAL1', 'Competencia oficial', 'oficial')"
        )


def test_asignatura_competencia_con_origen_distinto_de_inferida_falla_por_check(conn):
    """RN-25 / REQ-30 AC5: toda relacion asignatura-competencia es inferida."""
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id)
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO asignatura_competencia (asignatura_id, competencia_id, origen) "
            "VALUES (?, ?, 'documentada')",
            (asignatura_id, competencia_id),
        )


def test_regla_inferencia_con_fuente_tipo_invalido_falla_por_check(conn):
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO regla_inferencia (fuente_tipo, criterio_json, competencia_id, peso) "
            "VALUES ('matricula', '{}', ?, 1)",
            (competencia_id,),
        )


def test_competencia_relacion_consigo_misma_falla_por_check(conn):
    competencia_id = _crear_competencia(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO competencia_relacion (origen_id, destino_id, tipo) VALUES (?, ?, 'relacionada')",
            (competencia_id, competencia_id),
        )


# ---------------------------------------------------------------------------
# Migracion 004: expediente sintetico.
# ---------------------------------------------------------------------------


def test_matricula_con_ects_verificados_y_creditos_distintos_falla_por_trigger(conn):
    """RN-23: con ECTS verificados, `creditos` debe coincidir con `asignatura.ects`."""
    estudiante_id = _crear_usuario(conn, "estudiante")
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


def test_autoevaluacion_resultado_con_ambos_resultados_falla_por_check(conn):
    """RN-24: exactamente uno de `resultado_id`/`resultado_asignatura_id`."""
    estudiante_id = _crear_usuario(conn, "estudiante")
    fuente_id = _crear_fuente_plan(conn)
    grado_id = _crear_grado(conn, fuente_id)
    asignatura_id = _crear_asignatura_verificada(conn, grado_id, fuente_id, ects=6)
    matricula_id = _crear_matricula(conn, estudiante_id, asignatura_id, ects=6)
    resultado_id = conn.execute(
        "INSERT INTO resultado_aprendizaje (codigo, tipo, texto, fuente_id, estado) "
        "VALUES ('CONT1', 'CONT', 'Texto de ejemplo', ?, 'verificado')",
        (fuente_id,),
    ).lastrowid
    resultado_asignatura_id = conn.execute(
        "INSERT INTO resultado_asignatura (asignatura_id, texto) VALUES (?, 'Resultado propio')",
        (asignatura_id,),
    ).lastrowid

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO autoevaluacion_resultado (
                estudiante_id, matricula_id, resultado_id, resultado_asignatura_id
            ) VALUES (?, ?, ?, ?)
            """,
            (estudiante_id, matricula_id, resultado_id, resultado_asignatura_id),
        )


# ---------------------------------------------------------------------------
# Migracion 005: experiencias, evidencias y competencias del estudiante.
# ---------------------------------------------------------------------------


def test_evidencia_de_experiencia_sin_experiencia_id_falla_por_check(conn):
    estudiante_id = _crear_usuario(conn, "estudiante")

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO evidencia (estudiante_id, tipo_evidencia, titulo) "
            "VALUES (?, 'de_experiencia', 'Certificado de participacion')",
            (estudiante_id,),
        )


def test_competencia_estudiante_inferida_con_nivel_falla_por_check(conn):
    """RN-05: una inferida muestra confianza, no nivel."""
    estudiante_id = _crear_usuario(conn, "estudiante")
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


def test_acreditacion_con_evidencia_no_de_competencia_falla_por_trigger(conn):
    """RN-24 / criterio de la tarea 1.9: solo una evidencia `de_competencia` acredita."""
    estudiante_id = _crear_usuario(conn, "estudiante")
    competencia_id = _crear_competencia(conn)
    competencia_estudiante_id = _crear_competencia_estudiante_acreditada(
        conn, estudiante_id, competencia_id
    )
    experiencia_id = _crear_experiencia(conn, estudiante_id)
    evidencia_id = conn.execute(
        "INSERT INTO evidencia (estudiante_id, tipo_evidencia, titulo, experiencia_id) "
        "VALUES (?, 'de_experiencia', 'Certificado de participacion', ?)",
        (estudiante_id, experiencia_id),
    ).lastrowid

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO acreditacion (competencia_estudiante_id, evidencia_id) VALUES (?, ?)",
            (competencia_estudiante_id, evidencia_id),
        )


def test_conflicto_competencia_misma_fila_en_ambos_lados_falla_por_check(conn):
    """RN-20: `declarada_id` y `acreditada_id` deben ser filas distintas."""
    estudiante_id = _crear_usuario(conn, "estudiante")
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


def test_inferencia_evento_con_accion_invalida_falla_por_check(conn):
    estudiante_id = _crear_usuario(conn, "estudiante")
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


# ---------------------------------------------------------------------------
# Migracion 006: informacion temporal y opcional.
# ---------------------------------------------------------------------------


def test_necesidad_funcional_con_codigo_fuera_de_catalogo_falla_por_fk(conn):
    """RN-09/RN-10/RN-11: sin texto libre, solo codigos del catalogo cerrado."""
    estudiante_id = _crear_usuario(conn, "estudiante")

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO necesidad_funcional (estudiante_id, codigo) VALUES (?, 'diagnostico_tdah')",
            (estudiante_id,),
        )


def test_visibilidad_categoria_con_categoria_invalida_falla_por_check(conn):
    estudiante_id = _crear_usuario(conn, "estudiante")

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO visibilidad_categoria (estudiante_id, categoria) VALUES (?, 'objetivos')",
            (estudiante_id,),
        )


def test_disponibilidad_con_franja_invalida_falla_por_trigger(conn):
    estudiante_id = _crear_usuario(conn, "estudiante")

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO disponibilidad (
                estudiante_id, horas_semanales, franjas_json, modalidad, carga_deseada
            ) VALUES (?, 10, '["madrugada"]', 'online', 'moderada')
            """,
            (estudiante_id,),
        )


def test_preferencia_aprendizaje_con_estrategia_rigida_falla_por_trigger(conn):
    """RN-18: categorias rigidas (visual/auditivo/kinestesico) no son validas."""
    estudiante_id = _crear_usuario(conn, "estudiante")

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO preferencia_aprendizaje (
                estudiante_id, estrategias_json, formato_sesion
            ) VALUES (?, '["visual"]', 'sesiones_cortas')
            """,
            (estudiante_id,),
        )


# ---------------------------------------------------------------------------
# Migracion 007: historial, trazabilidad y auditoria.
# ---------------------------------------------------------------------------


def test_historial_version_con_categoria_fuera_de_lista_falla_por_check(conn):
    estudiante_id = _crear_usuario(conn, "estudiante")

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO historial_version (
                estudiante_id, categoria, entidad_id, version_n, snapshot_json
            ) VALUES (?, 'necesidades_funcionales', 1, 1, '{}')
            """,
            (estudiante_id,),
        )


def test_acceso_mentor_log_con_resultado_invalido_falla_por_check(conn):
    mentor_id = _crear_usuario(conn, "mentor", "Mentor 1")

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO acceso_mentor_log (
                mentor_id, estudiante_id_solicitado, recurso, resultado
            ) VALUES (?, 1, '/mentor/students/1/summary', 'parcial')
            """,
            (mentor_id,),
        )


def test_grafo_proyeccion_estado_con_estado_invalido_falla_por_check(conn):
    estudiante_id = _crear_usuario(conn, "estudiante")

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO grafo_proyeccion_estado (estudiante_id, estado) VALUES (?, 'desconocido')",
            (estudiante_id,),
        )
