"""Cargador de usuarios y asignaciones sinteticas (tarea 2.7).

Inserta en una conexion SQLite (con la migracion 001 ya aplicada) las
personas demo descritas en `design.md`
(`.kiro/specs/ufv-perfil-estudiante/design.md`, seccion "Personas
sinteticas y escenarios"): Mentor 1, Mentor 2 y los Estudiantes A-G
(nombres ficticios Lucía, Marcos, Sofía, Daniel, Elena, Pablo, Irene),
todos con `es_sintetico=1`; y las asignaciones mentor-estudiante del
Escenario E: Mentor 1 asignado a A, C, D, E, F y G (6 asignaciones),
Mentor 2 asignado solo a B (1 asignacion), ambas `activa=1`.

Esta tarea solo carga usuarios y asignaciones. Los expedientes, perfiles
y necesidades funcionales de cada estudiante (Escenarios A-G) se cargan
en las tareas 2.8-2.12, que dependen de esta.

La "fuente de verdad" versionable vive en
`seeds/sintetico/usuarios_asignaciones.yaml`. El loader valida que el
YAML coincide exactamente con las personas y asignaciones descritas en
design.md (mismas claves, mismos nombres ficticios, mismas asignaciones)
antes de insertar nada, para detectar pronto cualquier desviacion
accidental del fichero respecto a la especificacion.

Requisitos: REQ-01, REQ-20, REQ-23.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import yaml

# backend/app/db/seed_usuarios_sinteticos.py -> backend -> repo root
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_SEEDS_DIR = REPO_ROOT / "seeds" / "sintetico"
DEFAULT_YAML_NAME = "usuarios_asignaciones.yaml"

#: Nombres ficticios esperados para cada clave de estudiante (Escenarios
#: A-G de design.md), en el mismo orden en que se usan en tasks.md
#: (tareas 2.8-2.12).
NOMBRES_ESTUDIANTES_POR_CLAVE: dict[str, str] = {
    "estudiante_a": "Lucía",
    "estudiante_b": "Marcos",
    "estudiante_c": "Sofía",
    "estudiante_d": "Daniel",
    "estudiante_e": "Elena",
    "estudiante_f": "Pablo",
    "estudiante_g": "Irene",
}

#: Claves de mentor esperadas.
CLAVES_MENTORES: frozenset[str] = frozenset({"mentor_1", "mentor_2"})

#: Asignaciones esperadas del Escenario E de design.md: Mentor 1 a A, C,
#: D, E, F, G; Mentor 2 solo a B. Ningun otro cruce.
ASIGNACIONES_ESPERADAS: dict[str, frozenset[str]] = {
    "mentor_1": frozenset(
        {
            "estudiante_a",
            "estudiante_c",
            "estudiante_d",
            "estudiante_e",
            "estudiante_f",
            "estudiante_g",
        }
    ),
    "mentor_2": frozenset({"estudiante_b"}),
}


class ErrorSeedUsuariosSinteticos(ValueError):
    """El YAML de `seeds/sintetico/` no tiene el formato esperado."""


@dataclass(frozen=True)
class ResumenSeedUsuariosSinteticos:
    """Resumen de lo insertado por :func:`seed_usuarios_sinteticos`."""

    total_mentores: int
    total_estudiantes: int
    total_asignaciones: int
    #: Mapeo `clave` (del YAML) -> `id` (en `usuario`), para que los
    #: seeds posteriores (tareas 2.8-2.12) puedan referenciar a estas
    #: personas sin volver a consultar la base de datos por nombre.
    ids_por_clave: dict[str, int]


def cargar_usuarios_asignaciones_yaml(ruta: Path) -> dict:
    """Lee y valida `usuarios_asignaciones.yaml` contra design.md.

    Devuelve el documento YAML ya parseado si pasa todas las
    comprobaciones.
    """
    if not ruta.is_file():
        raise ErrorSeedUsuariosSinteticos(
            f"No existe el YAML de usuarios/asignaciones sinteticas: {ruta}"
        )

    with ruta.open("r", encoding="utf-8") as f:
        documento = yaml.safe_load(f)

    if not isinstance(documento, dict):
        raise ErrorSeedUsuariosSinteticos(
            f"El YAML de usuarios/asignaciones sinteticas no es un mapeo: {ruta}"
        )

    usuarios = documento.get("usuarios") or {}
    mentores = usuarios.get("mentores") or []
    estudiantes = usuarios.get("estudiantes") or []
    asignaciones = documento.get("asignaciones") or []

    claves_mentores_yaml = {m.get("clave") for m in mentores}
    if claves_mentores_yaml != CLAVES_MENTORES:
        raise ErrorSeedUsuariosSinteticos(
            f"El YAML debe definir exactamente los mentores {sorted(CLAVES_MENTORES)} "
            f"(encontrados: {sorted(claves_mentores_yaml)})"
        )

    claves_estudiantes_yaml = {e.get("clave") for e in estudiantes}
    claves_estudiantes_esperadas = set(NOMBRES_ESTUDIANTES_POR_CLAVE)
    if claves_estudiantes_yaml != claves_estudiantes_esperadas:
        raise ErrorSeedUsuariosSinteticos(
            "El YAML debe definir exactamente los Estudiantes A-G "
            f"(esperados: {sorted(claves_estudiantes_esperadas)}, "
            f"encontrados: {sorted(claves_estudiantes_yaml)})"
        )

    for estudiante in estudiantes:
        clave = estudiante.get("clave")
        nombre_esperado = NOMBRES_ESTUDIANTES_POR_CLAVE[clave]
        if estudiante.get("nombre_demo") != nombre_esperado:
            raise ErrorSeedUsuariosSinteticos(
                f"El Estudiante {clave!r} debe llamarse {nombre_esperado!r} "
                f"segun design.md (encontrado: {estudiante.get('nombre_demo')!r})"
            )

    for persona in (*mentores, *estudiantes):
        if not persona.get("nombre_demo"):
            raise ErrorSeedUsuariosSinteticos(f"Persona sin nombre_demo: {persona!r}")

    claves_validas = claves_mentores_yaml | claves_estudiantes_yaml
    asignaciones_por_mentor: dict[str, set[str]] = {clave: set() for clave in CLAVES_MENTORES}
    for asignacion in asignaciones:
        mentor = asignacion.get("mentor")
        estudiante = asignacion.get("estudiante")
        if mentor not in claves_mentores_yaml:
            raise ErrorSeedUsuariosSinteticos(
                f"La asignacion {asignacion!r} referencia un mentor desconocido: {mentor!r}"
            )
        if estudiante not in claves_validas or estudiante in claves_mentores_yaml:
            raise ErrorSeedUsuariosSinteticos(
                f"La asignacion {asignacion!r} referencia un estudiante desconocido: "
                f"{estudiante!r}"
            )
        if asignacion.get("activa") is not True:
            raise ErrorSeedUsuariosSinteticos(
                f"La asignacion {asignacion!r} debe estar activa (activa: true)"
            )
        asignaciones_por_mentor[mentor].add(estudiante)

    if asignaciones_por_mentor != {k: set(v) for k, v in ASIGNACIONES_ESPERADAS.items()}:
        raise ErrorSeedUsuariosSinteticos(
            "Las asignaciones del YAML no coinciden con el Escenario E de design.md "
            f"(esperadas: {ASIGNACIONES_ESPERADAS}, encontradas: {asignaciones_por_mentor})"
        )

    return documento


def _insertar_usuarios(
    conn: sqlite3.Connection, mentores: list[dict], estudiantes: list[dict]
) -> dict[str, int]:
    """Inserta mentores y estudiantes; devuelve el mapeo `clave -> id`."""
    ids_por_clave: dict[str, int] = {}
    for mentor in mentores:
        cursor = conn.execute(
            "INSERT INTO usuario (nombre_demo, rol) VALUES (?, 'mentor')",
            (mentor["nombre_demo"],),
        )
        ids_por_clave[mentor["clave"]] = cursor.lastrowid
    for estudiante in estudiantes:
        cursor = conn.execute(
            "INSERT INTO usuario (nombre_demo, rol) VALUES (?, 'estudiante')",
            (estudiante["nombre_demo"],),
        )
        ids_por_clave[estudiante["clave"]] = cursor.lastrowid
    return ids_por_clave


def _insertar_asignaciones(
    conn: sqlite3.Connection, asignaciones: list[dict], ids_por_clave: dict[str, int]
) -> int:
    for asignacion in asignaciones:
        conn.execute(
            "INSERT INTO asignacion (mentor_id, estudiante_id, activa) VALUES (?, ?, 1)",
            (ids_por_clave[asignacion["mentor"]], ids_por_clave[asignacion["estudiante"]]),
        )
    return len(asignaciones)


def seed_usuarios_sinteticos(
    conn: sqlite3.Connection, seeds_dir: Path | None = None
) -> ResumenSeedUsuariosSinteticos:
    """Carga los usuarios y asignaciones sinteticos en `conn`.

    Requiere que la migracion 001 ya se haya aplicado sobre `conn`. No
    hace commit: lo decide el llamador, para que pueda formar parte de
    una transaccion mayor (p. ej. el comando unico de seed de la tarea
    2.6). No depende de los seeds de catalogo/taxonomia (2.2-2.5): solo
    usa las tablas `usuario` y `asignacion` de la migracion 001.

    Args:
        conn: conexion SQLite abierta con las migraciones ya aplicadas.
        seeds_dir: directorio con `usuarios_asignaciones.yaml`. Por
            defecto, `seeds/sintetico/` en la raiz del repositorio.
    """
    directorio = seeds_dir if seeds_dir is not None else DEFAULT_SEEDS_DIR
    documento = cargar_usuarios_asignaciones_yaml(directorio / DEFAULT_YAML_NAME)

    mentores = documento["usuarios"]["mentores"]
    estudiantes = documento["usuarios"]["estudiantes"]
    asignaciones = documento["asignaciones"]

    ids_por_clave = _insertar_usuarios(conn, mentores, estudiantes)
    total_asignaciones = _insertar_asignaciones(conn, asignaciones, ids_por_clave)

    return ResumenSeedUsuariosSinteticos(
        total_mentores=len(mentores),
        total_estudiantes=len(estudiantes),
        total_asignaciones=total_asignaciones,
        ids_por_clave=ids_por_clave,
    )


def main() -> None:
    """Punto de entrada manual: aplica migraciones y carga usuarios/asignaciones."""
    from app.db.connection import get_connection
    from app.db.migrate import run_migrations

    conn = get_connection()
    try:
        run_migrations(conn)
        resumen = seed_usuarios_sinteticos(conn)
        conn.commit()
    finally:
        conn.close()

    print(
        "Usuarios y asignaciones sinteticas cargados: mentores="
        f"{resumen.total_mentores}, estudiantes={resumen.total_estudiantes}, "
        f"asignaciones={resumen.total_asignaciones}"
    )


if __name__ == "__main__":
    main()
