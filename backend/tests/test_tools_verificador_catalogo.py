"""Pruebas del verificador automatico del catalogo UFV (tarea 2.1).

Usa exclusivamente fixtures de texto sinteticas y pequenas, NO los PDF
reales de `docs/fuentes/` ni los seeds reales de las tareas 2.2-2.4,
para probar la logica de extraccion y comparacion de forma aislada y
rapida, tal como pide el criterio de finalizacion de la tarea 2.1.

Requisitos: REQ-29, RN-22.
"""

import csv
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.verificar_catalogo import (  # noqa: E402
    ErrorEstructuraF1,
    cargar_seed_csv,
    comparar_asignaturas,
    comparar_relaciones,
    comparar_resultados,
    decode_pdf_escapes,
    ejecutar_verificacion,
    extraer_asignaturas_f1,
    extraer_relaciones_f3,
    extraer_resultados_f2,
    formatear_informe,
    leer_guias_f3,
    leer_texto_fuente,
)


# ---------------------------------------------------------------------------
# decode_pdf_escapes
# ---------------------------------------------------------------------------

class TestDecodePdfEscapes:
    def test_decodifica_escape_octal_de_tres_cifras(self):
        # \363 = 0xF3 = 'ó' en latin-1; \341 = 0xE1 = 'á'.
        assert decode_pdf_escapes(r"Formaci\363n B\341sica") == "Formación Básica"

    def test_decodifica_parentesis_escapados(self):
        assert decode_pdf_escapes(r"Estad\355stica I \(1\)6") == "Estadística I (1)6"

    def test_es_idempotente_sobre_texto_ya_limpio(self):
        texto = "Aprendizaje Automático I"
        assert decode_pdf_escapes(texto) == texto

    def test_no_decodifica_octal_fuera_de_rango_latin1(self):
        # Un octal de 3 cifras > 377 (255 decimal) no mapea a latin-1; se deja igual.
        entrada = "x\\777y"
        assert decode_pdf_escapes(entrada) == entrada


# ---------------------------------------------------------------------------
# leer_texto_fuente / leer_guias_f3: fallo explicito si falta algo
# ---------------------------------------------------------------------------

