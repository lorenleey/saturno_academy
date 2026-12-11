"""Cargador de las necesidades funcionales de Irene (Estudiante G),
tarea 2.12, Escenario D de `design.md`/`requirements.md`.

Inserta en una conexión SQLite (con las migraciones 001-007 y
`seed_usuarios_sinteticos` -2.7- ya aplicados, e Irene ya insertada por
este último):

- Exactamente DOS filas en `necesidad_funcional`: `recordatorios_frecuentes`
  y `objetivos_pequenos`, ambas códigos del catálogo cerrado
  `catalogo_necesidad` (migración 006). La tabla no tiene columna de texto
  libre ni de diagnóstico (REQ-13, RN-09/RN-10/RN-11): Irene registra
  necesidades funcionales SIN ninguna información de diagnóstico.
- Una fila en `visibilidad_categoria` con categoria='necesidades_funcionales'
  y `visible_mentor=0` explícito (REQ-27, RN-21): la visibilidad hacia el
  mentor está desactivada por defecto y aquí queda registrada de forma
  explícita.

NO inserta nada en `experiencia`, `competencia_estudiante`, `objetivo`,
`disponibilidad`, `preferencia_aprendizaje` ni `historial_version`: las
necesidades funcionales no tienen historial (REQ-13 AC6, REQ-14 AC7).

Requisitos: REQ-13, REQ-14, REQ-27; Escenario D.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

#: Códigos del catálogo cerrado `catalogo_necesidad` que Irene registra.
CODIGOS_NECESIDADES_IRENE: tuple[str, ...] = (
    "recordatorios_frecuentes",
    "objetivos_pequenos",
)

#: Categoría de `visibilidad_categoria` asociada a las necesidades funcionales.
CATEGORIA_VISIBILIDAD: str = "necesidades_funcionales"


class ErrorSeedEscenarioDIrene(ValueError):
    """Falta en `catalogo_necesidad` algún código que requiere el Escenario D."""


@dataclass(frozen=True)
class ResumenSeedEscenarioDIrene:
    """Resumen de lo insertado por :func:`seed_escenario_d_irene`."""

    codigos_necesidades: tuple[str, ...]
    total_necesidades: int
    visible_mentor: int


def seed_escenario_d_irene(
    conn: sqlite3.Connection, estudiante_g_id: int
) -> ResumenSeedEscenarioDIrene:
    """Carga las necesidades funcionales de Irene (Escenario D) en `conn`.

    No hace commit: lo decide el llamador.

    Raises:
        ErrorSeedEscenarioDIrene: si algún código no existe en
            `catalogo_necesidad`. No se inserta nada en ese caso.
    """
    for codigo in CODIGOS_NECESIDADES_IRENE:
        fila = conn.execute(
            "SELECT 1 FROM catalogo_necesidad WHERE codigo = ?", (codigo,)
        ).fetchone()
        if fila is None:
            raise ErrorSeedEscenarioDIrene(
                f"Falta en `catalogo_necesidad` el código {codigo!r}; este "
                "loader requiere las migraciones 001-007 ya aplicadas."
            )

    for codigo in CODIGOS_NECESIDADES_IRENE:
        conn.execute(
            "INSERT INTO necesidad_funcional (estudiante_id, codigo) VALUES (?, ?)",
            (estudiante_g_id, codigo),
        )

    conn.execute(
        """
        INSERT INTO visibilidad_categoria (estudiante_id, categoria, visible_mentor)
        VALUES (?, ?, 0)
        """,
        (estudiante_g_id, CATEGORIA_VISIBILIDAD),
    )

    return ResumenSeedEscenarioDIrene(
        codigos_necesidades=CODIGOS_NECESIDADES_IRENE,
        total_necesidades=len(CODIGOS_NECESIDADES_IRENE),
        visible_mentor=0,
    )


def main() -> None:
    """Punto de entrada manual: aplica migraciones y los seeds previos necesarios."""
    from app.db.connection import get_connection
    from app.db.migrate import run_migrations
    from app.db.seed_usuarios_sinteticos import seed_usuarios_sinteticos

    conn = get_connection()
    try:
        run_migrations(conn)
        resumen_usuarios = seed_usuarios_sinteticos(conn)
        resumen = seed_escenario_d_irene(
            conn, estudiante_g_id=resumen_usuarios.ids_por_clave["estudiante_g"]
        )
        conn.commit()
    finally:
        conn.close()

    print(
        "Escenario D cargado: Irene necesidades="
        f"{','.join(resumen.codigos_necesidades)} "
        f"visible_mentor={resumen.visible_mentor}"
    )


if __name__ == "__main__":
    main()
