"""Escrituras de experiencias, evidencias de experiencia y competencias declaradas.

No hace commit: lo decide el servicio, para que cada operacion sea atomica.
"""

from __future__ import annotations

import sqlite3

from app.repositories.base import execute, fetch_all, fetch_one, fetch_value, placeholders


def temas_permitidos(conn: sqlite3.Connection) -> set[str]:
    """Temas de lista cerrada: los que usan las reglas de inferencia activas."""
    filas = fetch_all(
        conn,
        "SELECT DISTINCT json_extract(criterio_json, '$.tema') AS tema FROM regla_inferencia WHERE activa = 1",
    )
    return {f["tema"] for f in filas if f["tema"]}


def insert_experiencia(conn, estudiante_id: int, datos: dict, ahora: str) -> int:
    cur = execute(
        conn,
        "INSERT INTO experiencia (estudiante_id, tipo, titulo, descripcion, fecha_inicio, fecha_fin, creado_en) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            estudiante_id,
            datos["tipo"],
            datos["titulo"],
            datos["descripcion"],
            datos["fecha_inicio"],
            datos["fecha_fin"],
            ahora,
        ),
    )
    return cur.lastrowid


def update_experiencia(conn, experiencia_id: int, datos: dict, ahora: str) -> None:
    execute(
        conn,
        "UPDATE experiencia SET tipo = ?, titulo = ?, descripcion = ?, fecha_inicio = ?, fecha_fin = ?, "
        "modificado_en = ? WHERE id = ?",
        (
            datos["tipo"],
            datos["titulo"],
            datos["descripcion"],
            datos["fecha_inicio"],
            datos["fecha_fin"],
            ahora,
            experiencia_id,
        ),
    )


def touch_experiencia(conn, experiencia_id: int, ahora: str) -> None:
    execute(conn, "UPDATE experiencia SET modificado_en = ? WHERE id = ?", (ahora, experiencia_id))


def set_estado_verificacion(conn, experiencia_id: int, estado: str) -> None:
    execute(conn, "UPDATE experiencia SET estado_verificacion = ? WHERE id = ?", (estado, experiencia_id))


def replace_temas(conn, experiencia_id: int, temas: list[str]) -> None:
    execute(conn, "DELETE FROM experiencia_tema WHERE experiencia_id = ?", (experiencia_id,))
    for tema in temas:
        execute(conn, "INSERT INTO experiencia_tema (experiencia_id, tema) VALUES (?, ?)", (experiencia_id, tema))


def insert_evidencia_experiencia(conn, estudiante_id: int, experiencia_id: int, datos: dict, ahora: str) -> int:
    cur = execute(
        conn,
        "INSERT INTO evidencia (estudiante_id, tipo_evidencia, titulo, fecha, archivo_ref, experiencia_id, creado_en) "
        "VALUES (?, 'de_experiencia', ?, ?, ?, ?, ?)",
        (estudiante_id, datos["titulo"], datos["fecha"], datos["archivo_ref"], experiencia_id, ahora),
    )
    return cur.lastrowid


def get_evidencia_experiencia(conn, estudiante_id: int, experiencia_id: int, evidencia_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT id, titulo, fecha, archivo_ref, creado_en FROM evidencia "
        "WHERE id = ? AND experiencia_id = ? AND estudiante_id = ? AND tipo_evidencia = 'de_experiencia'",
        (evidencia_id, experiencia_id, estudiante_id),
    )


def count_evidencias_experiencia(conn, experiencia_id: int) -> int:
    return fetch_value(
        conn,
        "SELECT COUNT(*) FROM evidencia WHERE experiencia_id = ? AND tipo_evidencia = 'de_experiencia'",
        (experiencia_id,),
        default=0,
    )


def delete_evidencia(conn, evidencia_id: int) -> None:
    # Una evidencia eliminada deja de sustentar inferencias.
    execute(
        conn,
        "DELETE FROM inferencia_evidencia WHERE tipo_fuente = 'evidencia_experiencia' AND fuente_id = ?",
        (evidencia_id,),
    )
    execute(conn, "DELETE FROM evidencia WHERE id = ?", (evidencia_id,))


