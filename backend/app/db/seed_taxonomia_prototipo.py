"""Cargador de la taxonomía del prototipo y sus reglas de inferencia (tarea 2.5).

Inserta en una conexión SQLite (con al menos la migración 003 ya
aplicada) las competencias de la "Taxonomía del prototipo" descrita en
`design.md` (`.kiro/specs/ufv-perfil-estudiante/design.md`, sección
"Motor de inferencia determinista y explicable") y las reglas
declarativas y versionadas que usa el motor de inferencia.

IMPORTANTE (REQ-30, RN-25): las competencias cargadas aquí (tabla
`competencia`, `ambito='prototipo'`) **no son** resultados de aprendizaje
oficiales de la UFV. Son una taxonomía propia del prototipo, con fines
demostrativos. Este módulo no inserta ninguna fila en
`asignatura_competencia` (esa tabla exige `origen='inferida'` por
`CHECK`, RN-25, pero esta tarea es intencionadamente independiente del
catálogo real: no depende de que las asignaturas ya estén cargadas).

La "fuente de verdad" versionable vive en
`seeds/prototipo/taxonomia.yaml`. El esquema de `regla_inferencia`
(migración 003) no tiene columna `codigo`; la etiqueta legible de cada
regla (p. ej. `R-WEB-01`) se incluye dentro de `criterio_json` bajo la
clave `regla_codigo`, junto con el resto del criterio declarativo
(p. ej. `tema`), para poder localizarla en consultas y pruebas sin
alterar la migración.

Requisitos: REQ-30 (AC5), RN-05, RN-25.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import yaml

# backend/app/db/seed_taxonomia_prototipo.py -> backend -> repo root
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_SEEDS_DIR = REPO_ROOT / "seeds" / "prototipo"
DEFAULT_YAML_NAME = "taxonomia.yaml"

#: Valores permitidos por el `CHECK` de `regla_inferencia.fuente_tipo`
#: (migración 003).
FUENTES_TIPO_VALIDAS = frozenset({"asignatura", "experiencia", "evidencia_experiencia"})

#: Valores permitidos por el `CHECK` de `competencia_relacion.tipo`
#: (migración 003).
TIPOS_RELACION_VALIDOS = frozenset({"prerrequisito", "relacionada"})


class ErrorSeedTaxonomiaPrototipo(ValueError):
    """El YAML de `seeds/prototipo/` no tiene el formato esperado."""


@dataclass(frozen=True)
class ResumenSeedTaxonomiaPrototipo:
    """Resumen de lo insertado por :func:`seed_taxonomia_prototipo`."""

    total_competencias: int
    total_competencia_relaciones: int
    total_reglas_inferencia: int


def cargar_taxonomia_yaml(ruta: Path) -> dict:
    """Lee y valida mínimamente `taxonomia.yaml`.

    Devuelve el documento YAML ya parseado (`dict` con las claves
    `competencias`, `competencia_relaciones` y `reglas_inferencia`).
    """
    if not ruta.is_file():
        raise ErrorSeedTaxonomiaPrototipo(f"No existe el YAML de taxonomía: {ruta}")

    with ruta.open("r", encoding="utf-8") as f:
        documento = yaml.safe_load(f)

    if not isinstance(documento, dict):
        raise ErrorSeedTaxonomiaPrototipo(f"El YAML de taxonomía no es un mapeo: {ruta}")

    competencias = documento.get("competencias") or []
    reglas = documento.get("reglas_inferencia") or []
    relaciones = documento.get("competencia_relaciones") or []

    if not isinstance(competencias, list) or not competencias:
        raise ErrorSeedTaxonomiaPrototipo("El YAML de taxonomía no define ninguna competencia")
    if not isinstance(reglas, list) or not reglas:
        raise ErrorSeedTaxonomiaPrototipo(
            "El YAML de taxonomía no define ninguna regla de inferencia"
        )

    if not (12 <= len(competencias) <= 15):
        raise ErrorSeedTaxonomiaPrototipo(
            "La taxonomía del prototipo debe tener entre 12 y 15 competencias "
            f"(encontradas: {len(competencias)})"
        )

    codigos = {c["codigo"] for c in competencias}
    if "Desarrollo_Web" not in codigos:
        raise ErrorSeedTaxonomiaPrototipo(
            "La taxonomía del prototipo debe incluir la competencia 'Desarrollo_Web'"
        )
    if "Gestión_de_proyectos" not in codigos:
        raise ErrorSeedTaxonomiaPrototipo(
            "La taxonomía del prototipo debe incluir la competencia 'Gestión_de_proyectos'"
        )

    for regla in reglas:
        if regla.get("fuente_tipo") not in FUENTES_TIPO_VALIDAS:
            raise ErrorSeedTaxonomiaPrototipo(
                f"fuente_tipo no reconocido en regla {regla.get('id_regla')!r}: "
                f"{regla.get('fuente_tipo')!r}"
            )
        if regla.get("competencia") not in codigos:
            raise ErrorSeedTaxonomiaPrototipo(
                f"La regla {regla.get('id_regla')!r} referencia una competencia "
                f"inexistente en el YAML: {regla.get('competencia')!r}"
            )

    reglas_web01 = [r for r in reglas if r.get("id_regla") == "R-WEB-01"]
    if len(reglas_web01) != 1:
        raise ErrorSeedTaxonomiaPrototipo("El YAML de taxonomía debe definir exactamente R-WEB-01")
    web01 = reglas_web01[0]
    if (
        web01.get("fuente_tipo") != "experiencia"
        or (web01.get("criterio") or {}).get("tema") != "desarrollo_web"
        or web01.get("competencia") != "Desarrollo_Web"
        or web01.get("peso") != 1
    ):
        raise ErrorSeedTaxonomiaPrototipo(
            "R-WEB-01 no coincide con el ejemplo trabajado de design.md "
            "(experiencia, tema=desarrollo_web, competencia=Desarrollo_Web, peso=1)"
        )

    if not any(r.get("competencia") == "Gestión_de_proyectos" for r in reglas):
        raise ErrorSeedTaxonomiaPrototipo(
            "El YAML de taxonomía debe incluir al menos una regla para "
            "'Gestión_de_proyectos'"
        )

    reglas_activas = [r for r in reglas if r.get("activa", True)]
    if len(reglas_activas) < 2:
        raise ErrorSeedTaxonomiaPrototipo(
            "El YAML de taxonomía debe definir al menos 2 reglas activas "
            f"(encontradas: {len(reglas_activas)})"
        )

    for relacion in relaciones:
        if relacion.get("tipo") not in TIPOS_RELACION_VALIDOS:
            raise ErrorSeedTaxonomiaPrototipo(
                f"tipo de competencia_relacion no reconocido: {relacion.get('tipo')!r}"
            )
        if relacion.get("origen") not in codigos or relacion.get("destino") not in codigos:
            raise ErrorSeedTaxonomiaPrototipo(
                "competencia_relacion referencia una competencia inexistente en el YAML: "
                f"{relacion!r}"
            )

    return documento


def _insertar_competencias(conn: sqlite3.Connection, competencias: list[dict]) -> dict[str, int]:
    """Inserta las competencias y devuelve el mapeo `codigo -> id`."""
    ids_por_codigo: dict[str, int] = {}
    for c in competencias:
        cursor = conn.execute(
            """
            INSERT INTO competencia (codigo, nombre, descripcion, ambito)
            VALUES (?, ?, ?, 'prototipo')
            """,
            (c["codigo"], c["nombre"], c.get("descripcion")),
        )
        ids_por_codigo[c["codigo"]] = cursor.lastrowid
    return ids_por_codigo


def _insertar_competencia_relaciones(
    conn: sqlite3.Connection, relaciones: list[dict], ids_por_codigo: dict[str, int]
) -> int:
    for r in relaciones:
        conn.execute(
            """
            INSERT INTO competencia_relacion (origen_id, destino_id, tipo)
            VALUES (?, ?, ?)
            """,
            (ids_por_codigo[r["origen"]], ids_por_codigo[r["destino"]], r["tipo"]),
        )
    return len(relaciones)


def _insertar_reglas_inferencia(
    conn: sqlite3.Connection, reglas: list[dict], ids_por_codigo: dict[str, int]
) -> int:
    for r in reglas:
        criterio = dict(r.get("criterio") or {})
        criterio["regla_codigo"] = r["id_regla"]
        criterio_json = json.dumps(criterio, ensure_ascii=False, sort_keys=True)

        conn.execute(
            """
            INSERT INTO regla_inferencia (
                version, fuente_tipo, criterio_json, competencia_id, peso, activa
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                r.get("version", 1),
                r["fuente_tipo"],
                criterio_json,
                ids_por_codigo[r["competencia"]],
                r["peso"],
                1 if r.get("activa", True) else 0,
            ),
        )
    return len(reglas)