class TestLecturaFuentes:
    def test_leer_texto_fuente_falla_explicitamente_si_falta(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            leer_texto_fuente(tmp_path / "no_existe.txt")

    def test_leer_texto_fuente_lee_contenido_existente(self, tmp_path):
        ruta = tmp_path / "f.txt"
        ruta.write_text("contenido de prueba", encoding="utf-8")
        assert leer_texto_fuente(ruta) == "contenido de prueba"

    def test_leer_guias_f3_falla_si_falta_alguna_guia(self, tmp_path):
        (tmp_path / "F3_gd_1001.txt").write_text("x", encoding="utf-8")
        with pytest.raises(FileNotFoundError):
            leer_guias_f3(tmp_path, codigos=("1001", "1002"))

    def test_leer_guias_f3_devuelve_todas_si_estan_completas(self, tmp_path):
        (tmp_path / "F3_gd_1001.txt").write_text("contenido 1", encoding="utf-8")
        (tmp_path / "F3_gd_1002.txt").write_text("contenido 2", encoding="utf-8")
        textos = leer_guias_f3(tmp_path, codigos=("1001", "1002"))
        assert textos == {"1001": "contenido 1", "1002": "contenido 2"}


# ---------------------------------------------------------------------------
# extraer_asignaturas_f1 (F1 sintetico, con marcador de titulacion propio)
# ---------------------------------------------------------------------------

FIXTURE_F1 = """ALGO DE RELLENO ANTES
GRADUADO ANTERIOR
(OTR1)
145
CÓDIGO
ASIGNATURA
ECTS
TIPOLOGÍA
CUATRIMESTRE1001
Álgebra de Prueba
6
Formación Básica
1º
1002
Asignatura Dos (1)3
Obligatoria
2º
CÓDIGO
ASIGNATURA
ECTS
TIPOLOGÍA
CUATRIMESTRE2001
Asignatura Tres
3,5
Obligatoria
1º
 GRADUADO DE PRUEBA
(TST9)
PRIMER CURSO (relleno)
SEGUNDO CURSO (relleno)
146
CÓDIGO
ASIGNATURA
ECTS
TIPOLOGÍA
CUATRIMESTRE3001
Asignatura Cuatro
6
Obligatoria
Anual
(1) Asignatura cursada en inglés.TERCER CURSO (relleno)
 GRADUADO DE PRUEBA
(TST9)
147
CÓDIGO
ASIGNATURA
ECTS
TIPOLOGÍA
CUATRIMESTRE9001
Asignatura De Otra Titulacion
6
Obligatoria
1º
(OTR2)
"""


class TestExtraerAsignaturasF1:
    def test_reconstruye_las_asignaturas_de_las_tres_tablas(self):
        asignaturas = extraer_asignaturas_f1(FIXTURE_F1, marcador_titulacion="TST9")
        codigos = {a["codigo"] for a in asignaturas}
        assert codigos == {"1001", "1002", "2001", "3001"}

    def test_asigna_el_curso_segun_la_tabla_de_origen(self):
        asignaturas = extraer_asignaturas_f1(FIXTURE_F1, marcador_titulacion="TST9")
        por_codigo = {a["codigo"]: a for a in asignaturas}
        assert por_codigo["1001"]["curso"] == 1
        assert por_codigo["2001"]["curso"] == 2
        assert por_codigo["3001"]["curso"] == 3

    def test_detecta_marcador_de_ingles_pegado_al_ects(self):
        asignaturas = extraer_asignaturas_f1(FIXTURE_F1, marcador_titulacion="TST9")
        por_codigo = {a["codigo"]: a for a in asignaturas}
        assert por_codigo["1002"]["idioma"] == "EN"
        assert por_codigo["1002"]["ects"] == "3"
        assert por_codigo["1002"]["nombre"] == "Asignatura Dos"
        assert por_codigo["1001"]["idioma"] == "ES"

    def test_soporta_ects_con_decimal(self):
        asignaturas = extraer_asignaturas_f1(FIXTURE_F1, marcador_titulacion="TST9")
        por_codigo = {a["codigo"]: a for a in asignaturas}
        assert por_codigo["2001"]["ects"] == "3,5"

    def test_no_incluye_asignaturas_de_otras_titulaciones(self):
        asignaturas = extraer_asignaturas_f1(FIXTURE_F1, marcador_titulacion="TST9")
        codigos = {a["codigo"] for a in asignaturas}
        assert "9001" not in codigos
        assert "OTR1" not in codigos

    def test_falla_explicitamente_si_no_encuentra_el_marcador(self):
        with pytest.raises(ErrorEstructuraF1):
            extraer_asignaturas_f1(FIXTURE_F1, marcador_titulacion="NOEXISTE")


# ---------------------------------------------------------------------------
# extraer_resultados_f2 (F2 sintetico)
# ---------------------------------------------------------------------------

FIXTURE_F2 = """CÓDIGO
DENOMINACIÓN
CONT
1
Texto de prueba contenido primero
CONT
2
Segundo resultado de contenido
HAB1
Habilidad uno de ejemplo
HAB2
Habilidad dos con guion par-
tido en dos lineas
COMP2
Competencia dos ejemplo
   ufv.es
"""


class TestExtraerResultadosF2:
    def test_reconstruye_los_codigos_presentes(self):
        resultados = extraer_resultados_f2(FIXTURE_F2)
        assert set(resultados.keys()) == {"CONT1", "CONT2", "HAB1", "HAB2", "COMP2"}

    def test_recompone_texto_partido_por_guion(self):
        resultados = extraer_resultados_f2(FIXTURE_F2)
        assert resultados["HAB2"] == "Habilidad dos con guion partido en dos lineas"

    def test_no_inventa_comp1_si_no_aparece(self):
        resultados = extraer_resultados_f2(FIXTURE_F2)
        assert "COMP1" not in resultados

    def test_texto_de_cont_con_codigo_en_linea_separada(self):
        resultados = extraer_resultados_f2(FIXTURE_F2)
        assert resultados["CONT1"] == "Texto de prueba contenido primero"


# ---------------------------------------------------------------------------
# extraer_relaciones_f3 (guias sinteticas)
# ---------------------------------------------------------------------------

class TestExtraerRelacionesF3:
    def _resultados_globales(self):
        return {
            "CONT1": "Texto de prueba contenido primero",
            "HAB1": "Habilidad uno de ejemplo",
        }

    def _guia(self, cuerpo_resultados: str) -> str:
        return (
            "DATOS DE IDENTIFICACIÓN\n...\n"
            "RESULTADOS DE APRENDIZAJE\n"
            "Página 1\n"
            f"{cuerpo_resultados}\n"
            "RESULTADOS DE APRENDIZAJE ESPECIFICOS\n"
            "Un resultado propio que no debe contarse como global.\n"
        )

    def test_encuentra_relacion_por_coincidencia_de_texto(self):
        textos_f3 = {"1001": self._guia("Texto de prueba contenido primero.")}
        relaciones = extraer_relaciones_f3(textos_f3, self._resultados_globales())
        assert relaciones == [
            {
                "asignatura": "1001",
                "resultado": "CONT1",
                "metodo_vinculo": "texto_identico",
                "revision_manual": 0,
            }
        ]

    def test_no_cuenta_resultados_especificos_de_la_asignatura(self):
        textos_f3 = {"1001": self._guia("Texto de prueba contenido primero.")}
        relaciones = extraer_relaciones_f3(textos_f3, self._resultados_globales())
        resultados_encontrados = {r["resultado"] for r in relaciones}
        assert "HAB1" not in resultados_encontrados

    def test_marca_revision_manual_para_8822_y_8825(self):
        textos_f3 = {
            "8822": self._guia("Texto de prueba contenido primero."),
            "8825": self._guia("Texto de prueba contenido primero."),
            "1001": self._guia("Texto de prueba contenido primero."),
        }
        relaciones = extraer_relaciones_f3(textos_f3, self._resultados_globales())
        por_asig = {r["asignatura"]: r["revision_manual"] for r in relaciones}
        assert por_asig["8822"] == 1
        assert por_asig["8825"] == 1
        assert por_asig["1001"] == 0

    def test_ignora_el_salto_de_pagina_intercalado(self):
        # Reproduce la salvedad documentada del Anexo A.3: una cabecera de
        # pagina ("Página N") se intercala dentro de la frase.
        textos_f3 = {
            "8822": self._guia("Texto de prueba\nPágina 2\ncontenido primero.")
        }
        relaciones = extraer_relaciones_f3(textos_f3, self._resultados_globales())
        assert any(r["resultado"] == "CONT1" for r in relaciones)

    def test_sin_coincidencia_no_genera_relacion(self):
        textos_f3 = {"1001": self._guia("Un texto que no coincide con nada conocido.")}
        relaciones = extraer_relaciones_f3(textos_f3, self._resultados_globales())
        assert relaciones == []


# ---------------------------------------------------------------------------
# cargar_seed_csv: distingue "no existe" de "existe vacio"
# ---------------------------------------------------------------------------

class TestCargarSeedCsv:
    def test_devuelve_none_si_no_existe_el_fichero(self, tmp_path):
        assert cargar_seed_csv(tmp_path / "no_existe.csv") is None

    def test_carga_filas_si_el_fichero_existe(self, tmp_path):
        ruta = tmp_path / "asignaturas.csv"
        with ruta.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["codigo", "nombre"])
            writer.writeheader()
            writer.writerow({"codigo": "1001", "nombre": "Álgebra de Prueba"})
        filas = cargar_seed_csv(ruta)
        assert filas == [{"codigo": "1001", "nombre": "Álgebra de Prueba"}]


