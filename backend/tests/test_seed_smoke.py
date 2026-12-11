"""Pruebas de humo del seed completo (tarea 2.13).

Ejecuta el seed REAL (migraciones + todos los loaders + verificacion final)
una sola vez por modulo sobre una BD temporal y comprueba con SQL directo
las reglas de cierre del Bloque 2 (RN-22, RN-23, RN-25, REQ-02, REQ-29,
REQ-30). La idempotencia (12) ejecuta el comando dos veces sobre su propia BD.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.db.connection import get_connection  # noqa: E402
from app.db.seed import ejecutar_seed, main  # noqa: E402

TABLAS_CATALOGO = (
    "fuente_catalogo",
    "grado",
    "asignatura",
    "resultado_aprendizaje",
    "resultado_asignatura",
    "relacion_asignatura_resultado",
)

TABLAS_CONTEO = (
    "asignatura",
    "usuario",
    "asignacion",
    "matricula",
    "relacion_asignatura_resultado",
    "competencia",
    "regla_inferencia",
)


@pytest.fixture(scope="module")
def conn(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("seed_smoke") / "saturno.db"
    ejecutar_seed(db_path)
    c = get_connection(db_path)
    c.row_factory = sqlite3.Row
    try:
        yield c
    finally:
        c.close()


def _uno(conn, sql, params=()):
    return conn.execute(sql, params).fetchone()[0]


def _id_usuario(conn, nombre):
    fila = conn.execute("SELECT id FROM usuario WHERE nombre_demo = ?", (nombre,)).fetchone()
    assert fila is not None, f"No existe el usuario sintetico {nombre!r}"
    return fila[0]


# ---------------------------------------------------------------------------
# 1. Separacion catalogo / sintetico (RN-23)
# ---------------------------------------------------------------------------

class TestSeparacionCatalogoSintetico:
    @pytest.mark.parametrize("tabla", TABLAS_CATALOGO)
    def test_tabla_de_catalogo_no_tiene_columnas_ni_referencias_de_origen_sintetico(
        self, conn, tabla
    ):
        columnas = {r["name"] for r in conn.execute(f"PRAGMA table_info({tabla})")}
        assert not columnas & {"es_sintetico", "origen_dato", "estudiante_id", "usuario_id"}, (
            f"{tabla} tiene columnas de origen sintetico: {columnas}"
        )
        destinos = {r["table"] for r in conn.execute(f"PRAGMA foreign_key_list({tabla})")}
        assert "usuario" not in destinos, f"{tabla} referencia a usuario"

    def test_catalogo_cargado_y_no_vacio(self, conn):
        for tabla in TABLAS_CATALOGO:
            assert _uno(conn, f"SELECT COUNT(*) FROM {tabla}") > 0, f"{tabla} vacia"

    def test_ninguna_fuente_de_catalogo_es_sintetica(self, conn):
        n = _uno(
            conn,
            "SELECT COUNT(*) FROM fuente_catalogo WHERE lower(url) LIKE '%sintetic%' "
            "OR lower(codigo_fuente) LIKE '%sintetic%'",
        )
        assert n == 0

    def test_todos_los_usuarios_son_sinteticos(self, conn):
        assert _uno(conn, "SELECT COUNT(*) FROM usuario") > 0
        assert _uno(conn, "SELECT COUNT(*) FROM usuario WHERE es_sintetico <> 1") == 0

    def test_todas_las_matriculas_tienen_origen_expediente_sintetico(self, conn):
        assert _uno(conn, "SELECT COUNT(*) FROM matricula") > 0
        assert (
            _uno(conn, "SELECT COUNT(*) FROM matricula WHERE origen_dato <> 'expediente_sintetico'")
            == 0
        )

    def test_toda_competencia_tiene_ambito_prototipo(self, conn):
        assert _uno(conn, "SELECT COUNT(*) FROM competencia") > 0
        assert _uno(conn, "SELECT COUNT(*) FROM competencia WHERE ambito <> 'prototipo'") == 0

    def test_ningun_usuario_es_referenciado_desde_tablas_de_catalogo(self, conn):
        tablas = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        ofensores = []
        for t in TABLAS_CATALOGO:
            for fk in conn.execute(f"PRAGMA foreign_key_list({t})"):
                if fk["table"] == "usuario":
                    ofensores.append((t, fk["from"]))
        assert ofensores == [], f"Catalogo referencia usuario: {ofensores}"
        assert "usuario" in tablas


# ---------------------------------------------------------------------------
# 2. Creditos de matricula vs. ECTS del catalogo
# ---------------------------------------------------------------------------

class TestCreditosMatriculaCoincidenConCatalogo:
    def test_asignatura_sin_ects_verificados_nunca_tiene_matricula_coincide_catalogo(self, conn):
        n = _uno(
            conn,
            "SELECT COUNT(*) FROM matricula m JOIN asignatura a ON a.id = m.asignatura_id "
            "WHERE a.ects_estado <> 'verificado' AND m.creditos_estado = 'coincide_catalogo'",
        )
        assert n == 0

    def test_matricula_de_asignatura_con_ects_verificados_coincide_catalogo_y_ects(self, conn):
        total = _uno(
            conn,
            "SELECT COUNT(*) FROM matricula m JOIN asignatura a ON a.id = m.asignatura_id "
            "WHERE a.ects_estado = 'verificado'",
        )
        assert total > 0
        malas = _uno(
            conn,
            "SELECT COUNT(*) FROM matricula m JOIN asignatura a ON a.id = m.asignatura_id "
            "WHERE a.ects_estado = 'verificado' AND "
            "(m.creditos_estado <> 'coincide_catalogo' OR m.creditos <> a.ects)",
        )
        assert malas == 0


# ---------------------------------------------------------------------------
# 3. Relaciones documentadas (RN-25)
# ---------------------------------------------------------------------------

class TestRelacionesDocumentadasTienenFuenteGuiaDocentePropia:
    def test_toda_relacion_documentada_cita_guia_docente_de_su_propia_asignatura(self, conn):
        assert _uno(
            conn, "SELECT COUNT(*) FROM relacion_asignatura_resultado WHERE origen='documentada'"
        ) > 0
        malas = _uno(
            conn,
            "SELECT COUNT(*) FROM relacion_asignatura_resultado r "
            "LEFT JOIN fuente_catalogo f ON f.id = r.fuente_id "
            "WHERE r.origen = 'documentada' AND "
            "(f.id IS NULL OR f.tipo <> 'guia_docente' OR f.asignatura_id IS NOT r.asignatura_id)",
        )
        assert malas == 0


# ---------------------------------------------------------------------------
# 4. Creditos de cada expediente multiplo de 3
# ---------------------------------------------------------------------------

class TestCreditosExpedienteMultiplosDeTres:
    def test_suma_de_creditos_por_estudiante_es_multiplo_de_3(self, conn):
        filas = conn.execute(
            "SELECT estudiante_id, SUM(creditos) AS total FROM matricula GROUP BY estudiante_id"
        ).fetchall()
        assert filas
        no_multiplos = {f["estudiante_id"]: f["total"] for f in filas if f["total"] % 3 != 0}
        assert no_multiplos == {}


# ---------------------------------------------------------------------------
# 5. COMP1 pendiente y unico
# ---------------------------------------------------------------------------

class TestComp1PendienteDeVerificar:
    def test_comp1_pendiente_sin_texto(self, conn):
        fila = conn.execute(
            "SELECT estado, texto FROM resultado_aprendizaje WHERE codigo = 'COMP1'"
        ).fetchone()
        assert fila is not None
        assert fila["estado"] == "pendiente_de_verificar"
        assert fila["texto"] is None

    def test_comp1_es_el_unico_resultado_pendiente(self, conn):
        pendientes = [
            r[0]
            for r in conn.execute(
                "SELECT codigo FROM resultado_aprendizaje WHERE estado <> 'verificado'"
            )
        ]
        assert pendientes == ["COMP1"]


# ---------------------------------------------------------------------------
# 6-8. Catalogo real
# ---------------------------------------------------------------------------

class TestCatalogoReal:
    def test_34_asignaturas_verificadas_de_1o_a_3o_y_180_ects(self, conn):
        fila = conn.execute(
            "SELECT COUNT(*) AS n, SUM(ects) AS ects FROM asignatura "
            "WHERE curso BETWEEN 1 AND 3 AND ects_estado = 'verificado'"
        ).fetchone()
        assert fila["n"] == 34
        assert fila["ects"] == 180

    def test_23_asignaturas_con_52_relaciones_documentadas(self, conn):
        fila = conn.execute(
            "SELECT COUNT(*) AS n, COUNT(DISTINCT asignatura_id) AS asig "
            "FROM relacion_asignatura_resultado WHERE origen = 'documentada'"
        ).fetchone()
        assert fila["n"] == 52
        assert fila["asig"] == 23

    def test_ninguna_relacion_documentada_en_3o_4o_ni_en_solo_f4(self, conn):
        en_3o_4o = _uno(
            conn,
            "SELECT COUNT(*) FROM relacion_asignatura_resultado r "
            "JOIN asignatura a ON a.id = r.asignatura_id "
            "WHERE r.origen = 'documentada' AND a.curso IN (3, 4)",
        )
        en_solo_f4 = _uno(
            conn,
            "SELECT COUNT(*) FROM relacion_asignatura_resultado r "
            "JOIN asignatura a ON a.id = r.asignatura_id "
            "JOIN fuente_catalogo f ON f.id = a.fuente_id "
            "WHERE r.origen = 'documentada' AND f.codigo_fuente = 'F4'",
        )
        assert en_3o_4o == 0, "Hay relaciones documentadas en 3o/4o"
        assert en_solo_f4 == 0, "Hay relaciones documentadas en asignaturas solo-F4"

    def test_20_asignaturas_solo_f4_sin_ningun_campo_verificado(self, conn):
        filas = conn.execute(
            "SELECT a.* FROM asignatura a JOIN fuente_catalogo f ON f.id = a.fuente_id "
            "WHERE f.codigo_fuente = 'F4'"
        ).fetchall()
        assert len(filas) == 20
        for f in filas:
            for campo in (
                "codigo_estado",
                "curso_estado",
                "ects_estado",
                "tipologia_estado",
                "cuatrimestre_estado",
            ):
                assert f[campo] != "verificado", f"{f['nombre']}: {campo} verificado"
            for campo in ("codigo", "curso", "ects", "tipologia", "cuatrimestre"):
                assert f[campo] is None, f"{f['nombre']}: {campo} no es NULL"


# ---------------------------------------------------------------------------
# 9-10. Expedientes y asignaciones
# ---------------------------------------------------------------------------

class TestExpedientesYAsignaciones:
    @pytest.mark.parametrize("nombre,esperado", [("Lucía", 60), ("Marcos", 66), ("Elena", 30)])
    def test_creditos_del_expediente(self, conn, nombre, esperado):
        total = _uno(
            conn,
            "SELECT SUM(creditos) FROM matricula WHERE estudiante_id = ?",
            (_id_usuario(conn, nombre),),
        )
        assert total == esperado

    def test_mentor_1_tiene_6_asignaciones_activas(self, conn):
        mid = _id_usuario(conn, "Mentor 1")
        assert _uno(
            conn, "SELECT COUNT(*) FROM asignacion WHERE mentor_id = ? AND activa = 1", (mid,)
        ) == 6

    def test_mentor_2_tiene_solo_a_marcos_activo(self, conn):
        mid = _id_usuario(conn, "Mentor 2")
        est = [
            r[0]
            for r in conn.execute(
                "SELECT estudiante_id FROM asignacion WHERE mentor_id = ? AND activa = 1", (mid,)
            )
        ]
        assert est == [_id_usuario(conn, "Marcos")]


# ---------------------------------------------------------------------------
# 11. Escenarios
# ---------------------------------------------------------------------------

class TestEscenarios:
    @pytest.mark.parametrize("nombre", ["Pablo", "Daniel"])
    def test_inferida_pendiente_grado_bajo_con_una_evidencia(self, conn, nombre):
        eid = _id_usuario(conn, nombre)
        filas = conn.execute(
            "SELECT id, estado_inferencia, grado_confianza FROM competencia_estudiante "
            "WHERE estudiante_id = ? AND origen = 'inferida'",
            (eid,),
        ).fetchall()
        assert len(filas) == 1
        assert filas[0]["estado_inferencia"] == "pendiente"
        assert filas[0]["grado_confianza"] == "bajo"
        assert _uno(
            conn,
            "SELECT COUNT(*) FROM inferencia_evidencia WHERE competencia_estudiante_id = ?",
            (filas[0]["id"],),
        ) == 1

    def test_sofia_tiene_5_competencias_acreditadas(self, conn):
        assert _uno(
            conn,
            "SELECT COUNT(*) FROM competencia_estudiante "
            "WHERE estudiante_id = ? AND origen = 'acreditada'",
            (_id_usuario(conn, "Sofía"),),
        ) == 5

    def test_sofia_historial_conserva_disponibilidad_antigua_y_actual_tiene_la_nueva(self, conn):
        eid = _id_usuario(conn, "Sofía")
        hist = conn.execute(
            "SELECT valido_desde, valido_hasta FROM historial_version "
            "WHERE estudiante_id = ? AND categoria = 'contexto_disponibilidad'",
            (eid,),
        ).fetchall()
        assert len(hist) == 1
        assert hist[0]["valido_desde"].startswith("2024-01-15")
        assert hist[0]["valido_hasta"].startswith("2024-09-10")
        actual = _uno(
            conn, "SELECT actualizado_en FROM disponibilidad WHERE estudiante_id = ?", (eid,)
        )
        assert actual.startswith("2024-09-10")

    def test_irene_tiene_exactamente_2_necesidades_funcionales(self, conn):
        assert _uno(
            conn,
            "SELECT COUNT(*) FROM necesidad_funcional WHERE estudiante_id = ?",
            (_id_usuario(conn, "Irene"),),
        ) == 2

    @pytest.mark.parametrize(
        "tabla",
        ["experiencia", "competencia_estudiante", "objetivo", "disponibilidad"],
    )
    def test_elena_no_tiene_datos_en(self, conn, tabla):
        assert _uno(
            conn,
            f"SELECT COUNT(*) FROM {tabla} WHERE estudiante_id = ?",
            (_id_usuario(conn, "Elena"),),
        ) == 0


# ---------------------------------------------------------------------------
# 12. Sin duplicados / idempotencia
# ---------------------------------------------------------------------------

def _recuentos(db_path) -> dict[str, int]:
    c = get_connection(db_path)
    try:
        return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLAS_CONTEO}
    finally:
        c.close()


class TestIdempotenciaSinDuplicados:
    def test_dos_ejecuciones_consecutivas_dejan_los_mismos_recuentos(self, tmp_path):
        db_path = tmp_path / "saturno.db"
        assert main(["--db-path", str(db_path)]) == 0
        primera = _recuentos(db_path)
        assert main(["--db-path", str(db_path)]) == 0
        segunda = _recuentos(db_path)
        assert all(v > 0 for v in primera.values()), primera
        assert primera == segunda

    def test_no_hay_codigos_de_asignatura_duplicados(self, conn):
        dup = conn.execute(
            "SELECT codigo, COUNT(*) FROM asignatura WHERE codigo IS NOT NULL "
            "GROUP BY codigo HAVING COUNT(*) > 1"
        ).fetchall()
        assert dup == []

    def test_integridad_y_claves_foraneas_sin_violaciones(self, conn):
        assert _uno(conn, "PRAGMA integrity_check") == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

    def test_no_hay_filas_duplicadas_en_claves_naturales(self, conn):
        consultas = {
            "usuario.nombre_demo": "SELECT nombre_demo FROM usuario GROUP BY 1 HAVING COUNT(*)>1",
            "competencia.codigo": "SELECT codigo FROM competencia GROUP BY 1 HAVING COUNT(*)>1",
            "resultado_aprendizaje.codigo": (
                "SELECT codigo FROM resultado_aprendizaje GROUP BY 1 HAVING COUNT(*)>1"
            ),
            "asignacion": (
                "SELECT mentor_id, estudiante_id FROM asignacion "
                "GROUP BY 1, 2 HAVING COUNT(*)>1"
            ),
            "matricula": (
                "SELECT estudiante_id, asignatura_id FROM matricula "
                "GROUP BY 1, 2 HAVING COUNT(*)>1"
            ),
            "relacion_documentada": (
                "SELECT asignatura_id, resultado_id, resultado_asignatura_id "
                "FROM relacion_asignatura_resultado WHERE origen='documentada' "
                "GROUP BY 1, 2, 3 HAVING COUNT(*)>1"
            ),
        }
        for nombre, sql in consultas.items():
            assert conn.execute(sql).fetchall() == [], f"Duplicados en {nombre}"
