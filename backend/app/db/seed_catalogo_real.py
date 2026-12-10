"""Cargador del catalogo real UFV: grado y asignaturas 1o-3o (tarea 2.2).

Inserta en una conexion SQLite (con las migraciones 001-007 ya aplicadas)
los datos verificados del Anexo A de `design.md`
(`.kiro/specs/ufv-perfil-estudiante/design.md`, seccion "Anexo A:
inventario verificado del catalogo UFV"):

- `fuente_catalogo`: F1 (plan 2025-2026) y F2 (resultados de aprendizaje,
  marzo de 2023).
- `grado`: Grado en Ingenieria de Sistemas de Inteligencia Artificial.
- `asignatura`: las 34 asignaturas verificadas de 1o a 3o curso (Anexo
  A.1), 180 ECTS en total.
- `resultado_aprendizaje`: los 26 codigos de resultados globales (Anexo
  A.2); COMP1 queda `pendiente_de_verificar` con `texto NULL`, tal como
  exige el `CHECK` de la migracion 002 (no se localizo en F2).

La "fuente de verdad" versionable de las asignaturas y los resultados
globales vive en los CSV de `seeds/catalogo_real/` (`asignaturas.csv`,
`resultados_aprendizaje.csv`), en el mismo formato que reconstruye
`tools/verificar_catalogo.py` a partir de los PDF (p. ej. cuatrimestre
como "1º"/"2º"/"Anual", tipologia como "Formación Básica"/"Obligatoria",
idioma como "ES"/"EN"), para que la comparacion de la tarea 2.6 pueda
leerlos con `cargar_seed_csv`. Este modulo los traduce a las columnas y
convenciones (en minusculas, sin tildes en los enumerados) que exige el
esquema de la migracion 002 antes de insertarlos.

COMP1 se omite deliberadamente de `resultados_aprendizaje.csv`: el Anexo
A.2 documenta que no se localizo en F2, por lo que el verificador nunca
lo reconstruira desde la fuente; mantenerlo fuera del CSV evita una
discrepancia artificial en la tarea 2.6. Aun asi, el loader inserta su
fila en la base de datos (`pendiente_de_verificar`, `texto NULL`), que es
lo que exige el criterio de finalizacion de esta tarea.

Requisitos: REQ-29 (AC1-AC4, AC6-AC8), RN-22, RN-23.
"""

from __future__ import annotations

import csv
import sqlite3
from dataclasses import dataclass
from pathlib import Path

# backend/app/db/seed_catalogo_real.py -> backend -> repo root
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_SEEDS_DIR = REPO_ROOT / "seeds" / "catalogo_real"

URL_F1 = (
    "https://cdn-omnicanal-prod.ufv.es/"
    "PLANES_DE_ESTUDIOS_PARA_MATRICULA_CURSO_2526_48c720c79c.pdf"
)
URL_F2 = "https://notas.ufv.es/documentos/resultados_aprendizaje_inteligencia.pdf"

VERSION_ACADEMICA_F1 = "Plan de estudios 2025-2026"
FECHA_DOCUMENTO_F2 = "2023-03"

NOMBRE_GRADO = "Grado en Ingeniería de Sistemas de Inteligencia Artificial"

#: Traduccion de los valores literales del Anexo A.1 (y de lo que
#: reconstruye `tools/verificar_catalogo.py` desde F1) a los valores en
#: minusculas que exige el `CHECK` de `asignatura.cuatrimestre`.
_CUATRIMESTRE_CSV_A_DB = {"1º": "1", "2º": "2", "Anual": "anual"}

#: Traduccion de la tipologia del Anexo A.1 (FB/OB expandidas) a los
#: valores del `CHECK` de `asignatura.tipologia`.
_TIPOLOGIA_CSV_A_DB = {
    "Formación Básica": "formacion_basica",
    "Obligatoria": "obligatoria",
}

#: Traduccion del idioma del Anexo A.1 (ES/EN) a los valores del `CHECK`
#: de `asignatura.idioma`.
_IDIOMA_CSV_A_DB = {"ES": "es", "EN": "en"}

#: Codigos de resultados globales que el Anexo A.2 documenta como no
#: localizados en F2. Se insertan con `texto NULL` y
#: `estado='pendiente_de_verificar'`.
CODIGOS_PENDIENTES_DE_VERIFICAR = frozenset({"COMP1"})

#: Los 26 codigos de resultados globales esperados (Anexo A.2), usados
#: para completar los que faltan en el CSV (actualmente solo COMP1).
CODIGOS_RESULTADOS_GLOBALES = (
    tuple(f"CONT{n}" for n in range(1, 10))
    + tuple(f"HAB{n}" for n in range(1, 10))
    + tuple(f"COMP{n}" for n in range(1, 9))
)