# ---------------------------------------------------------------------------
# comparar_* : estructura del informe de discrepancias
# ---------------------------------------------------------------------------

class TestCompararAsignaturas:
    def test_sin_seed_no_es_comparable(self, tmp_path):
        reconstruidas = [{"codigo": "1001", "nombre": "X", "curso": 1, "cuatrimestre": "1º", "ects": "6", "tipologia": "Obligatoria", "idioma": "ES"}]
        resultado = comparar_asignaturas(reconstruidas, None, tmp_path / "asignaturas.csv")
        assert resultado.comparable is False
        assert resultado.discrepancias == []

    def test_detecta_discrepancia_de_campo(self, tmp_path):
        reconstruidas = [{"codigo": "1001", "nombre": "Álgebra", "curso": 1, "cuatrimestre": "1º", "ects": "6", "tipologia": "Obligatoria", "idioma": "ES"}]
        seed = [{"codigo": "1001", "nombre": "Álgebra", "curso": "1", "cuatrimestre": "1º", "ects": "5", "tipologia": "Obligatoria", "idioma": "ES"}]
        resultado = comparar_asignaturas(reconstruidas, seed, tmp_path / "asignaturas.csv")
        assert resultado.comparable is True
        assert resultado.discrepancias == [
            {"asignatura": "1001", "campo": "ects", "valor_esperado": "6", "valor_encontrado": "5"}
        ]

    def test_detecta_asignatura_ausente_en_seed(self, tmp_path):
        reconstruidas = [{"codigo": "1001", "nombre": "Álgebra", "curso": 1, "cuatrimestre": "1º", "ects": "6", "tipologia": "Obligatoria", "idioma": "ES"}]
        resultado = comparar_asignaturas(reconstruidas, [], tmp_path / "asignaturas.csv")
        assert resultado.comparable is True
        assert resultado.discrepancias == [
            {"asignatura": "1001", "campo": "(existencia)", "valor_esperado": "presente", "valor_encontrado": "ausente en seed"}
        ]

    def test_sin_discrepancias_cuando_coincide(self, tmp_path):
        fila = {"codigo": "1001", "nombre": "Álgebra", "curso": "1", "cuatrimestre": "1º", "ects": "6", "tipologia": "Obligatoria", "idioma": "ES"}
        reconstruidas = [{**fila, "curso": 1}]
        resultado = comparar_asignaturas(reconstruidas, [fila], tmp_path / "asignaturas.csv")
        assert resultado.discrepancias == []


