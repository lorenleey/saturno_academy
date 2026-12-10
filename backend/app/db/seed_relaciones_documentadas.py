"""Cargador de relaciones documentadas y resultados propios (tarea 2.3).

Inserta en una conexion SQLite (con las migraciones 001-007 y el seed de
la tarea 2.2 ya aplicados) los datos verificados del Anexo A.3 de
`design.md` (`.kiro/specs/ufv-perfil-estudiante/design.md`, seccion
"A.3 Relaciones asignatura -> resultado global documentadas"):

- `fuente_catalogo`: una fila `tipo='guia_docente'` por cada una de las 23
  asignaturas de 1o y 2o curso, con `asignatura_id` apuntando a esa misma
  asignatura. Es la fuente que exige el trigger RN-25 de la migracion 002
  para que una relacion pueda ser `documentada`.
- `relacion_asignatura_resultado`: las 52 relaciones individuales
  documentadas (una fila por cada codigo de resultado global listado en
  el Anexo A.3 para cada asignatura), con `origen='documentada'`,
  `metodo_vinculo='texto_identico'` y `revision_manual=1` unicamente para
  8822 y 8825 (cabecera de pagina intercalada en la extraccion, salvedad
  documentada en el Anexo A.3).
- `resultado_asignatura`: los resultados propios de asignatura (no
  globales) de ejemplo. El Anexo A.3 solo da el ejemplo completo de los 5
  resultados propios de 8826, transcritos literalmente. Para 8805 y 8807
  (cuyas guias "incluyen ademas resultados propios de asignatura") se
  transcribe literalmente un resultado de su bloque "RESULTADOS DE
  APRENDIZAJE ESPECIFICOS" en `docs/fuentes/texto/F3_gd_8805.txt` y
  `F3_gd_8807.txt` (ver :data:`RESULTADOS_PROPIOS`); no se inventa ningun
  texto que no este respaldado por esas fuentes.

La "fuente de verdad" versionable de las 52 relaciones vive en
`seeds/catalogo_real/relaciones_asignatura_resultado.csv` (columnas
`asignatura,resultado,metodo_vinculo,revision_manual`), en el mismo
formato que `tools/verificar_catalogo.py` usa para comparar en la tarea
2.6.

Nota sobre el verificador automatico (tarea 2.1): `tools/verificar_catalogo.py`
reconstruye las relaciones desde las guias F3 con un extractor de texto
propio que ocasionalmente rompe una palabra entre dos lineas sin guion
visible (limitacion documentada en `tools/README.md`); por eso solo
reconstruye automaticamente una fraccion (~19) de las 52 relaciones
verificadas manualmente aqui. Esta discrepancia es un gap conocido del
extractor, no un error de este seed: ver
`seeds/catalogo_real/NOTAS_VERIFICACION.md`.

Requisitos: REQ-29 (AC9), REQ-30 (AC3), RN-25.
"""

from __future__ import annotations

import csv
import sqlite3
from dataclasses import dataclass
from pathlib import Path

# backend/app/db/seed_relaciones_documentadas.py -> backend -> repo root
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_SEEDS_DIR = REPO_ROOT / "seeds" / "catalogo_real"

#: Plantilla de la URL de la guia docente F3 de cada asignatura (Anexo A,
#: "Fuentes y metodo de verificacion").
URL_F3_TEMPLATE = "https://notas.ufv.es/documentos/gd/{codigo}_p.pdf"

#: Las 23 asignaturas de 1o y 2o curso con guia docente F3 y relaciones
#: documentadas en el Anexo A.3. Deben existir ya en `asignatura` (tarea
#: 2.2) antes de ejecutar este loader.
CODIGOS_ASIGNATURAS_CON_GUIA = (
    "8800", "8801", "8802", "8803", "8804", "8805", "8806", "8807", "8808",
    "8809", "8820", "8821", "8822", "8823", "8824", "8825", "8826", "8827",
    "8828", "8829", "8845", "8846", "8847",
)

