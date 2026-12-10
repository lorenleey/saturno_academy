"""Cargador del perfil del Estudiante C "Sofía" (tarea 2.10, Escenario B
de `design.md`/`requirements.md`).

Inserta en una conexión SQLite (con las migraciones 001-007,
`seed_taxonomia_prototipo` -2.5- y `seed_usuarios_sinteticos` -2.7- ya
aplicados, y con Sofía ya insertada por este último) el perfil descrito
en el Escenario B ("Mismo Contexto, Cambio de Situación Temporal",
`requirements.md`) y en la tabla de personas sintéticas de `design.md`:

- **Disponibilidad con historial (REQ-11, REQ-14, REQ-16):** Sofía tenía,
  desde 2024-01-15, una disponibilidad de 10 h/semana, franjas "mañanas"
  y "tardes", carga deseada "moderada". El 2024-09-10 ese valor se
  sustituyó por el actual: 3 h/semana, franja "fines_de_semana", carga
  deseada "baja". El valor ANTERIOR queda conservado en
  `historial_version` (`categoria='contexto_disponibilidad'`,
  `valido_desde='2024-01-15'`, `valido_hasta='2024-09-10'`, el momento en
  que se sustituyó); el valor ACTUAL es la única fila de `disponibilidad`
  (una fila por estudiante, migración 006), con
  `actualizado_en='2024-09-10'`.

  **Criterio de `entidad_id` elegido (no hay ambigüedad en el esquema,
  pero se documenta explícitamente):** `disponibilidad` tiene como clave
  primaria el propio `estudiante_id` (no un `id` autogenerado propio: una
  sola fila por estudiante, ver migración 006), así que no existe un "id
  de la fila de disponibilidad" distinto del id del estudiante. Este
  loader usa, por tanto, `entidad_id = estudiante_id` para
  `categoria='contexto_disponibilidad'`: es el único identificador
  estable de "la disponibilidad de Sofía" que no depende de ningún otro
  valor autogenerado, y es consistente con que una sola fila de
  `disponibilidad` por estudiante solo necesita una "línea de versiones"
  por estudiante en `historial_version` (`UNIQUE(categoria, entidad_id,
  version_n)`, migración 007).

- **3 experiencias (REQ-11, Escenario B):** una laboral, un proyecto y un
  voluntariado, todas con fechas anteriores a la disponibilidad actual
  (2024-09-10).

- **5 competencias acreditadas (REQ-16, RN-24):** cinco competencias de
  la taxonomía del prototipo (`seed_taxonomia_prototipo`, tarea 2.5) con
  `origen='acreditada'`, cada una con su propia evidencia
  `tipo_evidencia='de_competencia'` (subtipo `titulo`,
  `certificado_aprovechamiento_con_evaluacion` o
  `certificacion_externa_verificable`, lista cerrada de la migración 005)
  y su fila correspondiente en `acreditacion`, que el trigger
  `trg_acreditacion_insert_evidencia_de_competencia` exige que referencie
  una evidencia `de_competencia` (RN-24).

Requisitos: REQ-11, REQ-14, REQ-16; Escenario B.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

#: Fecha desde la que fue válida la disponibilidad anterior de Sofía.
FECHA_VERSION_ANTERIOR: str = "2024-01-15"

#: Fecha en la que la disponibilidad anterior se sustituyó por la actual
#: (`historial_version.valido_hasta` de la versión anterior y
#: `disponibilidad.actualizado_en` de la actual).
FECHA_VERSION_ACTUAL: str = "2024-09-10"

#: Valor ANTERIOR de la disponibilidad de Sofía (design.md: "pasa de 10h
#: (2024-01-15) a 3h (2024-09-10)"), tal y como se guarda en el
#: `snapshot_json` de `historial_version`. Las claves reflejan las
#: columnas de `disponibilidad` (migración 006); `modalidad` no lo fija
#: design.md explícitamente, se elige "presencial" como valor razonable
#: coherente con una disponibilidad amplia (10h) de carga moderada.
DISPONIBILIDAD_ANTERIOR: dict = {
    "horas_semanales": 10,
    "franjas": ["mañanas", "tardes"],
    "modalidad": "presencial",
    "carga_deseada": "moderada",
}

#: Valor ACTUAL de la disponibilidad de Sofía, insertado en
#: `disponibilidad`. Igual que en `DISPONIBILIDAD_ANTERIOR`, `modalidad`
#: no lo fija design.md; se elige "online" como valor razonable coherente
#: con una disponibilidad reducida (3h) concentrada en fines de semana.
DISPONIBILIDAD_ACTUAL: dict = {
    "horas_semanales": 3,
    "franjas": ["fines_de_semana"],
    "modalidad": "online",
    "carga_deseada": "baja",
}

#: Las 3 experiencias de Sofía (Escenario B), con fechas anteriores a
#: `FECHA_VERSION_ACTUAL` (2024-09-10).
EXPERIENCIAS: tuple[dict, ...] = (
    {
        "tipo": "laboral",
        "titulo": "Prácticas en soporte técnico",
        "descripcion": "Atención de incidencias y soporte a usuarios en el departamento de TI.",
        "fecha_inicio": "2022-09-01",
        "fecha_fin": "2023-06-30",
    },
    {
        "tipo": "proyecto",
        "titulo": "Proyecto de análisis de datos académicos",
        "descripcion": "Limpieza y visualización de datos de rendimiento académico para un trabajo de curso.",
        "fecha_inicio": "2023-09-01",
        "fecha_fin": "2024-02-28",
    },
    {
        "tipo": "voluntariado",
        "titulo": "Voluntariado de alfabetización digital",
        "descripcion": "Talleres de uso básico de ordenador e internet para personas mayores.",
        "fecha_inicio": "2023-02-01",
        "fecha_fin": "2023-07-31",
    },
)

#: Códigos de las 5 competencias de la taxonomía del prototipo
#: (`seeds/prototipo/taxonomia.yaml`, tarea 2.5) que Sofía tiene
#: acreditadas (Escenario B: "5 acreditadas"), y el subtipo de evidencia
#: `de_competencia` (lista cerrada de la migración 005) con el que se
#: acredita cada una.
SUBTIPO_POR_CODIGO_COMPETENCIA: dict[str, str] = {
    "Desarrollo_Web": "titulo",
    "Aprendizaje_Automatico": "certificado_aprovechamiento_con_evaluacion",
    "Procesamiento_Datos": "titulo",
    "Trabajo_en_Equipo": "certificacion_externa_verificable",
    "Comunicacion_Tecnica": "certificado_aprovechamiento_con_evaluacion",
}

#: Códigos de las 5 competencias acreditadas, en el orden en que se
#: insertan (mismo orden que :data:`SUBTIPO_POR_CODIGO_COMPETENCIA`).
CODIGOS_COMPETENCIAS_ACREDITADAS: tuple[str, ...] = tuple(SUBTIPO_POR_CODIGO_COMPETENCIA)


class ErrorSeedEscenarioBSofia(ValueError):
    """La taxonomía del prototipo no tiene las competencias que requiere el Escenario B."""


@dataclass(frozen=True)
class ResumenSeedEscenarioBSofia:
    """Resumen de lo insertado por :func:`seed_escenario_b_sofia`."""

    horas_semanales_version_anterior: int
    horas_semanales_actual: int
    total_experiencias: int
    total_competencias_acreditadas: int


def _insertar_historial_disponibilidad_anterior(conn: sqlite3.Connection, estudiante_id: int) -> None:
    """Inserta en `historial_version` el valor ANTERIOR de la disponibilidad.

    Ver criterio de `entidad_id` en el docstring del módulo:
    `entidad_id = estudiante_id`.
    """
    snapshot_json = json.dumps(DISPONIBILIDAD_ANTERIOR, ensure_ascii=False)
    conn.execute(
        """
        INSERT INTO historial_version (
            estudiante_id, categoria, entidad_id, version_n,
            snapshot_json, valido_desde, valido_hasta
        ) VALUES (?, 'contexto_disponibilidad', ?, 1, ?, ?, ?)
        """,
        (
            estudiante_id,
            estudiante_id,
            snapshot_json,
            FECHA_VERSION_ANTERIOR,
            FECHA_VERSION_ACTUAL,
        ),
    )


def _insertar_disponibilidad_actual(conn: sqlite3.Connection, estudiante_id: int) -> None:
    """Inserta en `disponibilidad` el valor ACTUAL (único por estudiante)."""
    conn.execute(
        """
        INSERT INTO disponibilidad (
            estudiante_id, horas_semanales, franjas_json, modalidad,
            carga_deseada, actualizado_en
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            estudiante_id,
            DISPONIBILIDAD_ACTUAL["horas_semanales"],
            json.dumps(DISPONIBILIDAD_ACTUAL["franjas"], ensure_ascii=False),
            DISPONIBILIDAD_ACTUAL["modalidad"],
            DISPONIBILIDAD_ACTUAL["carga_deseada"],
            FECHA_VERSION_ACTUAL,
        ),
    )