class TestCompararResultados:
    def test_sin_seed_no_es_comparable(self, tmp_path):
        resultado = comparar_resultados({"CONT1": "texto"}, None, tmp_path / "resultados_aprendizaje.csv")
        assert resultado.comparable is False

    def test_detecta_texto_distinto(self, tmp_path):
        seed = [{"codigo": "CONT1", "texto": "otro texto"}]
        resultado = comparar_resultados({"CONT1": "texto esperado"}, seed, tmp_path / "x.csv")
        assert resultado.discrepancias == [
            {"asignatura": "CONT1", "campo": "texto", "valor_esperado": "texto esperado", "valor_encontrado": "otro texto"}
        ]


class TestCompararRelaciones:
    def test_sin_seed_no_es_comparable(self, tmp_path):
        resultado = comparar_relaciones([], None, tmp_path / "relaciones.csv")
        assert resultado.comparable is False

    def test_detecta_revision_manual_distinta(self, tmp_path):
        reconstruidas = [{"asignatura": "8822", "resultado": "CONT1", "metodo_vinculo": "texto_identico", "revision_manual": 1}]
        seed = [{"asignatura": "8822", "resultado": "CONT1", "metodo_vinculo": "texto_identico", "revision_manual": "0"}]
        resultado = comparar_relaciones(reconstruidas, seed, tmp_path / "relaciones.csv")
        assert len(resultado.discrepancias) == 1
        assert resultado.discrepancias[0]["campo"] == "revision_manual(CONT1)"