#: Resultados propios de asignatura (`resultado_asignatura`), transcritos
#: literalmente. El Anexo A.3 da el ejemplo completo de 8826 (5
#: resultados). Para 8805 y 8807 se transcribe un resultado de su bloque
#: "RESULTADOS DE APRENDIZAJE ESPECIFICOS" (`docs/fuentes/texto/F3_gd_8805.txt`
#: linea "Ejercitar el debate constructivo..."; `F3_gd_8807.txt` linea
#: "Calcular el núcleo y la imagen de una aplicación lineal."), elegidos
#: por no requerir resolver un salto de linea sin guion visible.
RESULTADOS_PROPIOS: dict[str, tuple[str, ...]] = {
    "8826": (
        "Conoce los fundamentos del aprendizaje automático.",
        "Aprende a aplicar correctamente las técnicas de aprendizaje "
        "automático para obtener resultados fiables y significativos.",
        "Conoce las técnicas más representativas de aprendizaje no "
        "supervisado, y supervisado.",
        "Aplica la técnica de aprendizaje automático adecuada según sea "
        "un problema de clasificación o regresión.",
        "Implementa algoritmos básicos de aprendizaje automático con Python.",
    ),
    "8805": (
        "Ejercitar el debate constructivo, defendiendo las propias "
        "posiciones y respetando las ajenas.",
    ),
    "8807": (
        "Calcular el núcleo y la imagen de una aplicación lineal.",
    ),
}


class ErrorSeedRelacionesDocumentadas(ValueError):
    """Los datos de entrada no tienen el formato o la coherencia esperados."""


@dataclass(frozen=True)
class ResumenSeedRelacionesDocumentadas:
    """Resumen de lo insertado por :func:`seed_relaciones_documentadas`."""

    total_fuentes_guia_docente: int
    total_relaciones: int
    total_resultados_propios: int