def delete_experiencia(conn, experiencia_id: int) -> None:
    ids = [
        f["id"]
        for f in fetch_all(
            conn,
            "SELECT id FROM evidencia WHERE experiencia_id = ? AND tipo_evidencia = 'de_experiencia'",
            (experiencia_id,),
        )
    ]
    if ids:
        execute_many_in(
            conn,
            "DELETE FROM inferencia_evidencia WHERE tipo_fuente = 'evidencia_experiencia' AND fuente_id IN ({})",
            ids,
        )
    execute(
        conn,
        "DELETE FROM inferencia_evidencia WHERE tipo_fuente = 'experiencia' AND fuente_id = ?",
        (experiencia_id,),
    )
    execute(conn, "DELETE FROM evidencia WHERE experiencia_id = ?", (experiencia_id,))
    execute(conn, "DELETE FROM experiencia_tema WHERE experiencia_id = ?", (experiencia_id,))
    execute(conn, "DELETE FROM experiencia WHERE id = ?", (experiencia_id,))


def execute_many_in(conn, sql_plantilla: str, valores: list[int]) -> None:
    """Ejecuta ``sql_plantilla`` con ``{}`` sustituido SOLO por una lista de ``?``."""
    execute(conn, sql_plantilla.format(placeholders(len(valores))), valores)


def purge_inferidas_sin_soporte(conn, estudiante_id: int) -> None:
    """Elimina inferidas que se quedaron sin evidencia sustentante.

    Una inferida sin filas en ``inferencia_evidencia`` no es valida (design.md).
    El recalculo completo de score y explicacion pertenece al motor (Bloque 4).
    """
    ids = [
        f["id"]
        for f in fetch_all(
            conn,
            "SELECT ce.id FROM competencia_estudiante ce WHERE ce.estudiante_id = ? AND ce.origen = 'inferida' "
            "AND NOT EXISTS (SELECT 1 FROM inferencia_evidencia ie WHERE ie.competencia_estudiante_id = ce.id)",
            (estudiante_id,),
        )
    ]
    if not ids:
        return
    execute_many_in(conn, "DELETE FROM inferencia_evento WHERE competencia_estudiante_id IN ({})", ids)
    execute_many_in(conn, "DELETE FROM competencia_estudiante WHERE id IN ({})", ids)


# ----------------------------------------------------------------- trazabilidad minima


def registrar_modificacion(conn, categoria: str, usuario_id: int, ahora: str) -> None:
    """Solo fecha, categoria y usuario; sin contenido (REQ-08 AC1)."""
    execute(
        conn,
        "INSERT INTO registro_modificacion (fecha, categoria, usuario_id) VALUES (?, ?, ?)",
        (ahora, categoria, usuario_id),
    )


def registrar_eliminacion(conn, categoria: str, usuario_id: int, ahora: str) -> None:
    """Sin contenido ni referencia a la entidad (REQ-08 AC4, RN-12)."""
    execute(
        conn,
        "INSERT INTO registro_eliminacion (fecha, categoria, usuario_id) VALUES (?, ?, ?)",
        (ahora, categoria, usuario_id),
    )


# ----------------------------------------------------------------- competencias declaradas


def get_competencia(conn, competencia_id: int) -> sqlite3.Row | None:
    return fetch_one(conn, "SELECT id, codigo, nombre FROM competencia WHERE id = ?", (competencia_id,))


def get_declarada(conn, estudiante_id: int, declarada_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT ce.id, ce.competencia_id, c.codigo AS competencia_codigo, c.nombre AS competencia_nombre, "
        "ce.nivel, ce.fecha_origen, ce.modificado_en FROM competencia_estudiante ce "
        "JOIN competencia c ON c.id = ce.competencia_id "
        "WHERE ce.id = ? AND ce.estudiante_id = ? AND ce.origen = 'declarada'",
        (declarada_id, estudiante_id),
    )


def existe_declarada(conn, estudiante_id: int, competencia_id: int) -> bool:
    return (
        fetch_value(
            conn,
            "SELECT 1 FROM competencia_estudiante WHERE estudiante_id = ? AND competencia_id = ? "
            "AND origen = 'declarada'",
            (estudiante_id, competencia_id),
        )
        is not None
    )


def insert_declarada(conn, estudiante_id: int, competencia_id: int, nivel: str | None, ahora: str) -> int:
    cur = execute(
        conn,
        "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen, nivel, fecha_origen) "
        "VALUES (?, ?, 'declarada', ?, ?)",
        (estudiante_id, competencia_id, nivel, ahora),
    )
    return cur.lastrowid


def update_declarada(conn, declarada_id: int, nivel: str | None, ahora: str) -> None:
    execute(
        conn,
        "UPDATE competencia_estudiante SET nivel = ?, modificado_en = ? WHERE id = ?",
        (nivel, ahora, declarada_id),
    )


def delete_declarada(conn, declarada_id: int) -> None:
    execute(conn, "DELETE FROM conflicto_competencia WHERE declarada_id = ?", (declarada_id,))
    execute(conn, "DELETE FROM competencia_estudiante WHERE id = ?", (declarada_id,))