# ---------------------------------------------------------------------------
# Extremo a extremo con fixtures propias: sin seeds todavia
# ---------------------------------------------------------------------------

class TestEjecutarVerificacionExtremoAExtremo:
    @pytest.fixture()
    def docs_dir(self, tmp_path):
        d = tmp_path / "texto"
        d.mkdir()
        (d / "F1_plan_2025_2026.txt").write_text(FIXTURE_F1, encoding="utf-8")
        (d / "F2_resultados_aprendizaje.txt").write_text(FIXTURE_F2, encoding="utf-8")
        guia = (
            "DATOS DE IDENTIFICACIÓN\n...\n"
            "RESULTADOS DE APRENDIZAJE\n"
            "Página 1\n"
            "Texto de prueba contenido primero.\n"
            "RESULTADOS DE APRENDIZAJE ESPECIFICOS\n"
            "Propio.\n"
        )
        (d / "F3_gd_1001.txt").write_text(guia, encoding="utf-8")
        return d

    def test_sin_seeds_el_informe_lo_indica_explicitamente(self, docs_dir, tmp_path):
        seeds_dir = tmp_path / "seeds_inexistente"
        informe = ejecutar_verificacion(
            docs_dir, seeds_dir, marcador_titulacion="TST9", codigos_guias_f3=("1001",)
        )
        assert informe["asignaturas"]["comparacion"].comparable is False
        assert informe["resultados_globales"]["comparacion"].comparable is False
        assert informe["relaciones"]["comparacion"].comparable is False

        texto = formatear_informe(informe)
        assert texto.count("SIN SEEDS QUE COMPARAR") == 3
        assert "4" in texto  # 4 asignaturas reconstruidas (1001,1002,2001,2002)

    def test_detecta_comp1_pendiente_en_el_informe(self, docs_dir, tmp_path):
        informe = ejecutar_verificacion(
            docs_dir, tmp_path / "sin_seeds", marcador_titulacion="TST9", codigos_guias_f3=("1001",)
        )
        assert informe["resultados_globales"]["comp1_pendiente_de_verificar"] is True

    def test_con_seeds_reporta_discrepancias_con_el_formato_esperado(self, docs_dir, tmp_path):
        seeds_dir = tmp_path / "seeds"
        seeds_dir.mkdir()
        with (seeds_dir / "asignaturas.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["codigo", "nombre", "cuatrimestre", "ects", "tipologia", "idioma"])
            writer.writeheader()
            # ECTS deliberadamente distinto de la fuente (6) para forzar una discrepancia.
            writer.writerow({"codigo": "1001", "nombre": "Álgebra de Prueba", "cuatrimestre": "1º", "ects": "9", "tipologia": "Formación Básica", "idioma": "ES"})

        informe = ejecutar_verificacion(
            docs_dir, seeds_dir, marcador_titulacion="TST9", codigos_guias_f3=("1001",)
        )
        cmp_asig = informe["asignaturas"]["comparacion"]
        assert cmp_asig.comparable is True
        discrepancia_ects = [d for d in cmp_asig.discrepancias if d["asignatura"] == "1001" and d["campo"] == "ects"]
        assert discrepancia_ects == [
            {"asignatura": "1001", "campo": "ects", "valor_esperado": "6", "valor_encontrado": "9"}
        ]

    def test_falla_explicitamente_si_falta_un_fichero_fuente(self, tmp_path):
        docs_vacio = tmp_path / "texto_vacio"
        docs_vacio.mkdir()
        with pytest.raises(FileNotFoundError):
            ejecutar_verificacion(docs_vacio, tmp_path / "seeds", marcador_titulacion="TST9")