def cargar_relaciones_csv(ruta: Path) -> list[dict]:
    """Lee `relaciones_asignatura_resultado.csv` (Anexo A.3 transcrito).

    Columnas esperadas: `asignatura`, `resultado`, `metodo_vinculo`,
    `revision_manual` (mismo formato que usa `tools/verificar_catalogo.py`
    para comparar en la tarea 2.6).
    """
    if not ruta.is_file():
        raise ErrorSeedRelacionesDocumentadas(
            f"No existe el CSV de relaciones documentadas: {ruta}"
        )

    relaciones: list[dict] = []
    with ruta.open("r", newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            relaciones.append(
                {
                    "asignatura": fila["asignatura"],
                    "resultado": fila["resultado"],
                    "metodo_vinculo": fila["metodo_vinculo"],
                    "revision_manual": int(fila["revision_manual"]),
                }
            )
    return relaciones


def _mapa_asignatura_id_por_codigo(conn: sqlite3.Connection, codigos: tuple[str, ...]) -> dict[str, int]:
    marcadores = ",".join("?" for _ in codigos)
    filas = conn.execute(
        f"SELECT id, codigo FROM asignatura WHERE codigo IN ({marcadores})",
        codigos,
    ).fetchall()
    mapa = {fila["codigo"]: fila["id"] for fila in filas}
    faltantes = set(codigos) - set(mapa)
    if faltantes:
        raise ErrorSeedRelacionesDocumentadas(
            "Faltan asignaturas en la tabla `asignatura` (¿se ejecuto antes el "
            f"seed de la tarea 2.2?): {sorted(faltantes)}"
        )
    return mapa


def _mapa_resultado_id_por_codigo(conn: sqlite3.Connection, codigos: set[str]) -> dict[str, int]:
    marcadores = ",".join("?" for _ in codigos)
    filas = conn.execute(
        f"SELECT id, codigo FROM resultado_aprendizaje WHERE codigo IN ({marcadores})",
        tuple(codigos),
    ).fetchall()
    mapa = {fila["codigo"]: fila["id"] for fila in filas}
    faltantes = codigos - set(mapa)
    if faltantes:
        raise ErrorSeedRelacionesDocumentadas(
            "Faltan resultados de aprendizaje globales en la tabla "
            f"`resultado_aprendizaje` (¿se ejecuto antes el seed de la tarea 2.2?): "
            f"{sorted(faltantes)}"
        )
    return mapa


def _insertar_fuentes_guia_docente(
    conn: sqlite3.Connection, asignatura_id_por_codigo: dict[str, int]
) -> dict[str, int]:
    """Inserta una `fuente_catalogo` `guia_docente` por asignatura (RN-25)."""
    fuente_id_por_codigo: dict[str, int] = {}
    for codigo in CODIGOS_ASIGNATURAS_CON_GUIA:
        asignatura_id = asignatura_id_por_codigo[codigo]
        cursor = conn.execute(
            """
            INSERT INTO fuente_catalogo (codigo_fuente, tipo, asignatura_id, url)
            VALUES ('F3', 'guia_docente', ?, ?)
            """,
            (asignatura_id, URL_F3_TEMPLATE.format(codigo=codigo)),
        )
        fuente_id_por_codigo[codigo] = cursor.lastrowid
    return fuente_id_por_codigo


def _insertar_relaciones(
    conn: sqlite3.Connection,
    relaciones: list[dict],
    asignatura_id_por_codigo: dict[str, int],
    resultado_id_por_codigo: dict[str, int],
    fuente_id_por_codigo: dict[str, int],
) -> int:
    for r in relaciones:
        conn.execute(
            """
            INSERT INTO relacion_asignatura_resultado (
                asignatura_id, resultado_id, origen, fuente_id,
                metodo_vinculo, revision_manual
            ) VALUES (?, ?, 'documentada', ?, ?, ?)
            """,
            (
                asignatura_id_por_codigo[r["asignatura"]],
                resultado_id_por_codigo[r["resultado"]],
                fuente_id_por_codigo[r["asignatura"]],
                r["metodo_vinculo"],
                r["revision_manual"],
            ),
        )
    return len(relaciones)


def _insertar_resultados_propios(
    conn: sqlite3.Connection,
    asignatura_id_por_codigo: dict[str, int],
    fuente_id_por_codigo: dict[str, int],
) -> int:
    total = 0
    for codigo, textos in RESULTADOS_PROPIOS.items():
        asignatura_id = asignatura_id_por_codigo[codigo]
        fuente_id = fuente_id_por_codigo[codigo]
        for orden, texto in enumerate(textos, start=1):
            conn.execute(
                """
                INSERT INTO resultado_asignatura (
                    asignatura_id, texto, orden, fuente_id
                ) VALUES (?, ?, ?, ?)
                """,
                (asignatura_id, texto, orden, fuente_id),
            )
            total += 1
    return total


def seed_relaciones_documentadas(
    conn: sqlite3.Connection, seeds_dir: Path | None = None
) -> ResumenSeedRelacionesDocumentadas:
    """Carga las relaciones documentadas y los resultados propios en `conn`.

    Requiere que las migraciones 001-007 y el seed de la tarea 2.2
    (`seed_catalogo_real`, al menos el grado y las asignaturas de 1o y 2o
    curso) ya se hayan aplicado sobre `conn`. No hace commit: lo decide el
    llamador (p. ej. el comando unico de seed de la tarea 2.6).

    Args:
        conn: conexion SQLite abierta con las migraciones y el seed 2.2
            ya aplicados.
        seeds_dir: directorio con `relaciones_asignatura_resultado.csv`.
            Por defecto, `seeds/catalogo_real/` en la raiz del repositorio.
    """
    directorio = seeds_dir if seeds_dir is not None else DEFAULT_SEEDS_DIR

    relaciones = cargar_relaciones_csv(directorio / "relaciones_asignatura_resultado.csv")

    asignatura_id_por_codigo = _mapa_asignatura_id_por_codigo(conn, CODIGOS_ASIGNATURAS_CON_GUIA)
    codigos_resultado = {r["resultado"] for r in relaciones}
    resultado_id_por_codigo = _mapa_resultado_id_por_codigo(conn, codigos_resultado)

    fuente_id_por_codigo = _insertar_fuentes_guia_docente(conn, asignatura_id_por_codigo)
    total_relaciones = _insertar_relaciones(
        conn, relaciones, asignatura_id_por_codigo, resultado_id_por_codigo, fuente_id_por_codigo
    )
    total_resultados_propios = _insertar_resultados_propios(
        conn, asignatura_id_por_codigo, fuente_id_por_codigo
    )

    return ResumenSeedRelacionesDocumentadas(
        total_fuentes_guia_docente=len(fuente_id_por_codigo),
        total_relaciones=total_relaciones,
        total_resultados_propios=total_resultados_propios,
    )


def main() -> None:
    """Punto de entrada manual: aplica migraciones, el seed 2.2 y este seed."""
    from app.db.connection import get_connection
    from app.db.migrate import run_migrations
    from app.db.seed_catalogo_real import seed_catalogo_real

    conn = get_connection()
    try:
        run_migrations(conn)
        seed_catalogo_real(conn)
        resumen = seed_relaciones_documentadas(conn)
        conn.commit()
    finally:
        conn.close()

    print(
        "Relaciones documentadas cargadas: "
        f"fuentes_guia_docente={resumen.total_fuentes_guia_docente}, "
        f"relaciones={resumen.total_relaciones}, "
        f"resultados_propios={resumen.total_resultados_propios}"
    )


if __name__ == "__main__":
    main()