class ErrorSeedCatalogoReal(ValueError):
    """Los CSV de `seeds/catalogo_real/` no tienen el formato esperado."""


@dataclass(frozen=True)
class ResumenSeedCatalogoReal:
    """Resumen de lo insertado por :func:`seed_catalogo_real`."""

    grado_id: int
    total_asignaturas: int
    total_resultados: int


def _tipo_resultado(codigo: str) -> str:
    if codigo.startswith("CONT"):
        return "CONT"
    if codigo.startswith("HAB"):
        return "HAB"
    if codigo.startswith("COMP"):
        return "COMP"
    raise ErrorSeedCatalogoReal(f"Codigo de resultado de aprendizaje no reconocido: {codigo!r}")


def _derivar_semestres(curso: int, cuatrimestre_db: str) -> tuple[int, int]:
    """Deriva `semestre_inicio`/`semestre_fin` (formula de la migracion 002)."""
    if cuatrimestre_db == "1":
        inicio = (curso - 1) * 2 + 1
        return inicio, inicio
    if cuatrimestre_db == "2":
        inicio = (curso - 1) * 2 + 2
        return inicio, inicio
    if cuatrimestre_db == "anual":
        inicio = (curso - 1) * 2 + 1
        return inicio, inicio + 1
    raise ErrorSeedCatalogoReal(f"Cuatrimestre no reconocido: {cuatrimestre_db!r}")


def _curso_atribucion(curso: int) -> str:
    """`guia_docente` para 1o/2o curso, `maquetacion_plan` para 3o (Anexo A)."""
    if curso in (1, 2):
        return "guia_docente"
    if curso == 3:
        return "maquetacion_plan"
    raise ErrorSeedCatalogoReal(
        f"Esta tarea (2.2) solo carga 1o a 3o curso; curso no soportado: {curso!r}"
    )


