"""Cargador de las asignaturas que solo constan por nombre en F4 (tarea 2.4).

Inserta en una conexion SQLite (con las migraciones 001-007 y el grado de
la tarea 2.2 ya aplicados) las 20 asignaturas que `design.md` (Anexo A.1,
seccion "Solo por nombre en F4") documenta unicamente a partir de las
paginas publicas del grado (F4): 4o curso, optativas, Practicas
Academicas Externas, Proyecto Fin de Grado y Actividades Formativas
Complementarias.

El plan F1 2025-2026 no incluye 4o curso, por lo que de estas asignaturas
solo se conocen el nombre y, para 5 de ellas, el idioma (marcadas en el
Anexo A como impartidas en ingles). El resto de campos (`codigo`, `curso`,
`ects`, `tipologia`, `cuatrimestre`, `curso_atribucion`) quedan `NULL` con
su `*_estado` en `pendiente_de_verificar`: no se completan por analogia
con otros grados presentes en F1, tal como exige design.md ("Separacion
RN-23") y el criterio de finalizacion de esta tarea (REQ-29 AC5, AC6).

A diferencia de `seed_catalogo_real` (tarea 2.2), estos datos no viven en
un CSV de `seeds/catalogo_real/`: la comprobacion automatica del
verificador (tarea 2.1) reconstruye el inventario extrayendo texto de los
PDF de F1, F2 y F3, y F4 son paginas web, no PDF, por lo que no participan
de esa reconstruccion. La lista, por tanto, se mantiene aqui como la unica
fuente de verdad, transcrita literalmente del Anexo A.1.

Requisitos: REQ-29 (AC5, AC6).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from app.db.seed_catalogo_real import NOMBRE_GRADO

#: F4, Paginas del grado (design.md, Anexo A "Fuentes y metodo de
#: verificacion"): dos paginas oficiales documentan el mismo inventario
#: de nombres de asignaturas, 240 ECTS, 4 anios, presencial y castellano.
URL_F4 = (
    "https://www.ufv.es/estudiar-grado-ingenieria-inteligencia-artificial-madrid/"
    " ; https://estudiargrados.ufv.es/ingenieria-de-sistemas-de-inteligencia-artificial/"
)


@dataclass(frozen=True)
class AsignaturaSoloF4:
    """Una fila de asignatura `solo-F4`: solo nombre e idioma (quiza)."""

    nombre: str
    idioma: str | None
    idioma_estado: str


#: Con marca de ingles en el Anexo A.1 (`idioma='en'`, `idioma_estado='verificado'`).
_CON_MARCA_DE_INGLES: tuple[str, ...] = (
    "Procesamiento de Lenguaje Natural",
    "Procesamiento de Imagen y Visión Artificial",
    "Inteligencia Artificial as a Service",
    "Emprendimiento e Innovación de Empresas de Inteligencia Artificial",
    "Implantación de Sistemas de Inteligencia Artificial",
)

#: Sin marca de idioma verificada en el Anexo A.1 (`idioma_estado='pendiente_de_verificar'`).
_SIN_MARCA_DE_IDIOMA_VERIFICADA: tuple[str, ...] = (
    "Horizontes de la Ciencia y la Tecnología",
    "Prácticas Académicas Externas",
    "Proyecto Fin de Grado",
    "Optatividad I",
    "Optatividad II",
)

#: Optativas y AFC del Anexo A.1 (`idioma_estado='pendiente_de_verificar'`).
_OPTATIVAS_Y_AFC: tuple[str, ...] = (
    "Visualización de Datos y de la Información",
    "Aplicación Inteligencia Artificial a la Biotecnología y Digital Health",
    "Procesamiento Avanzado de Lenguaje Natural",
    "Computación Cuántica e Inteligencia Artificial",
    "Arquitecturas de Sistemas Masivos de Datos",
    "Aplicación de Inteligencia Artificial al Sector Financiero",
    "Procesamiento de Audio",
    "Historia de la Ciencia y la Tecnología",
    "Actividades Formativas Complementarias I",
    "Actividades Formativas Complementarias II",
)

#: Las 20 asignaturas `solo-F4` del Anexo A.1, en el orden en que aparecen.
ASIGNATURAS_SOLO_F4: tuple[AsignaturaSoloF4, ...] = tuple(
    AsignaturaSoloF4(nombre=nombre, idioma="en", idioma_estado="verificado")
    for nombre in _CON_MARCA_DE_INGLES
) + tuple(
    AsignaturaSoloF4(nombre=nombre, idioma=None, idioma_estado="pendiente_de_verificar")
    for nombre in _SIN_MARCA_DE_IDIOMA_VERIFICADA + _OPTATIVAS_Y_AFC
)


class ErrorSeedAsignaturasSoloF4(ValueError):
    """No se pudieron cargar las asignaturas solo-F4 (p. ej. falta el grado de 2.2)."""


@dataclass(frozen=True)
class ResumenSeedAsignaturasSoloF4:
    """Resumen de lo insertado por :func:`seed_asignaturas_solo_f4`."""

    fuente_f4_id: int
    total_asignaturas: int
    total_con_idioma_verificado: int


def _buscar_grado_id(conn: sqlite3.Connection, nombre_grado: str) -> int:
    fila = conn.execute("SELECT id FROM grado WHERE nombre = ?", (nombre_grado,)).fetchone()
    if fila is None:
        raise ErrorSeedAsignaturasSoloF4(
            f"No existe un grado con nombre {nombre_grado!r}. Ejecuta antes el seed de "
            "la tarea 2.2 (`seed_catalogo_real`), del que esta tarea depende."
        )
    return fila["id"]


def _insertar_fuente_f4(conn: sqlite3.Connection) -> int:
    cursor = conn.execute(
        """
        INSERT INTO fuente_catalogo (codigo_fuente, tipo, url)
        VALUES ('F4', 'pagina_grado', ?)
        """,
        (URL_F4,),
    )
    return cursor.lastrowid


def _insertar_asignaturas_solo_f4(
    conn: sqlite3.Connection,
    grado_id: int,
    fuente_f4_id: int,
    asignaturas: tuple[AsignaturaSoloF4, ...],
) -> int:
    for a in asignaturas:
        # codigo, curso, cuatrimestre, ects, tipologia y curso_atribucion se
        # dejan sin informar: sus columnas `*_estado` ya valen por defecto
        # 'pendiente_de_verificar' (migracion 002), que es lo que exige el
        # criterio de finalizacion de esta tarea.
        conn.execute(
            """
            INSERT INTO asignatura (
                grado_id, nombre, idioma, idioma_estado, fuente_id
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (grado_id, a.nombre, a.idioma, a.idioma_estado, fuente_f4_id),
        )
    return len(asignaturas)


