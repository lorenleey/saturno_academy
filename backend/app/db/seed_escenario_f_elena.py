"""Cargador del expediente del Estudiante E "Elena" (tarea 2.9, Escenario F
de `design.md`/`requirements.md`).

Inserta en una conexión SQLite (con las migraciones 001-007 y
`seed_catalogo_real` -2.2- ya aplicados, y con Elena ya insertada por
`seed_usuarios_sinteticos` -2.7-) únicamente la matrícula descrita en el
Escenario F ("Información Insuficiente", `requirements.md`,
Requirement 24) y en la tabla de personas sintéticas de `design.md`:

- **Elena (Estudiante E):** 30 créditos (design.md: "solo expediente
  (nota 7.0, 30 créditos, p. ej. 8800, 8801, 8802, 8803, 8804 y 8820;
  sin perfil)"); nota media 7.0; **sin ninguna otra fila** en
  `experiencia`, `competencia_estudiante` (ni `declarada` ni
  `inferida`), `objetivo`, `disponibilidad`, `preferencia_aprendizaje`
  ni `necesidad_funcional`.

La ausencia de esas filas es intencional y es el propio dato del
Escenario F: el sistema debe mostrar ausencia de información sin
fabricar conclusiones (REQ-24), así que este loader, a diferencia de
`seed_escenario_a`, **no** inserta disponibilidad ni ninguna otra tabla
de contexto para Elena.

Todas las matrículas quedan con `creditos_estado='coincide_catalogo'`
(RN-23): las 6 asignaturas usadas (8800-8804, 8820) son de 1º curso con
ECTS verificados por `seed_catalogo_real`, así que el trigger
`trg_matricula_insert_creditos_coherentes` (migración 004) exige
`creditos_estado='coincide_catalogo'` y `creditos = asignatura.ects`;
este loader lee el ECTS real de cada asignatura desde `asignatura` en
vez de asumirlo, siguiendo el mismo patrón que `seed_escenario_a`.

**Combinación de 30 créditos:** 8800 (Álgebra, 6), 8801 (Cálculo, 6),
8802 (Programación, 6), 8803 (Estadística I, 6), 8804 (Lógica y
Pensamiento Crítico, 3) y 8820 (Fundamentos de Inteligencia Artificial,
3); 6+6+6+6+3+3 = 30, exactamente el ejemplo de design.md.

**Notas individuales:** igual que en `seed_escenario_a`, este loader
elige notas individuales, una por asignatura, tales que su **media
aritmética simple sale EXACTAMENTE** 7.0 (6 notas que suman 42.0), en
vez de aproximarse.

Requisitos: REQ-02, REQ-24; Escenario F.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

#: Códigos de las 6 asignaturas de 1º curso (Anexo A.1) que design.md usa
#: como ejemplo del expediente de Elena. Suman exactamente 30 ECTS
#: (4 asignaturas de 6 ECTS + 2 de 3 ECTS: 8804 y 8820).
CODIGOS_ESTUDIANTE_E: tuple[str, ...] = (
    "8800",
    "8801",
    "8802",
    "8803",
    "8804",
    "8820",
)

#: Fecha de matrícula/cierre de curso usada para las 6 matrículas (dato
#: ficticio del Expediente_Sintético, no verificado), igual que en
#: `seed_escenario_a`: fin del curso académico 2022-2023.
FECHA_MATRICULA: str = "2023-06-30"

#: Notas individuales de Elena, una por código de
#: :data:`CODIGOS_ESTUDIANTE_E` (mismo orden), elegidas para que la media
#: aritmética simple de las 6 notas salga EXACTAMENTE 7.0 (42.0 / 6 = 7.0).
NOTAS_ESTUDIANTE_E: dict[str, float] = dict(
    zip(
        CODIGOS_ESTUDIANTE_E,
        (6.5, 7.0, 7.5, 8.0, 6.5, 6.5),
    )
)


class ErrorSeedEscenarioFElena(ValueError):
    """El catálogo no tiene las asignaturas verificadas que requiere el Escenario F."""


@dataclass(frozen=True)
class ResumenSeedEscenarioFElena:
    """Resumen de lo insertado por :func:`seed_escenario_f_elena`."""

    total_matriculas_estudiante_e: int
    total_creditos_estudiante_e: int
    nota_media_estudiante_e: float


def _cargar_asignaturas_verificadas(
    conn: sqlite3.Connection, codigos: tuple[str, ...]
) -> dict[str, sqlite3.Row]:
    """Lee `id`/`ects` de cada `codigo` en `asignatura`, exigiendo ECTS verificados.

    El Escenario F solo usa asignaturas de 1º curso con ECTS verificados
    (RN-23): si falta alguna, o si alguna no tiene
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
        raise ErrorSeedEscenarioFElena(
            "Faltan en el catálogo las asignaturas "
            f"{sorted(faltantes)}; este loader requiere que `seed_catalogo_real` "
            "(tarea 2.2) ya se haya cargado sobre la misma conexión."
        )

    no_verificadas = sorted(
        codigo for codigo, fila in por_codigo.items() if fila["ects_estado"] != "verificado"
    )
    if no_verificadas:
        raise ErrorSeedEscenarioFElena(
            "Las asignaturas "
            f"{no_verificadas} no tienen ECTS verificados; el Escenario F solo usa "
            "asignaturas de 1º curso con ECTS verificados (RN-23)."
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


def seed_escenario_f_elena(
    conn: sqlite3.Connection, estudiante_e_id: int
) -> ResumenSeedEscenarioFElena:
    """Carga el expediente de Elena en `conn`.

    Requiere que, sobre `conn`, ya se hayan aplicado las migraciones
    001-007, `seed_catalogo_real` (2.2, que inserta las asignaturas
    8800-8804 y 8820 con ECTS verificados) y `seed_usuarios_sinteticos`
    (2.7, que inserta a Elena). No hace commit: lo decide el llamador,
    para que pueda formar parte de una transacción mayor (p. ej. el
    comando único de seed de la tarea 2.6).

    A propósito, esta función **no** inserta ninguna fila en
    `experiencia`, `competencia_estudiante`, `objetivo`, `disponibilidad`,
    `preferencia_aprendizaje` ni `necesidad_funcional`: el Escenario F
    exige que esa ausencia sea el dato real del expediente de Elena, no
    un descuido del loader.

    Args:
        conn: conexión SQLite abierta con las migraciones y los seeds
            previos ya aplicados.
        estudiante_e_id: `id` en `usuario` de Elena (Estudiante E), p. ej.
            `resumen_usuarios_sinteticos.ids_por_clave["estudiante_e"]`.

    Returns:
        Un :class:`ResumenSeedEscenarioFElena` con los totales insertados.

    Raises:
        ErrorSeedEscenarioFElena: si falta alguna de las asignaturas
            8800-8804, 8820 en el catálogo, o si alguna no tiene ECTS
            verificados.
    """
    asignaturas_e = _cargar_asignaturas_verificadas(conn, CODIGOS_ESTUDIANTE_E)

    total_matriculas_e, total_creditos_e = _insertar_matriculas(
        conn, estudiante_e_id, CODIGOS_ESTUDIANTE_E, NOTAS_ESTUDIANTE_E, asignaturas_e
    )

    nota_media_e = sum(NOTAS_ESTUDIANTE_E.values()) / len(NOTAS_ESTUDIANTE_E)

    return ResumenSeedEscenarioFElena(
        total_matriculas_estudiante_e=total_matriculas_e,
        total_creditos_estudiante_e=total_creditos_e,
        nota_media_estudiante_e=nota_media_e,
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
        resumen = seed_escenario_f_elena(
            conn,
            estudiante_e_id=resumen_usuarios.ids_por_clave["estudiante_e"],
        )
        conn.commit()
    finally:
        conn.close()

    print(
        "Escenario F cargado: Elena "
        f"creditos={resumen.total_creditos_estudiante_e} "
        f"nota_media={resumen.nota_media_estudiante_e}"
    )


if __name__ == "__main__":
    main()