def cargar_asignaturas_csv(ruta: Path) -> list[dict]:
    """Lee `asignaturas.csv` (formato Anexo A.1 / verificador) y lo traduce.

    Devuelve una lista de diccionarios ya en las convenciones de la
    migracion 002, listos para insertar con :func:`_insertar_asignaturas`.
    """
    if not ruta.is_file():
        raise ErrorSeedCatalogoReal(f"No existe el CSV de asignaturas: {ruta}")

    asignaturas: list[dict] = []
    with ruta.open("r", newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            curso = int(fila["curso"])
            cuatrimestre_db = _CUATRIMESTRE_CSV_A_DB[fila["cuatrimestre"]]
            semestre_inicio, semestre_fin = _derivar_semestres(curso, cuatrimestre_db)
            asignaturas.append(
                {
                    "codigo": fila["codigo"],
                    "nombre": fila["nombre"],
                    "curso": curso,
                    "cuatrimestre": cuatrimestre_db,
                    "semestre_inicio": semestre_inicio,
                    "semestre_fin": semestre_fin,
                    "ects": int(fila["ects"]),
                    "tipologia": _TIPOLOGIA_CSV_A_DB[fila["tipologia"]],
                    "idioma": _IDIOMA_CSV_A_DB[fila["idioma"]],
                    "curso_atribucion": _curso_atribucion(curso),
                }
            )
    return asignaturas


def cargar_resultados_csv(ruta: Path) -> list[dict]:
    """Lee `resultados_aprendizaje.csv` y completa los codigos ausentes.

    El CSV solo contiene los codigos con texto localizado en F2 (todos
    salvo COMP1, ver :data:`CODIGOS_PENDIENTES_DE_VERIFICAR`). Los
    codigos esperados que no aparecen en el CSV se completan aqui con
    `texto=None` y se marcan como pendientes de verificar.
    """
    if not ruta.is_file():
        raise ErrorSeedCatalogoReal(f"No existe el CSV de resultados de aprendizaje: {ruta}")

    with ruta.open("r", newline="", encoding="utf-8") as f:
        presentes = {fila["codigo"]: fila["texto"] for fila in csv.DictReader(f)}

    resultados: list[dict] = []
    for codigo in CODIGOS_RESULTADOS_GLOBALES:
        texto = presentes.get(codigo)
        pendiente = codigo in CODIGOS_PENDIENTES_DE_VERIFICAR or texto is None
        resultados.append(
            {
                "codigo": codigo,
                "tipo": _tipo_resultado(codigo),
                "texto": None if pendiente else texto,
                "estado": "pendiente_de_verificar" if pendiente else "verificado",
            }
        )
    return resultados


def _insertar_fuentes(conn: sqlite3.Connection) -> tuple[int, int]:
    cursor_f1 = conn.execute(
        """
        INSERT INTO fuente_catalogo (codigo_fuente, tipo, url, version_academica)
        VALUES ('F1', 'plan', ?, ?)
        """,
        (URL_F1, VERSION_ACADEMICA_F1),
    )
    fuente_f1_id = cursor_f1.lastrowid

    cursor_f2 = conn.execute(
        """
        INSERT INTO fuente_catalogo (codigo_fuente, tipo, url, fecha_documento)
        VALUES ('F2', 'resultados_grado', ?, ?)
        """,
        (URL_F2, FECHA_DOCUMENTO_F2),
    )
    fuente_f2_id = cursor_f2.lastrowid

    return fuente_f1_id, fuente_f2_id


def _insertar_grado(conn: sqlite3.Connection, fuente_f1_id: int) -> int:
    cursor = conn.execute(
        """
        INSERT INTO grado (
            nombre, institucion, ects_totales, duracion_anios,
            modalidad, idioma, fuente_id
        ) VALUES (?, 'UFV', 240, 4, 'presencial', 'castellano', ?)
        """,
        (NOMBRE_GRADO, fuente_f1_id),
    )
    return cursor.lastrowid


def _insertar_asignaturas(
    conn: sqlite3.Connection, grado_id: int, fuente_f1_id: int, asignaturas: list[dict]
) -> int:
    for a in asignaturas:
        conn.execute(
            """
            INSERT INTO asignatura (
                grado_id, codigo, nombre, curso, cuatrimestre,
                semestre_inicio, semestre_fin, ects, tipologia, idioma,
                curso_atribucion,
                codigo_estado, curso_estado, cuatrimestre_estado,
                ects_estado, tipologia_estado, idioma_estado,
                fuente_id, version_academica
            ) VALUES (
                ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?,
                'verificado', 'verificado', 'verificado',
                'verificado', 'verificado', 'verificado',
                ?, ?
            )
            """,
            (
                grado_id,
                a["codigo"],
                a["nombre"],
                a["curso"],
                a["cuatrimestre"],
                a["semestre_inicio"],
                a["semestre_fin"],
                a["ects"],
                a["tipologia"],
                a["idioma"],
                a["curso_atribucion"],
                fuente_f1_id,
                VERSION_ACADEMICA_F1,
            ),
        )
    return len(asignaturas)


def _insertar_resultados(
    conn: sqlite3.Connection, fuente_f2_id: int, resultados: list[dict]
) -> int:
    for r in resultados:
        conn.execute(
            """
            INSERT INTO resultado_aprendizaje (
                codigo, tipo, texto, fuente_id, fecha_documento, estado
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (r["codigo"], r["tipo"], r["texto"], fuente_f2_id, FECHA_DOCUMENTO_F2, r["estado"]),
        )
    return len(resultados)


def seed_catalogo_real(
    conn: sqlite3.Connection, seeds_dir: Path | None = None
) -> ResumenSeedCatalogoReal:
    """Carga grado, asignaturas (1o-3o) y resultados globales en `conn`.

    Requiere que las migraciones 001-007 (al menos 001 y 002) ya se hayan
    aplicado sobre `conn`. No hace commit: lo decide el llamador, para que
    pueda formar parte de una transaccion mayor (p. ej. el comando unico
    de seed de la tarea 2.6).

    Args:
        conn: conexion SQLite abierta con las migraciones ya aplicadas.
        seeds_dir: directorio con `asignaturas.csv` y
            `resultados_aprendizaje.csv`. Por defecto,
            `seeds/catalogo_real/` en la raiz del repositorio.
    """
    directorio = seeds_dir if seeds_dir is not None else DEFAULT_SEEDS_DIR

    asignaturas = cargar_asignaturas_csv(directorio / "asignaturas.csv")
    resultados = cargar_resultados_csv(directorio / "resultados_aprendizaje.csv")

    fuente_f1_id, fuente_f2_id = _insertar_fuentes(conn)
    grado_id = _insertar_grado(conn, fuente_f1_id)
    total_asignaturas = _insertar_asignaturas(conn, grado_id, fuente_f1_id, asignaturas)
    total_resultados = _insertar_resultados(conn, fuente_f2_id, resultados)

    return ResumenSeedCatalogoReal(
        grado_id=grado_id,
        total_asignaturas=total_asignaturas,
        total_resultados=total_resultados,
    )


def main() -> None:
    """Punto de entrada manual: aplica migraciones y carga el catalogo real."""
    from app.db.connection import get_connection
    from app.db.migrate import run_migrations

    conn = get_connection()
    try:
        run_migrations(conn)
        resumen = seed_catalogo_real(conn)
        conn.commit()
    finally:
        conn.close()

    print(
        "Catalogo real cargado: grado_id="
        f"{resumen.grado_id}, asignaturas={resumen.total_asignaturas}, "
        f"resultados_aprendizaje={resumen.total_resultados}"
    )


if __name__ == "__main__":
    main()
