"""Pruebas del comando unico de seed (tarea 2.6).

Cubre:
1. La clasificacion de discrepancias (bloqueantes vs. advertencias
   esperadas) sobre informes sinteticos construidos con
   `ResultadoComparacion`, segun las reglas EXACTAS documentadas en
   `app.db.seed`.
2. El camino de exito del comando: migraciones + los 4 seeds (2.2-2.5)
   con los datos reales de `seeds/catalogo_real/` y `seeds/prototipo/`,
   simulando (monkeypatch) que la verificacion final no encuentra
   discrepancias, para probar de forma aislada el mecanismo de
   carga + commit + resumen, y que ejecutar el comando dos veces
   consecutivas sobre una BD nueva termina en exito ambas veces.
3. El camino de aborto: una discrepancia bloqueante REAL (no sintetica)
   que aparece hoy al ejecutar la verificacion final contra los datos
   reales del repositorio (ver nota en
   `TestComandoUnicoAbortaSinDatosParciales`), comprobando que el
   comando revierte la transaccion y no deja ningun dato de seed.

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
    ErrorVerificacionBloqueante,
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

    def test_cualquier_discrepancia_de_resultados_globales_bloquea(self):
        informe = _informe(
            disc_resultados=[
                {"asignatura": "HAB1", "campo": "texto", "valor_esperado": "a", "valor_encontrado": "b"}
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
        assert resumen.advertencias_esperadas == ()

        conn = get_connection(db_path)
        try:
            total_asignaturas = conn.execute("SELECT COUNT(*) FROM asignatura").fetchone()[0]
            total_competencias = conn.execute("SELECT COUNT(*) FROM competencia").fetchone()[0]
        finally:
            conn.close()

        assert total_asignaturas == 34 + 20  # 1o-3o curso + solo-F4
        assert total_competencias == resumen.taxonomia_prototipo.total_competencias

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
# 3. Camino de aborto frente a una discrepancia bloqueante REAL
# ---------------------------------------------------------------------------

class TestComandoUnicoAbortaSinDatosParciales:
    def test_discrepancia_bloqueante_real_en_resultados_globales_aborta_sin_dejar_datos(
        self, tmp_path
    ):
        """Hallazgo real (no sintetico, reportado al usuario junto con esta
        tarea): al ejecutar `ejecutar_seed` con los directorios reales por
        defecto (sin monkeypatch), la verificacion final
        (`tools.verificar_catalogo.ejecutar_verificacion`) reconstruye con
        errores de deshifenacion 3 resultados de aprendizaje globales
        (HAB1, COMP2, COMP4: p. ej. "tecnicas" queda "tec nicas", y
        "end-to-end"/"on-site" pierden su guion), lo que produce
        discrepancias reales en la seccion "resultados_globales". Segun la
        regla EXACTA de clasificacion (cualquier discrepancia ahi bloquea
        siempre, sin excepciones), el comando debe abortar sin dejar
        ningun dato de seed.

        Esta prueba no modifica ningun dato del seed ni del extractor
        para pasar: solo comprueba que, frente a esa discrepancia real ya
        presente en el repositorio, el comando revierte correctamente.

        Nota para el futuro: si se corrige el defecto de deshifenacion del
        extractor para F2, esta prueba empezara a fallar (ya no se lanzara
        `ErrorVerificacionBloqueante`); esa es la senal correcta de que hay
        que actualizarla, no un error de la prueba.
        """
        db_path = tmp_path / "saturno.db"

        with pytest.raises(ErrorVerificacionBloqueante) as exc_info:
            ejecutar_seed(db_path)

        mensaje = str(exc_info.value)
        assert any(codigo in mensaje for codigo in ("HAB1", "COMP2", "COMP4"))

        conn = get_connection(db_path)
        try:
            total_asignaturas = conn.execute("SELECT COUNT(*) FROM asignatura").fetchone()[0]
            total_resultados = conn.execute(
                "SELECT COUNT(*) FROM resultado_aprendizaje"
            ).fetchone()[0]
            total_competencias = conn.execute("SELECT COUNT(*) FROM competencia").fetchone()[0]
        finally:
            conn.close()

        assert total_asignaturas == 0
        assert total_resultados == 0
        assert total_competencias == 0