def seed_taxonomia_prototipo(
    conn: sqlite3.Connection, seeds_dir: Path | None = None
) -> ResumenSeedTaxonomiaPrototipo:
    """Carga la taxonomía del prototipo y sus reglas de inferencia en `conn`.

    Requiere que la migración 003 ya se haya aplicado sobre `conn`. No
    hace commit: lo decide el llamador, para que pueda formar parte de
    una transacción mayor (p. ej. el comando único de seed de la tarea
    2.6). No depende de que el catálogo real (tareas 2.2-2.4) esté
    cargado: no inserta ninguna fila en `asignatura_competencia`.

    Args:
        conn: conexión SQLite abierta con las migraciones ya aplicadas.
        seeds_dir: directorio con `taxonomia.yaml`. Por defecto,
            `seeds/prototipo/` en la raíz del repositorio.
    """
    directorio = seeds_dir if seeds_dir is not None else DEFAULT_SEEDS_DIR
    documento = cargar_taxonomia_yaml(directorio / DEFAULT_YAML_NAME)

    ids_por_codigo = _insertar_competencias(conn, documento["competencias"])
    total_relaciones = _insertar_competencia_relaciones(
        conn, documento.get("competencia_relaciones") or [], ids_por_codigo
    )
    total_reglas = _insertar_reglas_inferencia(
        conn, documento["reglas_inferencia"], ids_por_codigo
    )

    return ResumenSeedTaxonomiaPrototipo(
        total_competencias=len(ids_por_codigo),
        total_competencia_relaciones=total_relaciones,
        total_reglas_inferencia=total_reglas,
    )


def main() -> None:
    """Punto de entrada manual: aplica migraciones y carga la taxonomía."""
    from app.db.connection import get_connection
    from app.db.migrate import run_migrations

    conn = get_connection()
    try:
        run_migrations(conn)
        resumen = seed_taxonomia_prototipo(conn)
        conn.commit()
    finally:
        conn.close()

    print(
        "Taxonomía del prototipo cargada: competencias="
        f"{resumen.total_competencias}, "
        f"competencia_relaciones={resumen.total_competencia_relaciones}, "
        f"reglas_inferencia={resumen.total_reglas_inferencia}"
    )


if __name__ == "__main__":
    main()
