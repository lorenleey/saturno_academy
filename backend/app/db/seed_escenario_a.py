"""Cargador de los expedientes y la disponibilidad de los Estudiantes A
"Lucía" y B "Marcos" (tarea 2.8, Escenario A de `design.md`/`requirements.md`).

Inserta en una conexión SQLite (con las migraciones 001-007 y
`seed_catalogo_real` -2.2- ya aplicados, y con Lucía/Marcos ya insertados
por `seed_usuarios_sinteticos` -2.7-) las matrículas y la disponibilidad
descritas en el Escenario A ("Mismo Nivel Académico, Contexto Distinto",
`requirements.md`) y en la tabla de personas sintéticas de `design.md`:

- **Lucía (Estudiante A):** 1º curso completo (las 11 asignaturas
  verificadas de 1º, Anexo A.1: 8800-8809 y 8820), que suman exactamente
  60 ECTS; nota media 7.5; disponibilidad de 12 h/semana, franja
  "tardes", carga deseada "alta".
- **Marcos (Estudiante B):** el mismo 1º curso completo más Estadística
  II (8821, 2º curso), que suman exactamente 66 ECTS; nota media 7.3;
  disponibilidad de 4 h/semana, franja "fines_de_semana", carga deseada
  "baja".

Todas las matrículas quedan con `creditos_estado='coincide_catalogo'`
(RN-23): las 12 asignaturas usadas (8800-8809, 8820, 8821) son de 1º/2º
curso con ECTS verificados por `seed_catalogo_real`, así que el trigger
`trg_matricula_insert_creditos_coherentes` (migración 004) exige
`creditos_estado='coincide_catalogo'` y `creditos = asignatura.ects`;
este loader lee el ECTS real de cada asignatura desde `asignatura` en
vez de asumirlo, para no duplicar un valor que ya vive en el catálogo y
quedar automáticamente coherente con el trigger.

**Notas individuales:** design.md documenta la nota media de cada
estudiante como un dato agregado del Escenario A, sin exigir una fórmula
concreta de cálculo (esa fórmula la implementará el servicio de perfil
académico en la tarea 3.12/3.14). Este loader elige notas individuales,
una por asignatura, tales que su **media aritmética simple sale
EXACTAMENTE** 7.5 (Lucía, 11 notas que suman 82.5) y 7.3 (Marcos, 12
notas que suman 87.6), en vez de aproximarse: no hace falta documentar
ninguna desviación.

Requisitos: REQ-02 (AC5, AC6), REQ-11, RN-23; Escenario A.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

#: Códigos de las 11 asignaturas verificadas de 1º curso (Anexo A.1),
#: el "1º curso completo" de design.md para Lucía. Suman exactamente 60
#: ECTS (9 asignaturas de 6 ECTS + 2 de 3 ECTS: 8804 y 8820).
CODIGOS_1_CURSO: tuple[str, ...] = (
    "8800",
    "8801",
    "8802",
    "8803",
    "8804",
    "8805",
    "8806",
    "8807",
    "8808",
    "8809",
    "8820",
)

#: Código de Estadística II (2º curso, 6 ECTS verificados), que Marcos
#: añade además del 1º curso completo (design.md: "66 créditos (1º curso
#: completo más Estadística II"); 60 + 6 = 66.
CODIGO_ESTADISTICA_II: str = "8821"

#: Códigos usados por Marcos: el mismo 1º curso completo más Estadística II.
CODIGOS_ESTUDIANTE_B: tuple[str, ...] = (*CODIGOS_1_CURSO, CODIGO_ESTADISTICA_II)

#: Fecha de matrícula/cierre de curso usada para las 23 matrículas (dato
#: ficticio del Expediente_Sintético, no verificado): fin del curso
#: académico 2022-2023, coherente con que Lucía y Marcos ya tienen 1º
#: (y, en el caso de Marcos, parte de 2º) completado y aprobado.
FECHA_MATRICULA: str = "2023-06-30"

#: Notas individuales de Lucía, una por código de :data:`CODIGOS_1_CURSO`
#: (mismo orden), elegidas para que la media aritmética simple de las 11
#: notas salga EXACTAMENTE 7.5 (82.5 / 11 = 7.5).
NOTAS_ESTUDIANTE_A: dict[str, float] = dict(
    zip(
        CODIGOS_1_CURSO,
        (7.0, 7.5, 8.0, 7.0, 8.5, 7.5, 6.5, 8.0, 7.5, 9.0, 6.0),
    )
)

#: Notas individuales de Marcos, una por código de
#: :data:`CODIGOS_ESTUDIANTE_B` (mismo orden), elegidas para que la media
#: aritmética simple de las 12 notas salga EXACTAMENTE 7.3 (87.6 / 12 = 7.3).
NOTAS_ESTUDIANTE_B: dict[str, float] = dict(
    zip(
        CODIGOS_ESTUDIANTE_B,
        (7.0, 7.5, 7.0, 8.0, 6.5, 7.5, 8.0, 7.0, 7.5, 8.5, 6.0, 7.1),
    )
)


class ErrorSeedEscenarioA(ValueError):
    """El catálogo no tiene las asignaturas verificadas que requiere el Escenario A."""


@dataclass(frozen=True)
class ResumenSeedEscenarioA:
    """Resumen de lo insertado por :func:`seed_escenario_a`."""

    total_matriculas_estudiante_a: int
    total_creditos_estudiante_a: int
    nota_media_estudiante_a: float
    total_matriculas_estudiante_b: int
    total_creditos_estudiante_b: int
    nota_media_estudiante_b: float


def _cargar_asignaturas_verificadas(
    conn: sqlite3.Connection, codigos: tuple[str, ...]
) -> dict[str, sqlite3.Row]:
    """Lee `id`/`ects` de cada `codigo` en `asignatura`, exigiendo ECTS verificados.

    El Escenario A solo usa asignaturas de 1º/2º curso con ECTS
    verificados (RN-23): si falta alguna, o si alguna no tiene
    `ects_estado='verificado'`, falla de forma explícita en vez de
    insertar una matrícula incoherente.
    """
    marcadores = ",".join("?" for _ in codigos)
    filas = conn.execute(
        f"SELECT codigo, id, ects, ects_estado FROM asignatura WHERE codigo IN ({marcadores})",
        codigos,
    ).fetchall()
    por_codigo = {fila["codigo"]: fila for fila in filas}

    faltantes = set(codigos) - set(por_codigo)
    if faltantes:
        raise ErrorSeedEscenarioA(
            "Faltan en el catálogo las asignaturas "
            f"{sorted(faltantes)}; este loader requiere que `seed_catalogo_real` "
            "(tarea 2.2) ya se haya cargado sobre la misma conexión."
        )

    no_verificadas = sorted(
        codigo for codigo, fila in por_codigo.items() if fila["ects_estado"] != "verificado"
    )
    if no_verificadas:
        raise ErrorSeedEscenarioA(
            "Las asignaturas "
            f"{no_verificadas} no tienen ECTS verificados; el Escenario A solo usa "
            "asignaturas de 1º a 3º curso con ECTS verificados (RN-23)."
        )

    return por_codigo


def _insertar_matriculas(
    conn: sqlite3.Connection,
    estudiante_id: int,
    codigos: tuple[str, ...],
    notas: dict[str, float],
    asignaturas_por_codigo: dict[str, sqlite3.Row],
) -> tuple[int, int]:
    """Inserta una matrícula `aprobada`/`coincide_catalogo` por cada código.

    Devuelve `(total_matriculas, total_creditos)`. Los créditos de cada
    fila son los ECTS reales de `asignatura` (no un valor duplicado), por
    lo que coinciden automáticamente con lo que exige el trigger
    `trg_matricula_insert_creditos_coherentes` (migración 004, RN-23).
    """
    total_creditos = 0
    for codigo in codigos:
        fila = asignaturas_por_codigo[codigo]
        ects = fila["ects"]
        conn.execute(
            """
            INSERT INTO matricula (
                estudiante_id, asignatura_id, estado, nota,
                creditos, creditos_estado, fecha
            ) VALUES (?, ?, 'aprobada', ?, ?, 'coincide_catalogo', ?)
            """,
            (estudiante_id, fila["id"], notas[codigo], ects, FECHA_MATRICULA),
        )
        total_creditos += ects
    return len(codigos), total_creditos


def _insertar_disponibilidad(
    conn: sqlite3.Connection,
    estudiante_id: int,
    *,
    horas_semanales: int,
    franja: str,
    modalidad: str,
    carga_deseada: str,
) -> None:
    conn.execute(
        """
        INSERT INTO disponibilidad (
            estudiante_id, horas_semanales, franjas_json, modalidad, carga_deseada
        ) VALUES (?, ?, ?, ?, ?)
        """,
        (estudiante_id, horas_semanales, json.dumps([franja]), modalidad, carga_deseada),
    )


def seed_escenario_a(
    conn: sqlite3.Connection, estudiante_a_id: int, estudiante_b_id: int
) -> ResumenSeedEscenarioA:
    """Carga los expedientes y la disponibilidad de Lucía y Marcos en `conn`.

    Requiere que, sobre `conn`, ya se hayan aplicado las migraciones
    001-007, `seed_catalogo_real` (2.2, que inserta las asignaturas
    8800-8809, 8820 y 8821 con ECTS verificados) y
    `seed_usuarios_sinteticos` (2.7, que inserta a Lucía y Marcos). No
    hace commit: lo decide el llamador, para que pueda formar parte de
    una transacción mayor (p. ej. el comando único de seed de la tarea
    2.6).

    Args:
        conn: conexión SQLite abierta con las migraciones y los seeds
            previos ya aplicados.
        estudiante_a_id: `id` en `usuario` de Lucía (Estudiante A), p. ej.
            `resumen_usuarios_sinteticos.ids_por_clave["estudiante_a"]`.
        estudiante_b_id: `id` en `usuario` de Marcos (Estudiante B), p. ej.
            `resumen_usuarios_sinteticos.ids_por_clave["estudiante_b"]`.

    Returns:
        Un :class:`ResumenSeedEscenarioA` con los totales insertados.

    Raises:
        ErrorSeedEscenarioA: si falta alguna de las asignaturas
            8800-8809, 8820, 8821 en el catálogo, o si alguna no tiene
            ECTS verificados.
    """
    asignaturas_a = _cargar_asignaturas_verificadas(conn, CODIGOS_1_CURSO)
    asignaturas_b = _cargar_asignaturas_verificadas(conn, CODIGOS_ESTUDIANTE_B)

    total_matriculas_a, total_creditos_a = _insertar_matriculas(
        conn, estudiante_a_id, CODIGOS_1_CURSO, NOTAS_ESTUDIANTE_A, asignaturas_a
    )
    total_matriculas_b, total_creditos_b = _insertar_matriculas(
        conn, estudiante_b_id, CODIGOS_ESTUDIANTE_B, NOTAS_ESTUDIANTE_B, asignaturas_b
    )

    _insertar_disponibilidad(
        conn,
        estudiante_a_id,
        horas_semanales=12,
        franja="tardes",
        modalidad="presencial",
        carga_deseada="alta",
    )
    _insertar_disponibilidad(
        conn,
        estudiante_b_id,
        horas_semanales=4,
        franja="fines_de_semana",
        modalidad="online",
        carga_deseada="baja",
    )

    nota_media_a = sum(NOTAS_ESTUDIANTE_A.values()) / len(NOTAS_ESTUDIANTE_A)
    nota_media_b = sum(NOTAS_ESTUDIANTE_B.values()) / len(NOTAS_ESTUDIANTE_B)

    return ResumenSeedEscenarioA(
        total_matriculas_estudiante_a=total_matriculas_a,
        total_creditos_estudiante_a=total_creditos_a,
        nota_media_estudiante_a=nota_media_a,
        total_matriculas_estudiante_b=total_matriculas_b,
        total_creditos_estudiante_b=total_creditos_b,
        nota_media_estudiante_b=nota_media_b,
    )


def main() -> None:
    """Punto de entrada manual: aplica migraciones y los seeds previos necesarios."""
    from app.db.connection import get_connection
    from app.db.migrate import run_migrations
    from app.db.seed_catalogo_real import seed_catalogo_real
    from app.db.seed_usuarios_sinteticos import seed_usuarios_sinteticos

    conn = get_connection()
    try:
        run_migrations(conn)
        seed_catalogo_real(conn)
        resumen_usuarios = seed_usuarios_sinteticos(conn)
        resumen = seed_escenario_a(
            conn,
            estudiante_a_id=resumen_usuarios.ids_por_clave["estudiante_a"],
            estudiante_b_id=resumen_usuarios.ids_por_clave["estudiante_b"],
        )
        conn.commit()
    finally:
        conn.close()

    print(
        "Escenario A cargado: Lucía "
        f"creditos={resumen.total_creditos_estudiante_a} "
        f"nota_media={resumen.nota_media_estudiante_a}; Marcos "
        f"creditos={resumen.total_creditos_estudiante_b} "
        f"nota_media={resumen.nota_media_estudiante_b}"
    )


if __name__ == "__main__":
    main()