def seed_asignaturas_solo_f4(
    conn: sqlite3.Connection, nombre_grado: str = NOMBRE_GRADO
) -> ResumenSeedAsignaturasSoloF4:
    """Carga las 20 asignaturas solo-F4 en `conn`.

    Requiere que el grado de la tarea 2.2 ya exista en `conn` (se busca por
    `nombre_grado`, no se asume ningun `id` fijo, porque puede variar segun
    el orden de ejecucion de los seeds). No hace commit: lo decide el
    llamador.

    Args:
        conn: conexion SQLite abierta con las migraciones y el grado de la
            tarea 2.2 ya aplicados.
        nombre_grado: nombre exacto del grado a buscar en la tabla `grado`.
            Por defecto, el mismo grado que carga `seed_catalogo_real`.
    """
    grado_id = _buscar_grado_id(conn, nombre_grado)
    fuente_f4_id = _insertar_fuente_f4(conn)
    total_asignaturas = _insertar_asignaturas_solo_f4(
        conn, grado_id, fuente_f4_id, ASIGNATURAS_SOLO_F4
    )
    total_con_idioma_verificado = sum(
        1 for a in ASIGNATURAS_SOLO_F4 if a.idioma_estado == "verificado"
    )

    return ResumenSeedAsignaturasSoloF4(
        fuente_f4_id=fuente_f4_id,
        total_asignaturas=total_asignaturas,
        total_con_idioma_verificado=total_con_idioma_verificado,
    )


def main() -> None:
    """Punto de entrada manual: aplica migraciones y carga ambos seeds (2.2 y 2.4)."""
    from app.db.connection import get_connection
    from app.db.migrate import run_migrations
    from app.db.seed_catalogo_real import seed_catalogo_real

    conn = get_connection()
    try:
        run_migrations(conn)
        seed_catalogo_real(conn)
        resumen = seed_asignaturas_solo_f4(conn)
        conn.commit()
    finally:
        conn.close()

    print(
        "Asignaturas solo-F4 cargadas: fuente_f4_id="
        f"{resumen.fuente_f4_id}, total={resumen.total_asignaturas}, "
        f"con_idioma_verificado={resumen.total_con_idioma_verificado}"
    )


if __name__ == "__main__":
    main()