def _insertar_experiencias(conn: sqlite3.Connection, estudiante_id: int) -> int:
    """Inserta las 3 experiencias de Sofía. Devuelve el total insertado."""
    for experiencia in EXPERIENCIAS:
        conn.execute(
            """
            INSERT INTO experiencia (
                estudiante_id, tipo, titulo, descripcion, fecha_inicio, fecha_fin
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                estudiante_id,
                experiencia["tipo"],
                experiencia["titulo"],
                experiencia["descripcion"],
                experiencia["fecha_inicio"],
                experiencia["fecha_fin"],
            ),
        )
    return len(EXPERIENCIAS)


def _cargar_ids_competencias(
    conn: sqlite3.Connection, codigos: tuple[str, ...]
) -> dict[str, int]:
    """Lee `id` de cada `codigo` en `competencia`, exigiendo que ya exista.

    El Escenario B solo usa competencias de la taxonomía del prototipo
    (tarea 2.5): si falta alguna, falla de forma explícita en vez de
    insertar una acreditación sobre una competencia inexistente.
    """
    marcadores = ",".join("?" for _ in codigos)
    filas = conn.execute(
        f"SELECT codigo, id FROM competencia WHERE codigo IN ({marcadores})",
        codigos,
    ).fetchall()
    por_codigo = {fila["codigo"]: fila["id"] for fila in filas}

    faltantes = set(codigos) - set(por_codigo)
    if faltantes:
        raise ErrorSeedEscenarioBSofia(
            "Faltan en la taxonomía del prototipo las competencias "
            f"{sorted(faltantes)}; este loader requiere que "
            "`seed_taxonomia_prototipo` (tarea 2.5) ya se haya cargado sobre "
            "la misma conexión."
        )

    return por_codigo


def _insertar_competencias_acreditadas(
    conn: sqlite3.Connection, estudiante_id: int, ids_por_codigo: dict[str, int]
) -> int:
    """Inserta, por cada competencia acreditada, sus 3 filas asociadas:
    `competencia_estudiante` (origen='acreditada'), `evidencia`
    (tipo_evidencia='de_competencia') y `acreditacion` (RN-24).

    Devuelve el total de competencias acreditadas insertadas.
    """
    for codigo in CODIGOS_COMPETENCIAS_ACREDITADAS:
        competencia_id = ids_por_codigo[codigo]
        subtipo = SUBTIPO_POR_CODIGO_COMPETENCIA[codigo]

        cursor_competencia = conn.execute(
            """
            INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen)
            VALUES (?, ?, 'acreditada')
            """,
            (estudiante_id, competencia_id),
        )
        competencia_estudiante_id = cursor_competencia.lastrowid

        cursor_evidencia = conn.execute(
            """
            INSERT INTO evidencia (
                estudiante_id, tipo_evidencia, subtipo, titulo, competencia_estudiante_id
            ) VALUES (?, 'de_competencia', ?, ?, ?)
            """,
            (
                estudiante_id,
                subtipo,
                f"Evidencia de {codigo.replace('_', ' ')}",
                competencia_estudiante_id,
            ),
        )
        evidencia_id = cursor_evidencia.lastrowid

        conn.execute(
            """
            INSERT INTO acreditacion (competencia_estudiante_id, evidencia_id)
            VALUES (?, ?)
            """,
            (competencia_estudiante_id, evidencia_id),
        )

    return len(CODIGOS_COMPETENCIAS_ACREDITADAS)


def seed_escenario_b_sofia(
    conn: sqlite3.Connection, estudiante_c_id: int
) -> ResumenSeedEscenarioBSofia:
    """Carga el perfil de Sofía (Escenario B) en `conn`.

    Requiere que, sobre `conn`, ya se hayan aplicado las migraciones
    001-007, `seed_taxonomia_prototipo` (2.5, que inserta las
    competencias de la taxonomía del prototipo) y
    `seed_usuarios_sinteticos` (2.7, que inserta a Sofía). No hace
    commit: lo decide el llamador, para que pueda formar parte de una
    transacción mayor (p. ej. el comando único de seed de la tarea 2.6).

    Args:
        conn: conexión SQLite abierta con las migraciones y los seeds
            previos ya aplicados.
        estudiante_c_id: `id` en `usuario` de Sofía (Estudiante C), p. ej.
            `resumen_usuarios_sinteticos.ids_por_clave["estudiante_c"]`.

    Returns:
        Un :class:`ResumenSeedEscenarioBSofia` con los totales insertados.

    Raises:
        ErrorSeedEscenarioBSofia: si falta alguna de las 5 competencias
            de :data:`CODIGOS_COMPETENCIAS_ACREDITADAS` en la taxonomía
            del prototipo.
    """
    ids_por_codigo = _cargar_ids_competencias(conn, CODIGOS_COMPETENCIAS_ACREDITADAS)

    _insertar_historial_disponibilidad_anterior(conn, estudiante_c_id)
    _insertar_disponibilidad_actual(conn, estudiante_c_id)
    total_experiencias = _insertar_experiencias(conn, estudiante_c_id)
    total_competencias = _insertar_competencias_acreditadas(
        conn, estudiante_c_id, ids_por_codigo
    )

    return ResumenSeedEscenarioBSofia(
        horas_semanales_version_anterior=DISPONIBILIDAD_ANTERIOR["horas_semanales"],
        horas_semanales_actual=DISPONIBILIDAD_ACTUAL["horas_semanales"],
        total_experiencias=total_experiencias,
        total_competencias_acreditadas=total_competencias,
    )


def main() -> None:
    """Punto de entrada manual: aplica migraciones y los seeds previos necesarios."""
    from app.db.connection import get_connection
    from app.db.migrate import run_migrations
    from app.db.seed_taxonomia_prototipo import seed_taxonomia_prototipo
    from app.db.seed_usuarios_sinteticos import seed_usuarios_sinteticos

    conn = get_connection()
    try:
        run_migrations(conn)
        seed_taxonomia_prototipo(conn)
        resumen_usuarios = seed_usuarios_sinteticos(conn)
        resumen = seed_escenario_b_sofia(
            conn,
            estudiante_c_id=resumen_usuarios.ids_por_clave["estudiante_c"],
        )
        conn.commit()
    finally:
        conn.close()

    print(
        "Escenario B cargado: Sofía "
        f"disponibilidad_anterior={resumen.horas_semanales_version_anterior}h "
        f"disponibilidad_actual={resumen.horas_semanales_actual}h "
        f"experiencias={resumen.total_experiencias} "
        f"competencias_acreditadas={resumen.total_competencias_acreditadas}"
    )


if __name__ == "__main__":
    main()
