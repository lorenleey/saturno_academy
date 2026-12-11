"""Cargador de los perfiles de los Estudiantes D "Daniel" y F "Pablo"
(tarea 2.11, Escenarios C y G de `design.md`/`requirements.md`).

Inserta en una conexión SQLite (con las migraciones 001-007,
`seed_taxonomia_prototipo` -2.5- y `seed_usuarios_sinteticos` -2.7- ya
aplicados, y con Daniel/Pablo ya insertados por este último) el ESTADO
resultante de una inferencia, como si el motor de inferencia (Bloque 4,
todavía no implementado en esta tarea) ya hubiera actuado sobre una
experiencia de cada estudiante. Es decir: este loader no ejecuta ningún
cálculo, siembra directamente las filas que el motor produciría.

- **Daniel (Estudiante D, Escenario C - "Inferencia Incorrecta"):**
  una experiencia de tipo `proyecto` ("Coordinación de un proyecto
  universitario", tema `gestion_de_proyectos`) sustenta una
  `competencia_estudiante` **inferida**, `estado_inferencia='pendiente'`,
  `grado_confianza='bajo'` (una única evidencia, RN-05: "una competencia
  con una única evidencia nunca supera medio") para la competencia
  `Gestión_de_proyectos` de la taxonomía del prototipo. La fila
  correspondiente en `inferencia_evidencia` referencia la regla
  `R-PROY-01` (`regla_inferencia.criterio_json` con
  `regla_codigo='R-PROY-01'`, tarea 2.5: `fuente_tipo='experiencia'`,
  criterio `tema=gestion_de_proyectos`, peso 1), con `puntos=1` (design.md,
  "Puntuación por evidencia sustentante": experiencia declarada con tema
  relacionado -> 1 punto). El Escenario C (`requirements.md`) describe
  el paso siguiente, en el que Daniel **rechaza** esta inferencia; esta
  tarea solo siembra el estado `pendiente` previo al rechazo (la acción
  de confirmar/rechazar es una funcionalidad de servicio del Bloque 3,
  no de un seed).

- **Pablo (Estudiante F, Escenario G - "Evolución de Competencia con
  Nuevas Evidencias"):** una experiencia **declarada** de tipo
  `proyecto` con título EXACTO "Proyecto web personal" y tema
  `desarrollo_web` (`experiencia_tema`) sustenta una
  `competencia_estudiante` **inferida**, `estado_inferencia='pendiente'`,
  `grado_confianza='bajo'` para `Desarrollo_Web`, con la fila
  correspondiente en `inferencia_evidencia` referenciando `R-WEB-01`
  (`fuente_tipo='experiencia'`, criterio `tema=desarrollo_web`, peso 1)
  y `puntos=1`. La `explicacion` es el texto EXACTO del ejemplo
  trabajado del Escenario G en `design.md` (sección "Motor de inferencia
  determinista y explicable"): "Inferida porque declaraste un proyecto
  web personal. Confianza bajo: 1 evidencia, 0 verificadas." Este es el
  estado inicial del Escenario G; el paso posterior (el estudiante añade
  una experiencia verificada y el motor recalcula a `medio`) pertenece al
  motor de inferencia real (Bloque 4), no a este seed.

En ambos casos, `score=1` (1 punto, por debajo del umbral de "medio", que
exige 3-4 puntos) y `regla_version=1` (versión 1 de la regla, la única
que existe en `seeds/prototipo/taxonomia.yaml` por ahora).

Requisitos: REQ-06, REQ-07; Escenarios C, G.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

#: Código de la competencia de la taxonomía del prototipo que Daniel
#: tiene inferida (Escenario C).
CODIGO_COMPETENCIA_DANIEL: str = "Gestión_de_proyectos"

#: Código de la etiqueta legible (`criterio_json.regla_codigo`) de la
#: regla que sustenta la inferencia de Daniel (tarea 2.5,
#: `seeds/prototipo/taxonomia.yaml`).
CODIGO_REGLA_DANIEL: str = "R-PROY-01"

#: Experiencia de Daniel que sustenta la inferencia (Escenario C).
EXPERIENCIA_DANIEL: dict = {
    "tipo": "proyecto",
    "titulo": "Coordinación de un proyecto universitario",
    "descripcion": (
        "Coordinación de un equipo de compañeros para planificar y entregar "
        "un proyecto académico por fases."
    ),
    "fecha_inicio": "2023-10-01",
    "fecha_fin": "2024-01-31",
}

#: Tema de lista cerrada (`experiencia_tema`) que empareja la experiencia
#: de Daniel con la regla `R-PROY-01` (criterio `tema=gestion_de_proyectos`).
TEMA_EXPERIENCIA_DANIEL: str = "gestion_de_proyectos"

#: Explicación de la inferencia de Daniel. design.md solo fija el texto
#: EXACTO del ejemplo trabajado para el Escenario G (Pablo); para Daniel
#: se usa la misma plantilla ("Inferida porque declaraste ...") con un
#: texto razonable coherente con su experiencia, siguiendo la plantilla
#: de design.md ("Inferida porque {evidencias}. Confianza {grado}: {n}
#: evidencias, de ellas {k} verificadas.").
EXPLICACION_DANIEL: str = (
    "Inferida porque declaraste una experiencia de coordinación de un "
    "proyecto universitario. Confianza bajo: 1 evidencia, 0 verificadas."
)

#: Código de la competencia de la taxonomía del prototipo que Pablo tiene
#: inferida (Escenario G).
CODIGO_COMPETENCIA_PABLO: str = "Desarrollo_Web"

#: Código de la etiqueta legible (`criterio_json.regla_codigo`) de la
#: regla que sustenta la inferencia de Pablo (tarea 2.5,
#: `seeds/prototipo/taxonomia.yaml`).
CODIGO_REGLA_PABLO: str = "R-WEB-01"

#: Título EXACTO exigido por el Escenario G (`requirements.md`,
#: `design.md`) para la experiencia declarada de Pablo.
TITULO_EXPERIENCIA_PABLO: str = "Proyecto web personal"

#: Experiencia DECLARADA de Pablo que sustenta la inferencia (Escenario G).
EXPERIENCIA_PABLO: dict = {
    "tipo": "proyecto",
    "titulo": TITULO_EXPERIENCIA_PABLO,
    "descripcion": "Proyecto personal de desarrollo de un sitio web propio.",
    "fecha_inicio": "2024-02-01",
    "fecha_fin": "2024-05-31",
}

#: Tema de lista cerrada (`experiencia_tema`) que empareja la experiencia
#: de Pablo con la regla `R-WEB-01` (criterio `tema=desarrollo_web`).
TEMA_EXPERIENCIA_PABLO: str = "desarrollo_web"

#: Explicación EXACTA del ejemplo trabajado del Escenario G en
#: `design.md` (sección "Motor de inferencia determinista y explicable",
#: estado inicial, antes del recálculo con la experiencia verificada).
EXPLICACION_PABLO: str = (
    "Inferida porque declaraste un proyecto web personal. "
    "Confianza bajo: 1 evidencia, 0 verificadas."
)


class ErrorSeedEscenarioCG(ValueError):
    """Falta en la BD una competencia o regla que requieren los Escenarios C/G."""


@dataclass(frozen=True)
class ResumenSeedEscenarioCG:
    """Resumen de lo insertado por :func:`seed_escenario_cg`."""

    daniel_experiencia_id: int
    daniel_competencia_estudiante_id: int
    daniel_grado_confianza: str
    pablo_experiencia_id: int
    pablo_competencia_estudiante_id: int
    pablo_grado_confianza: str


def _cargar_id_competencia(conn: sqlite3.Connection, codigo: str) -> int:
    """Lee el `id` de una competencia de la taxonomía del prototipo por `codigo`.

    Exige que ya exista (`seed_taxonomia_prototipo`, tarea 2.5): falla de
    forma explícita en vez de insertar una inferencia sobre una
    competencia inexistente.
    """
    fila = conn.execute(
        "SELECT id FROM competencia WHERE codigo = ?", (codigo,)
    ).fetchone()
    if fila is None:
        raise ErrorSeedEscenarioCG(
            f"Falta en la taxonomía del prototipo la competencia {codigo!r}; "
            "este loader requiere que `seed_taxonomia_prototipo` (tarea 2.5) "
            "ya se haya cargado sobre la misma conexión."
        )
    return fila["id"]


def _cargar_id_regla_por_codigo(conn: sqlite3.Connection, codigo_regla: str) -> int:
    """Lee el `id` de una regla de inferencia por su `regla_codigo` legible.

    `regla_inferencia` no tiene columna `codigo` propia (migración 003);
    la etiqueta legible (p. ej. `R-PROY-01`, `R-WEB-01`) vive dentro de
    `criterio_json` bajo la clave `regla_codigo`
    (`seed_taxonomia_prototipo`, tarea 2.5). Exige que ya exista: falla de
    forma explícita en vez de insertar `inferencia_evidencia` con un
    `regla_id` inventado.
    """
    fila = conn.execute(
        """
        SELECT id FROM regla_inferencia
        WHERE json_extract(criterio_json, '$.regla_codigo') = ?
        """,
        (codigo_regla,),
    ).fetchone()
    if fila is None:
        raise ErrorSeedEscenarioCG(
            f"Falta en `regla_inferencia` la regla {codigo_regla!r}; este loader "
            "requiere que `seed_taxonomia_prototipo` (tarea 2.5) ya se haya "
            "cargado sobre la misma conexión."
        )
    return fila["id"]


def _insertar_experiencia(
    conn: sqlite3.Connection, estudiante_id: int, experiencia: dict, tema: str
) -> int:
    """Inserta la experiencia y su `experiencia_tema`. Devuelve el `id` insertado."""
    cursor = conn.execute(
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
    experiencia_id = cursor.lastrowid

    conn.execute(
        "INSERT INTO experiencia_tema (experiencia_id, tema) VALUES (?, ?)",
        (experiencia_id, tema),
    )

    return experiencia_id


def _insertar_competencia_inferida_pendiente(
    conn: sqlite3.Connection,
    *,
    estudiante_id: int,
    competencia_id: int,
    explicacion: str,
) -> int:
    """Inserta la `competencia_estudiante` inferida/pendiente/bajo con score=1.

    Devuelve el `id` de la fila insertada.
    """
    cursor = conn.execute(
        """
        INSERT INTO competencia_estudiante (
            estudiante_id, competencia_id, origen,
            estado_inferencia, grado_confianza, score, explicacion, regla_version
        ) VALUES (?, ?, 'inferida', 'pendiente', 'bajo', 1, ?, 1)
        """,
        (estudiante_id, competencia_id, explicacion),
    )
    return cursor.lastrowid


def _insertar_inferencia_evidencia(
    conn: sqlite3.Connection,
    *,
    competencia_estudiante_id: int,
    experiencia_id: int,
    regla_id: int,
) -> None:
    conn.execute(
        """
        INSERT INTO inferencia_evidencia (
            competencia_estudiante_id, tipo_fuente, fuente_id, regla_id, puntos
        ) VALUES (?, 'experiencia', ?, ?, 1)
        """,
        (competencia_estudiante_id, experiencia_id, regla_id),
    )


def seed_escenario_cg(
    conn: sqlite3.Connection, estudiante_d_id: int, estudiante_f_id: int
) -> ResumenSeedEscenarioCG:
    """Carga los perfiles de Daniel (Escenario C) y Pablo (Escenario G) en `conn`.

    Requiere que, sobre `conn`, ya se hayan aplicado las migraciones
    001-007, `seed_taxonomia_prototipo` (2.5, que inserta las
    competencias `Gestión_de_proyectos`/`Desarrollo_Web` y las reglas
    `R-PROY-01`/`R-WEB-01`) y `seed_usuarios_sinteticos` (2.7, que
    inserta a Daniel y Pablo). No hace commit: lo decide el llamador,
    para que pueda formar parte de una transacción mayor (p. ej. el
    comando único de seed de la tarea 2.6).

    Args:
        conn: conexión SQLite abierta con las migraciones y los seeds
            previos ya aplicados.
        estudiante_d_id: `id` en `usuario` de Daniel (Estudiante D), p.
            ej. `resumen_usuarios_sinteticos.ids_por_clave["estudiante_d"]`.
        estudiante_f_id: `id` en `usuario` de Pablo (Estudiante F), p.
            ej. `resumen_usuarios_sinteticos.ids_por_clave["estudiante_f"]`.

    Returns:
        Un :class:`ResumenSeedEscenarioCG` con los ids insertados.

    Raises:
        ErrorSeedEscenarioCG: si falta alguna de las competencias
            `Gestión_de_proyectos`/`Desarrollo_Web` o alguna de las
            reglas `R-PROY-01`/`R-WEB-01` en la taxonomía del prototipo.
    """
    competencia_id_daniel = _cargar_id_competencia(conn, CODIGO_COMPETENCIA_DANIEL)
    regla_id_daniel = _cargar_id_regla_por_codigo(conn, CODIGO_REGLA_DANIEL)
    competencia_id_pablo = _cargar_id_competencia(conn, CODIGO_COMPETENCIA_PABLO)
    regla_id_pablo = _cargar_id_regla_por_codigo(conn, CODIGO_REGLA_PABLO)

    experiencia_id_daniel = _insertar_experiencia(
        conn, estudiante_d_id, EXPERIENCIA_DANIEL, TEMA_EXPERIENCIA_DANIEL
    )
    competencia_estudiante_id_daniel = _insertar_competencia_inferida_pendiente(
        conn,
        estudiante_id=estudiante_d_id,
        competencia_id=competencia_id_daniel,
        explicacion=EXPLICACION_DANIEL,
    )
    _insertar_inferencia_evidencia(
        conn,
        competencia_estudiante_id=competencia_estudiante_id_daniel,
        experiencia_id=experiencia_id_daniel,
        regla_id=regla_id_daniel,
    )

    experiencia_id_pablo = _insertar_experiencia(
        conn, estudiante_f_id, EXPERIENCIA_PABLO, TEMA_EXPERIENCIA_PABLO
    )
    competencia_estudiante_id_pablo = _insertar_competencia_inferida_pendiente(
        conn,
        estudiante_id=estudiante_f_id,
        competencia_id=competencia_id_pablo,
        explicacion=EXPLICACION_PABLO,
    )
    _insertar_inferencia_evidencia(
        conn,
        competencia_estudiante_id=competencia_estudiante_id_pablo,
        experiencia_id=experiencia_id_pablo,
        regla_id=regla_id_pablo,
    )

    return ResumenSeedEscenarioCG(
        daniel_experiencia_id=experiencia_id_daniel,
        daniel_competencia_estudiante_id=competencia_estudiante_id_daniel,
        daniel_grado_confianza="bajo",
        pablo_experiencia_id=experiencia_id_pablo,
        pablo_competencia_estudiante_id=competencia_estudiante_id_pablo,
        pablo_grado_confianza="bajo",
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
        resumen = seed_escenario_cg(
            conn,
            estudiante_d_id=resumen_usuarios.ids_por_clave["estudiante_d"],
            estudiante_f_id=resumen_usuarios.ids_por_clave["estudiante_f"],
        )
        conn.commit()
    finally:
        conn.close()

    print(
        "Escenarios C/G cargados: Daniel "
        f"competencia_estudiante_id={resumen.daniel_competencia_estudiante_id} "
        f"grado_confianza={resumen.daniel_grado_confianza}; Pablo "
        f"competencia_estudiante_id={resumen.pablo_competencia_estudiante_id} "
        f"grado_confianza={resumen.pablo_grado_confianza}"
    )


if __name__ == "__main__":
    main()
