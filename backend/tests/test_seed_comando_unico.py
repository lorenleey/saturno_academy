"""Pruebas del comando unico de seed (tarea 2.6).

Cubre:
1. La clasificacion de discrepancias (bloqueantes vs. advertencias
   esperadas) sobre informes sinteticos construidos con
   `ResultadoComparacion`, segun las reglas EXACTAS documentadas en
   `app.db.seed`, incluida la excepcion cerrada de "resultados_globales"
   para HAB1/COMP2/COMP4 (gap conocido del extractor en F2, ver
   `seeds/catalogo_real/NOTAS_VERIFICACION.md`).
2. El camino de exito del comando: migraciones + los 5 seeds (2.2-2.5 y
   2.7) con los datos reales de `seeds/catalogo_real/`,
   `seeds/prototipo/` y `seeds/sintetico/`, simulando (monkeypatch) que
   la verificacion final no encuentra discrepancias, para probar de
   forma aislada el mecanismo de carga + commit + resumen, y que
   ejecutar el comando dos veces consecutivas sobre una BD nueva
   termina en exito ambas veces.
3. El camino de exito CON los datos y la verificacion REALES (sin
   monkeypatch): la verificacion final encuentra, ademas de las ~33
   advertencias esperadas de "relaciones" (gap del extractor en F3), 3
   advertencias esperadas mas en "resultados_globales" (HAB1, COMP2,
   COMP4: mismo gap del extractor, ahora en F2 - ver
   `TestComandoUnicoConDatosYVerificacionReales`), y el comando termina
   en exito (commit) con todos los datos cargados.

Requisitos: RN-22, RN-23.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import app.db.seed as seed_module  # noqa: E402
from app.db.connection import get_connection  # noqa: E402
from app.db.seed import (  # noqa: E402
    clasificar_discrepancias,
    ejecutar_seed,
    main,
)
from tools.verificar_catalogo import ResultadoComparacion  # noqa: E402


def _informe(disc_asignaturas=None, disc_resultados=None, disc_relaciones=None) -> dict:
    """Construye un informe minimo con la misma forma que `ejecutar_verificacion`."""
    return {
        "asignaturas": {"comparacion": ResultadoComparacion(True, None, disc_asignaturas or [])},
        "resultados_globales": {
            "comparacion": ResultadoComparacion(True, None, disc_resultados or [])
        },
        "relaciones": {"comparacion": ResultadoComparacion(True, None, disc_relaciones or [])},
    }


# ---------------------------------------------------------------------------
# 1. Clasificacion de discrepancias (informes sinteticos)
# ---------------------------------------------------------------------------

class TestClasificarDiscrepancias:
    def test_cualquier_discrepancia_de_asignaturas_bloquea(self):
        informe = _informe(
            disc_asignaturas=[
                {"asignatura": "9001", "campo": "ects", "valor_esperado": "6", "valor_encontrado": "9"}
            ]
        )
        clasificadas = clasificar_discrepancias(informe)
        assert len(clasificadas) == 1
        assert clasificadas[0].seccion == "asignaturas"
        assert clasificadas[0].bloqueante is True

    @pytest.mark.parametrize("codigo", ["HAB1", "COMP2", "COMP4"])
    def test_resultado_global_texto_hab1_comp2_comp4_no_bloquea_gap_conocido(self, codigo):
        """Gap conocido del extractor tambien detectado en F2 (misma clase
        de limitacion ya documentada para F3, ver
        NOTAS_VERIFICACION.md): lista cerrada y explicita de 3 codigos,
        solo para discrepancias de campo "texto"."""
        informe = _informe(
            disc_resultados=[
                {"asignatura": codigo, "campo": "texto", "valor_esperado": "a", "valor_encontrado": "b"}
            ]
        )
        clasificadas = clasificar_discrepancias(informe)
        assert clasificadas[0].bloqueante is False

    def test_resultado_global_otro_codigo_distinto_de_la_excepcion_bloquea(self):
        """Un codigo distinto de HAB1/COMP2/COMP4 (p. ej. CONT1) sigue
        bloqueando aunque el campo sea "texto"."""
        informe = _informe(
            disc_resultados=[
                {"asignatura": "CONT1", "campo": "texto", "valor_esperado": "a", "valor_encontrado": "b"}
            ]
        )
        clasificadas = clasificar_discrepancias(informe)
        assert clasificadas[0].bloqueante is True

    def test_resultado_global_hab1_con_campo_distinto_de_texto_bloquea(self):
        """La excepcion es exclusiva del campo "texto": HAB1 con un campo
        distinto (p. ej. "(existencia)") sigue bloqueando."""
        informe = _informe(
            disc_resultados=[
                {
                    "asignatura": "HAB1",
                    "campo": "(existencia)",
                    "valor_esperado": "presente",
                    "valor_encontrado": "ausente en seed",
                }
            ]
        )
        clasificadas = clasificar_discrepancias(informe)
        assert clasificadas[0].bloqueante is True

    def test_relacion_ausente_en_fuente_no_bloquea_gap_conocido(self):
        """El seed tiene la relacion (verificada manualmente) pero el
        extractor automatico no la reconstruyo: NOTAS_VERIFICACION.md."""
        informe = _informe(
            disc_relaciones=[
                {
                    "asignatura": "8800",
                    "campo": "relacion(HAB1)",
                    "valor_esperado": "ausente en fuente",
                    "valor_encontrado": "presente en seed",
                }
            ]
        )
        clasificadas = clasificar_discrepancias(informe)
        assert clasificadas[0].bloqueante is False

    def test_relacion_ausente_en_seed_bloquea(self):
        """El verificador reconstruyo una relacion que no esta en el CSV: inesperado."""
        informe = _informe(
            disc_relaciones=[
                {
                    "asignatura": "8800",
                    "campo": "relacion(CONT1)",
                    "valor_esperado": "presente",
                    "valor_encontrado": "ausente en seed",
                }
            ]
        )
        clasificadas = clasificar_discrepancias(informe)
        assert clasificadas[0].bloqueante is True

    def test_metodo_vinculo_distinto_bloquea(self):
        informe = _informe(
            disc_relaciones=[
                {
                    "asignatura": "8800",
                    "campo": "metodo_vinculo(CONT1)",
                    "valor_esperado": "texto_identico",
                    "valor_encontrado": "otro",
                }
            ]
        )
        assert clasificar_discrepancias(informe)[0].bloqueante is True

    def test_revision_manual_distinto_bloquea(self):
        informe = _informe(
            disc_relaciones=[
                {
                    "asignatura": "8822",
                    "campo": "revision_manual(CONT1)",
                    "valor_esperado": "1",
                    "valor_encontrado": "0",
                }
            ]
        )
        assert clasificar_discrepancias(informe)[0].bloqueante is True

    def test_mezcla_bloqueantes_y_no_bloqueantes_se_distingue_correctamente(self):
        informe = _informe(
            disc_relaciones=[
                {
                    "asignatura": "8800",
                    "campo": "relacion(HAB1)",
                    "valor_esperado": "ausente en fuente",
                    "valor_encontrado": "presente en seed",
                },
                {
                    "asignatura": "8801",
                    "campo": "relacion(CONT1)",
                    "valor_esperado": "presente",
                    "valor_encontrado": "ausente en seed",
                },
                {
                    "asignatura": "8822",
                    "campo": "revision_manual(CONT2)",
                    "valor_esperado": "1",
                    "valor_encontrado": "0",
                },
            ]
        )
        clasificadas = clasificar_discrepancias(informe)
        bloqueantes = [c for c in clasificadas if c.bloqueante]
        no_bloqueantes = [c for c in clasificadas if not c.bloqueante]

        assert len(clasificadas) == 3
        assert len(no_bloqueantes) == 1
        assert no_bloqueantes[0].discrepancia["asignatura"] == "8800"
        assert {c.discrepancia["asignatura"] for c in bloqueantes} == {"8801", "8822"}


# ---------------------------------------------------------------------------
# 2. Camino de exito (verificacion simulada sin discrepancias)
# ---------------------------------------------------------------------------

@pytest.fixture()
def informe_sin_discrepancias() -> dict:
    return _informe()


class TestComandoUnicoCaminoDeExito:
    """Prueba el mecanismo de carga + commit + resumen de forma aislada
    del hallazgo real descrito en `TestComandoUnicoAbortaSinDatosParciales`
    (simula, via monkeypatch, que la verificacion final no encuentra
    discrepancias). Los 4 seeds (2.2-2.5) se cargan con los datos reales
    de `seeds/catalogo_real/` y `seeds/prototipo/`.
    """

    def test_termina_en_exito_y_los_totales_coinciden_con_los_seeds(
        self, tmp_path, monkeypatch, informe_sin_discrepancias
    ):
        monkeypatch.setattr(
            seed_module, "ejecutar_verificacion", lambda **kwargs: informe_sin_discrepancias
        )
        db_path = tmp_path / "saturno.db"

        resumen = ejecutar_seed(db_path)

        assert resumen.catalogo_real.total_asignaturas == 34
        assert resumen.catalogo_real.total_resultados == 26
        assert resumen.relaciones_documentadas.total_relaciones == 52
        assert resumen.asignaturas_solo_f4.total_asignaturas == 20
        assert resumen.taxonomia_prototipo.total_competencias >= 12
        assert resumen.usuarios_sinteticos.total_mentores == 2
        assert resumen.usuarios_sinteticos.total_estudiantes == 7
        assert resumen.usuarios_sinteticos.total_asignaciones == 7
        assert resumen.advertencias_esperadas == ()

        conn = get_connection(db_path)
        try:
            total_asignaturas = conn.execute("SELECT COUNT(*) FROM asignatura").fetchone()[0]
            total_competencias = conn.execute("SELECT COUNT(*) FROM competencia").fetchone()[0]
            total_usuarios = conn.execute("SELECT COUNT(*) FROM usuario").fetchone()[0]
            total_asignaciones_activas = conn.execute(
                "SELECT COUNT(*) FROM asignacion WHERE activa = 1"
            ).fetchone()[0]
        finally:
            conn.close()

        assert total_asignaturas == 34 + 20  # 1o-3o curso + solo-F4
        assert total_competencias == resumen.taxonomia_prototipo.total_competencias
        assert total_usuarios == 9  # 2 mentores + 7 estudiantes (tarea 2.7)
        assert total_asignaciones_activas == 7  # 6 de Mentor 1 + 1 de Mentor 2

    def test_ejecutar_el_comando_dos_veces_sobre_una_bd_nueva_termina_en_exito_ambas(
        self, tmp_path, monkeypatch, informe_sin_discrepancias
    ):
        monkeypatch.setattr(
            seed_module, "ejecutar_verificacion", lambda **kwargs: informe_sin_discrepancias
        )
        db_path = tmp_path / "saturno.db"

        codigo_primera_ejecucion = main(["--db-path", str(db_path)])
        codigo_segunda_ejecucion = main(["--db-path", str(db_path)])

        assert codigo_primera_ejecucion == 0
        assert codigo_segunda_ejecucion == 0

        conn = get_connection(db_path)
        try:
            total_asignaturas = conn.execute("SELECT COUNT(*) FROM asignatura").fetchone()[0]
        finally:
            conn.close()
        # Sin duplicados: la segunda ejecucion recreo la BD, no acumulo filas.
        assert total_asignaturas == 34 + 20


# ---------------------------------------------------------------------------
# 3. Camino de exito con los datos y la verificacion REALES (sin monkeypatch)
# ---------------------------------------------------------------------------

class TestComandoUnicoConDatosYVerificacionReales:
    def test_ejecutar_seed_con_datos_reales_termina_en_exito_con_36_advertencias_esperadas(
        self, tmp_path
    ):
        """Hallazgo real (no sintetico, reportado junto con esta tarea): al
        ejecutar `ejecutar_seed` con los directorios reales por defecto
        (sin monkeypatch), la verificacion final
        (`tools.verificar_catalogo.ejecutar_verificacion`) reconstruye con
        errores de deshifenacion 3 resultados de aprendizaje globales
        (HAB1, COMP2, COMP4: "tecnicas" queda "tec nicas", y
        "end-to-end"/"on-site" pierden su guion). Esto es el mismo gap
        conocido del extractor ya documentado para las relaciones de F3
        (ver `seeds/catalogo_real/NOTAS_VERIFICACION.md`), no un error de
        datos: por eso ya NO bloquea (ver
        `_es_discrepancia_resultado_global_bloqueante`), y el comando debe
        terminar en exito (commit), con esas 3 discrepancias mas las
        ~33 de "relaciones" registradas como advertencias esperadas.
        """
        db_path = tmp_path / "saturno.db"

        resumen = ejecutar_seed(db_path)

        codigos_resultados_globales = {
            c.discrepancia["asignatura"]
            for c in resumen.advertencias_esperadas
            if c.seccion == "resultados_globales"
        }
        advertencias_relaciones = [
            c for c in resumen.advertencias_esperadas if c.seccion == "relaciones"
        ]

        assert codigos_resultados_globales == {"HAB1", "COMP2", "COMP4"}
        assert all(
            c.discrepancia["campo"] == "texto"
            for c in resumen.advertencias_esperadas
            if c.seccion == "resultados_globales"
        )
        assert len(advertencias_relaciones) >= 30  # ~33, gap conocido de F3
        assert len(resumen.advertencias_esperadas) == len(codigos_resultados_globales) + len(
            advertencias_relaciones
        )

        assert resumen.catalogo_real.total_asignaturas == 34
        assert resumen.catalogo_real.total_resultados == 26
        assert resumen.relaciones_documentadas.total_relaciones == 52
        assert resumen.asignaturas_solo_f4.total_asignaturas == 20
        assert resumen.usuarios_sinteticos.total_mentores == 2
        assert resumen.usuarios_sinteticos.total_estudiantes == 7
        assert resumen.usuarios_sinteticos.total_asignaciones == 7

        conn = get_connection(db_path)
        try:
            total_asignaturas = conn.execute("SELECT COUNT(*) FROM asignatura").fetchone()[0]
            total_resultados = conn.execute(
                "SELECT COUNT(*) FROM resultado_aprendizaje"
            ).fetchone()[0]
            total_competencias = conn.execute("SELECT COUNT(*) FROM competencia").fetchone()[0]
            total_usuarios = conn.execute("SELECT COUNT(*) FROM usuario").fetchone()[0]
            total_asignaciones_activas = conn.execute(
                "SELECT COUNT(*) FROM asignacion WHERE activa = 1"
            ).fetchone()[0]
        finally:
            conn.close()

        assert total_asignaturas == 34 + 20
        assert total_resultados == 26
        assert total_competencias == resumen.taxonomia_prototipo.total_competencias
        assert total_usuarios == 9
        assert total_asignaciones_activas == 7

    def test_comando_real_dos_veces_consecutivas_sobre_bd_nueva_termina_en_exito_ambas(
        self, tmp_path
    ):
        """Criterio de finalizacion EXACTO de la tarea 2.6, con `main()` y
        `--db-path`, sin monkeypatch (migraciones + seeds + verificacion
        final reales): ejecutar el comando dos veces consecutivas sobre
        una BD nueva termina ambas en exito."""
        db_path = tmp_path / "saturno.db"

        codigo_primera_ejecucion = main(["--db-path", str(db_path)])
        codigo_segunda_ejecucion = main(["--db-path", str(db_path)])

        assert codigo_primera_ejecucion == 0
        assert codigo_segunda_ejecucion == 0

        conn = get_connection(db_path)
        try:
            total_asignaturas = conn.execute("SELECT COUNT(*) FROM asignatura").fetchone()[0]
        finally:
            conn.close()
        assert total_asignaturas == 34 + 20
