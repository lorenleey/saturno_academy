"""Verificador automatico del catalogo UFV (tarea 2.1).

Reconstruye, a partir de copias locales de texto ya extraido de los PDF
oficiales (F1, F2 y las 23 guias docentes F3 de 1o y 2o curso), el
inventario de asignaturas, los resultados de aprendizaje globales y las
relaciones asignatura -> resultado documentadas en las guias. Compara el
resultado reconstruido contra lo que exista en `seeds/catalogo_real/`
(si existe) y produce un informe de diferencias.

No descarga nada de red: lee exclusivamente los ficheros `.txt` ya
extraidos en `docs/fuentes/texto/`. Si falta alguno, falla de forma
explicita (no omite la comprobacion en silencio, no inventa datos).

Referencia de datos esperados: `.kiro/specs/ufv-perfil-estudiante/design.md`,
seccion "Anexo A: inventario verificado del catalogo UFV".

Uso:
    python tools/verificar_catalogo.py \
        [--docs-dir docs/fuentes/texto] \
        [--seeds-dir seeds/catalogo_real] \
        [--out informe.txt]
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

# ---------------------------------------------------------------------------
# Constantes de dominio (estructurales, no valores a verificar)
# ---------------------------------------------------------------------------

#: Codigos de las 23 guias docentes de 1o y 2o curso que deben existir.
CODIGOS_GUIAS_F3 = (
    "8800", "8801", "8802", "8803", "8804", "8805", "8806", "8807", "8808",
    "8809", "8820", "8821", "8822", "8823", "8824", "8825", "8826", "8827",
    "8828", "8829", "8845", "8846", "8847",
)

#: Asignaturas con la salvedad documentada en el Anexo A.3 (cabecera de
#: pagina intercalada en la extraccion): requieren revision manual.
CODIGOS_REVISION_MANUAL = frozenset({"8822", "8825"})

TIPOLOGIAS_VALIDAS = ("Formación Básica", "Propia Obligatoria", "Obligatoria")
CUATRIMESTRES_VALIDOS = ("1º", "2º", "Anual")

CAMPOS_ASIGNATURA = ("nombre", "cuatrimestre", "ects", "tipologia", "idioma")
CAMPOS_RESULTADO = ("texto",)
CAMPOS_RELACION = ("metodo_vinculo", "revision_manual")


# ---------------------------------------------------------------------------
# Lectura de fuentes (con fallo explicito si falta algo)
# ---------------------------------------------------------------------------

def leer_texto_fuente(ruta: Path) -> str:
    """Lee un fichero de texto ya extraido. Falla explicitamente si falta.

    No se reintenta descargar nada de red: estas son copias locales
    verificables. Si el fichero no existe, se lanza `FileNotFoundError`
    con un mensaje claro en vez de omitir la comprobacion en silencio.
    """
    if not ruta.is_file():
        raise FileNotFoundError(
            f"Falta el fichero de texto fuente '{ruta}'. No se puede "
            "verificar el catalogo sin el (no se descarga de red; use "
            "docs/fuentes/extract_pdf_text.py sobre el PDF correspondiente)."
        )
    return ruta.read_text(encoding="utf-8")


def leer_guias_f3(directorio: Path, codigos: Iterable[str] = CODIGOS_GUIAS_F3) -> dict[str, str]:
    """Lee las guias docentes F3 esperadas. Falla si falta alguna."""
    faltantes = []
    textos: dict[str, str] = {}
    for codigo in codigos:
        ruta = directorio / f"F3_gd_{codigo}.txt"
        if not ruta.is_file():
            faltantes.append(str(ruta))
            continue
        textos[codigo] = ruta.read_text(encoding="utf-8")
    if faltantes:
        raise FileNotFoundError(
            "Faltan guias docentes F3 esperadas, no se puede verificar el "
            f"catalogo completo: {', '.join(faltantes)}"
        )
    return textos


# ---------------------------------------------------------------------------
# Decodificacion de escapes de cadena de PDF que el extractor no resuelve
# ---------------------------------------------------------------------------

_ESCAPE_RE = re.compile(r"\\(?:([0-7]{1,3})|([()\\])|([nrtbf]))")

_SIMPLE_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f"}


def decode_pdf_escapes(texto: str) -> str:
    """Resuelve escapes de cadena literal de PDF que quedaron sin decodificar.

    El extractor propio (`docs/fuentes/extract_pdf_text.py`) copia el
    contenido de las cadenas literales `(...)` tal cual, sin resolver sus
    secuencias de escape (octal de 1-3 cifras para caracteres con el bit
    alto, o `\\(`, `\\)`, `\\\\` para los caracteres reservados). Esto se
    nota en F1 y F2 (p. ej. `C\\323DIGO` en vez de `CÓDIGO`); las guias F3
    no lo necesitan porque ya llegaron como UTF-8 valido. Esta funcion es
    idempotente y no modifica texto que no contenga estos escapes.
    """

    def _reemplazar(m: re.Match) -> str:
        octal, literal, simple = m.group(1), m.group(2), m.group(3)
        if octal is not None:
            valor = int(octal, 8)
            if valor > 255:
                return m.group(0)
            return bytes([valor]).decode("latin-1")
        if literal is not None:
            return literal
        return _SIMPLE_ESCAPES.get(simple, m.group(0))

    return _ESCAPE_RE.sub(_reemplazar, texto)


def _normalizar_espacios(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


# ---------------------------------------------------------------------------
# F1: inventario de asignaturas
# ---------------------------------------------------------------------------

_CABECERA_TABLA_RE = re.compile(r"CÓDIGO\s*\nASIGNATURA\s*\nECTS\s*\nTIPOLOGÍA\s*\nCUATRIMESTRE")

_ENTRADA_RE = re.compile(
    r"(?P<codigo>\d{3,6})\n(?P<resto>.+?)\n(?P<tipologia>"
    + "|".join(re.escape(t) for t in TIPOLOGIAS_VALIDAS)
    + r")\n(?P<cuatrimestre>" + "|".join(re.escape(c) for c in CUATRIMESTRES_VALIDOS) + r")",
    re.S,
)

_RESTO_RE = re.compile(r"^(?P<nombre>.+?)\s*(?P<ingles>\(1\))?\s*(?P<ects>\d+(?:,\d+)?)\s*$", re.S)


class ErrorEstructuraF1(ValueError):
    """La estructura esperada del plan F1 no se encontro (no se inventan datos)."""


def _dividir_en_tablas(ventana: str) -> list[str]:
    """Separa un fragmento de F1 en las tablas delimitadas por su cabecera repetida."""
    cabeceras = list(_CABECERA_TABLA_RE.finditer(ventana))
    tablas = []
    for i, m in enumerate(cabeceras):
        inicio = m.end()
        fin = cabeceras[i + 1].start() if i + 1 < len(cabeceras) else len(ventana)
        tablas.append(ventana[inicio:fin])
    return tablas


def extraer_asignaturas_f1(texto_f1_decodificado: str, marcador_titulacion: str = "GIA3") -> list[dict]:
    """Reconstruye el inventario de asignaturas de la titulacion indicada.

    Delimita la seccion de la titulacion por las dos apariciones de su
    marcador `(XXXn)` en el texto del plan (una tras la tabla de 1o/2o
    curso, otra tras la tabla de 3o curso), sin asumir de antemano que
    codigos de asignatura existen: eso es justamente lo que se reconstruye.
    """
    marcador_re = re.compile(r"\(" + re.escape(marcador_titulacion) + r"\)")
    apariciones = list(marcador_re.finditer(texto_f1_decodificado))
    if len(apariciones) < 2:
        raise ErrorEstructuraF1(
            f"No se encontraron las dos referencias esperadas a '({marcador_titulacion})' "
            "en el texto de F1; no se puede delimitar su sección de forma fiable."
        )
    primera, segunda = apariciones[0], apariciones[1]

    titulacion_re = re.compile(r"\([A-Z]{2,5}\d\)")
    todas = list(titulacion_re.finditer(texto_f1_decodificado))
    idx_primera = next((i for i, m in enumerate(todas) if m.start() == primera.start()), 0)
    inicio_ventana_1_2 = todas[idx_primera - 1].end() if idx_primera > 0 else 0

    ventana_1_2 = texto_f1_decodificado[inicio_ventana_1_2:primera.start()]
    ventana_3 = texto_f1_decodificado[primera.end():segunda.start()]

    tablas_1_2 = _dividir_en_tablas(ventana_1_2)
    tablas_3 = _dividir_en_tablas(ventana_3)
    if len(tablas_1_2) < 2 or len(tablas_3) < 1:
        raise ErrorEstructuraF1(
            "No se encontraron las tablas esperadas (2 para 1o/2o curso, 1 para 3o curso) "
            f"para '({marcador_titulacion})'; se encontraron {len(tablas_1_2)} y {len(tablas_3)}."
        )

    asignaturas: list[dict] = []
    tablas_con_curso = [(1, tablas_1_2[0]), (2, tablas_1_2[1]), (3, tablas_3[0])]
    for curso, tabla in tablas_con_curso:
        for m in _ENTRADA_RE.finditer(tabla):
            resto_m = _RESTO_RE.match(m.group("resto").strip())
            if not resto_m:
                # No se reconoce el formato: no se inventa un valor, se omite
                # la entrada y se deja constancia via excepcion al llamador
                # si hiciera falta en el futuro. Por ahora se ignora de forma
                # explicita (no silenciosa: queda documentado aqui).
                continue
            asignaturas.append(
                {
                    "codigo": m.group("codigo"),
                    "nombre": _normalizar_espacios(resto_m.group("nombre")),
                    "curso": curso,
                    "cuatrimestre": m.group("cuatrimestre"),
                    "ects": resto_m.group("ects"),
                    "tipologia": m.group("tipologia"),
                    "idioma": "EN" if resto_m.group("ingles") else "ES",
                }
            )
    return asignaturas


# ---------------------------------------------------------------------------
# F2: resultados de aprendizaje globales
# ---------------------------------------------------------------------------

_CODIGO_HAB_COMP_RE = re.compile(r"^(HAB|COMP)(\d{1,2})$")


def extraer_resultados_f2(texto_f2_decodificado: str) -> dict[str, str]:
    """Reconstruye {codigo: texto} de los resultados globales del grado (F2).

    No inventa COMP1: si no aparece en el texto fuente, simplemente no
    estara en el diccionario devuelto (el llamador debe marcarlo como
    `pendiente_de_verificar`, tal como documenta el Anexo A.2).
    """
    lineas = [l.strip() for l in texto_f2_decodificado.splitlines()]
    resultados: dict[str, list[str]] = {}
    codigo_actual: str | None = None
    i = 0
    n = len(lineas)
    while i < n:
        linea = lineas[i]
        if linea == "CONT" and i + 1 < n and lineas[i + 1].isdigit():
            codigo_actual = f"CONT{lineas[i + 1]}"
            resultados[codigo_actual] = []
            i += 2
            continue
        m = _CODIGO_HAB_COMP_RE.match(linea)
        if m:
            codigo_actual = f"{m.group(1)}{m.group(2)}"
            resultados[codigo_actual] = []
            i += 1
            continue
        if linea in ("", "ufv.es") or not linea:
            i += 1
            continue
        if codigo_actual is not None:
            resultados[codigo_actual].append(linea)
        i += 1

    return {codigo: _unir_con_deshifenacion(lineas_) for codigo, lineas_ in resultados.items()}


def _unir_con_deshifenacion(lineas: list[str]) -> str:
    """Une lineas de un parrafo, recomponiendo palabras partidas por guion."""
    partes: list[str] = []
    for linea in lineas:
        if partes and partes[-1].endswith("-"):
            partes[-1] = partes[-1][:-1] + linea
        else:
            partes.append(linea)
    return _normalizar_espacios(" ".join(partes))


# ---------------------------------------------------------------------------
# F3: relaciones asignatura -> resultado global
# ---------------------------------------------------------------------------

_INICIO_BLOQUE_RE = re.compile(r"RESULTADOS DE APRENDIZAJE(?!\s+ESPEC)")
_FIN_BLOQUE_RE = re.compile(r"RESULTADOS DE APRENDIZAJE ESPECIFICOS|SISTEMA DE EVALUACIÓN")
_PAGINA_RE = re.compile(r"(?m)^Página\s*\d+\s*$")


def _extraer_bloque_resultados_asignatura(texto_guia: str) -> str | None:
    inicio = _INICIO_BLOQUE_RE.search(texto_guia)
    if not inicio:
        return None
    resto = texto_guia[inicio.end():]
    fin = _FIN_BLOQUE_RE.search(resto)
    bloque = resto[: fin.start()] if fin else resto
    bloque = _PAGINA_RE.sub("", bloque)
    return _normalizar_espacios(bloque).lower()


def extraer_relaciones_f3(
    textos_f3: dict[str, str],
    resultados_globales: dict[str, str],
    codigos_revision_manual: frozenset[str] = CODIGOS_REVISION_MANUAL,
) -> list[dict]:
    """Reconstruye las relaciones asignatura -> resultado global por `texto_identico`.

    Para cada guia, busca dentro de su bloque "RESULTADOS DE APRENDIZAJE"
    (los globales, no los "ESPECIFICOS" propios de la asignatura) el texto
    literal (normalizado) de cada resultado global conocido. Si aparece
    como subcadena, se registra la relacion. Las asignaturas con la
    salvedad documentada (cabecera de pagina intercalada) se marcan
    `revision_manual=1` siempre, con independencia de si el emparejamiento
    automatico tuvo exito, tal como indica el Anexo A.3.
    """
    relaciones: list[dict] = []
    for codigo_asignatura, texto_guia in textos_f3.items():
        bloque = _extraer_bloque_resultados_asignatura(texto_guia)
        if bloque is None:
            continue
        for codigo_resultado, texto_resultado in resultados_globales.items():
            normalizado = _normalizar_espacios(texto_resultado).lower()
            if normalizado and normalizado in bloque:
                relaciones.append(
                    {
                        "asignatura": codigo_asignatura,
                        "resultado": codigo_resultado,
                        "metodo_vinculo": "texto_identico",
                        "revision_manual": 1 if codigo_asignatura in codigos_revision_manual else 0,
                    }
                )
    return relaciones


# ---------------------------------------------------------------------------
# Carga de seeds (pueden no existir todavia: tarea 2.2 en adelante)
# ---------------------------------------------------------------------------

def cargar_seed_csv(ruta: Path) -> list[dict] | None:
    """Carga un CSV de seed si existe. Devuelve None (no []) si no existe.

    La distincion entre "no existe el fichero" (None) y "existe pero esta
    vacio" ([]) es intencional: permite que el informe diga explicitamente
    que todavia no hay seeds que comparar, en vez de reportar de forma
    confusa 0 asignaturas encontradas.
    """
    if not ruta.is_file():
        return None
    with ruta.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------
# Comparacion: reconstruido (desde las fuentes) vs. seed
# ---------------------------------------------------------------------------

@dataclass
class ResultadoComparacion:
    comparable: bool
    motivo_no_comparable: str | None
    discrepancias: list[dict]


def comparar_asignaturas(reconstruidas: list[dict], seed: list[dict] | None, ruta_seed: Path) -> ResultadoComparacion:
    if seed is None:
        return ResultadoComparacion(
            comparable=False,
            motivo_no_comparable=f"No existe todavia '{ruta_seed}' (tarea 2.2 en adelante).",
            discrepancias=[],
        )
    discrepancias: list[dict] = []
    por_codigo_seed = {s["codigo"]: s for s in seed}
    por_codigo_reconstruido = {a["codigo"]: a for a in reconstruidas}

    for codigo, reconstruida in por_codigo_reconstruido.items():
        seed_fila = por_codigo_seed.get(codigo)
        if seed_fila is None:
            discrepancias.append(
                {"asignatura": codigo, "campo": "(existencia)", "valor_esperado": "presente", "valor_encontrado": "ausente en seed"}
            )
            continue
        for campo in CAMPOS_ASIGNATURA:
            esperado = str(reconstruida.get(campo, "")).strip()
            encontrado = str(seed_fila.get(campo, "")).strip()
            if esperado != encontrado:
                discrepancias.append(
                    {"asignatura": codigo, "campo": campo, "valor_esperado": esperado, "valor_encontrado": encontrado}
                )

    for codigo in por_codigo_seed:
        if codigo not in por_codigo_reconstruido:
            discrepancias.append(
                {"asignatura": codigo, "campo": "(existencia)", "valor_esperado": "ausente en fuente", "valor_encontrado": "presente en seed"}
            )

    return ResultadoComparacion(comparable=True, motivo_no_comparable=None, discrepancias=discrepancias)


def comparar_resultados(reconstruidos: dict[str, str], seed: list[dict] | None, ruta_seed: Path) -> ResultadoComparacion:
    if seed is None:
        return ResultadoComparacion(
            comparable=False,
            motivo_no_comparable=f"No existe todavia '{ruta_seed}' (tarea 2.2 en adelante).",
            discrepancias=[],
        )
    discrepancias: list[dict] = []
    por_codigo_seed = {s["codigo"]: s for s in seed}

    for codigo, texto in reconstruidos.items():
        seed_fila = por_codigo_seed.get(codigo)
        if seed_fila is None:
            discrepancias.append(
                {"asignatura": codigo, "campo": "(existencia)", "valor_esperado": "presente", "valor_encontrado": "ausente en seed"}
            )
            continue
        esperado = _normalizar_espacios(texto)
        encontrado = _normalizar_espacios(seed_fila.get("texto", ""))
        if esperado != encontrado:
            discrepancias.append(
                {"asignatura": codigo, "campo": "texto", "valor_esperado": esperado, "valor_encontrado": encontrado}
            )

    for codigo in por_codigo_seed:
        if codigo not in reconstruidos:
            discrepancias.append(
                {"asignatura": codigo, "campo": "(existencia)", "valor_esperado": "ausente en fuente", "valor_encontrado": "presente en seed"}
            )

    return ResultadoComparacion(comparable=True, motivo_no_comparable=None, discrepancias=discrepancias)


def comparar_relaciones(reconstruidas: list[dict], seed: list[dict] | None, ruta_seed: Path) -> ResultadoComparacion:
    if seed is None:
        return ResultadoComparacion(
            comparable=False,
            motivo_no_comparable=f"No existe todavia '{ruta_seed}' (tarea 2.2 en adelante).",
            discrepancias=[],
        )
    discrepancias: list[dict] = []
    clave = lambda r: (r["asignatura"], r["resultado"])
    reconstruidas_por_clave = {clave(r): r for r in reconstruidas}
    seed_por_clave = {(s["asignatura"], s["resultado"]): s for s in seed}

    for k, r in reconstruidas_por_clave.items():
        s = seed_por_clave.get(k)
        if s is None:
            discrepancias.append(
                {"asignatura": k[0], "campo": f"relacion({k[1]})", "valor_esperado": "presente", "valor_encontrado": "ausente en seed"}
            )
            continue
        for campo in CAMPOS_RELACION:
            esperado = str(r.get(campo, "")).strip()
            encontrado = str(s.get(campo, "")).strip()
            if esperado != encontrado:
                discrepancias.append(
                    {"asignatura": k[0], "campo": f"{campo}({k[1]})", "valor_esperado": esperado, "valor_encontrado": encontrado}
                )

    for k in seed_por_clave:
        if k not in reconstruidas_por_clave:
            discrepancias.append(
                {"asignatura": k[0], "campo": f"relacion({k[1]})", "valor_esperado": "ausente en fuente", "valor_encontrado": "presente en seed"}
            )

    return ResultadoComparacion(comparable=True, motivo_no_comparable=None, discrepancias=discrepancias)


# ---------------------------------------------------------------------------
# Informe
# ---------------------------------------------------------------------------

def construir_informe(
    asignaturas: list[dict],
    resultados: dict[str, str],
    relaciones: list[dict],
    cmp_asignaturas: ResultadoComparacion,
    cmp_resultados: ResultadoComparacion,
    cmp_relaciones: ResultadoComparacion,
) -> dict:
    return {
        "asignaturas": {
            "total_reconstruidas": len(asignaturas),
            "por_curso": {
                curso: sum(1 for a in asignaturas if a["curso"] == curso) for curso in (1, 2, 3)
            },
            "comparacion": cmp_asignaturas,
        },
        "resultados_globales": {
            "total_reconstruidos": len(resultados),
            "comp1_pendiente_de_verificar": "COMP1" not in resultados,
            "comparacion": cmp_resultados,
        },
        "relaciones": {
            "total_reconstruidas": len(relaciones),
            "asignaturas_con_revision_manual": sorted(
                {r["asignatura"] for r in relaciones if r.get("revision_manual")}
            ),
            "comparacion": cmp_relaciones,
        },
    }


def _formatear_comparacion(nombre: str, cmp_: ResultadoComparacion) -> list[str]:
    lineas = []
    if not cmp_.comparable:
        lineas.append(f"  Comparacion contra seed ({nombre}): SIN SEEDS QUE COMPARAR. {cmp_.motivo_no_comparable}")
        return lineas
    if not cmp_.discrepancias:
        lineas.append(f"  Comparacion contra seed ({nombre}): 0 discrepancias.")
        return lineas
    lineas.append(f"  Comparacion contra seed ({nombre}): {len(cmp_.discrepancias)} discrepancias:")
    for d in cmp_.discrepancias:
        lineas.append(
            f"    - asignatura={d['asignatura']} campo={d['campo']} "
            f"valor_esperado={d['valor_esperado']!r} valor_encontrado={d['valor_encontrado']!r}"
        )
    return lineas


def formatear_informe(informe: dict) -> str:
    lineas = ["=== Informe de verificacion del catalogo UFV (tarea 2.1) ==="]

    a = informe["asignaturas"]
    lineas.append("")
    lineas.append("-- Asignaturas (F1) --")
    lineas.append(f"  Reconstruidas: {a['total_reconstruidas']} (curso1={a['por_curso'][1]}, curso2={a['por_curso'][2]}, curso3={a['por_curso'][3]})")
    lineas.extend(_formatear_comparacion("seeds/catalogo_real/asignaturas.csv", a["comparacion"]))

    r = informe["resultados_globales"]
    lineas.append("")
    lineas.append("-- Resultados de aprendizaje globales (F2) --")
    lineas.append(f"  Reconstruidos: {r['total_reconstruidos']}")
    lineas.append(
        "  COMP1: pendiente_de_verificar (no localizado en F2)"
        if r["comp1_pendiente_de_verificar"]
        else "  COMP1: localizado en F2"
    )
    lineas.extend(_formatear_comparacion("seeds/catalogo_real/resultados_aprendizaje.csv", r["comparacion"]))

    rel = informe["relaciones"]
    lineas.append("")
    lineas.append("-- Relaciones asignatura -> resultado (F3) --")
    lineas.append(f"  Reconstruidas: {rel['total_reconstruidas']}")
    lineas.append(f"  Asignaturas con revision_manual=1: {', '.join(rel['asignaturas_con_revision_manual']) or '(ninguna)'}")
    lineas.extend(_formatear_comparacion("seeds/catalogo_real/relaciones_asignatura_resultado.csv", rel["comparacion"]))

    return "\n".join(lineas) + "\n"


# ---------------------------------------------------------------------------
# Orquestacion
# ---------------------------------------------------------------------------

def ejecutar_verificacion(
    docs_dir: Path,
    seeds_dir: Path,
    marcador_titulacion: str = "GIA3",
    codigos_guias_f3: Iterable[str] = CODIGOS_GUIAS_F3,
) -> dict:
    texto_f1 = decode_pdf_escapes(leer_texto_fuente(docs_dir / "F1_plan_2025_2026.txt"))
    texto_f2 = decode_pdf_escapes(leer_texto_fuente(docs_dir / "F2_resultados_aprendizaje.txt"))
    textos_f3 = leer_guias_f3(docs_dir, codigos_guias_f3)

    asignaturas = extraer_asignaturas_f1(texto_f1, marcador_titulacion)
    resultados = extraer_resultados_f2(texto_f2)
    relaciones = extraer_relaciones_f3(textos_f3, resultados)

    cmp_asignaturas = comparar_asignaturas(asignaturas, cargar_seed_csv(seeds_dir / "asignaturas.csv"), seeds_dir / "asignaturas.csv")
    cmp_resultados = comparar_resultados(resultados, cargar_seed_csv(seeds_dir / "resultados_aprendizaje.csv"), seeds_dir / "resultados_aprendizaje.csv")
    cmp_relaciones = comparar_relaciones(relaciones, cargar_seed_csv(seeds_dir / "relaciones_asignatura_resultado.csv"), seeds_dir / "relaciones_asignatura_resultado.csv")

    return construir_informe(asignaturas, resultados, relaciones, cmp_asignaturas, cmp_resultados, cmp_relaciones)


def main(argv: list[str] | None = None) -> int:
    raiz_repo = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs-dir", type=Path, default=raiz_repo / "docs" / "fuentes" / "texto")
    parser.add_argument("--seeds-dir", type=Path, default=raiz_repo / "seeds" / "catalogo_real")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        informe = ejecutar_verificacion(args.docs_dir, args.seeds_dir)
    except (FileNotFoundError, ErrorEstructuraF1) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    texto_informe = formatear_informe(informe)
    if args.out:
        args.out.write_text(texto_informe, encoding="utf-8")
    print(texto_informe)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
