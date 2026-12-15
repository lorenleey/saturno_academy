"""Acceso a datos del motor de inferencia (SQL parametrizado).

Las consultas de HECHOS leen unicamente matriculas aprobadas, experiencias (con
sus temas) y evidencias de experiencia. No tocan intereses, disponibilidad,
preferencias de aprendizaje ni necesidades funcionales (REQ-25, RN-11).
"""

from __future__ import annotations

import sqlite3

from app.repositories.base import execute, fetch_all, fetch_one, placeholders


# ------------------------------------------------------------------ hechos


def hechos_asignaturas_aprobadas(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT a.id, a.codigo, a.nombre, m.nota, m.fecha FROM matricula m "
        "JOIN asignatura a ON a.id = m.asignatura_id "
        "WHERE m.estudiante_id = ? AND m.estado = 'aprobada' ORDER BY a.id",
        (estudiante_id,),
    )


def hechos_experiencias(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT id, tipo, titulo, estado_verificacion, COALESCE(fecha_inicio, creado_en) AS fecha "
        "FROM experiencia WHERE estudiante_id = ? ORDER BY id",
        (estudiante_id,),
    )


def temas_de(conn: sqlite3.Connection, experiencia_ids: list[int]) -> dict[int, list[str]]:
    if not experiencia_ids:
        return {}
    filas = fetch_all(
        conn,
        f"SELECT experiencia_id, tema FROM experiencia_tema WHERE experiencia_id IN ({placeholders(len(experiencia_ids))}) "
        "ORDER BY tema",
        experiencia_ids,
    )
    salida: dict[int, list[str]] = {i: [] for i in experiencia_ids}
    for f in filas:
        salida[f["experiencia_id"]].append(f["tema"])
    return salida


def hechos_evidencias_experiencia(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT id, experiencia_id, titulo, fecha FROM evidencia "
        "WHERE estudiante_id = ? AND tipo_evidencia = 'de_experiencia' ORDER BY id",
        (estudiante_id,),
    )


def reglas_activas(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT id, version, fuente_tipo, criterio_json, competencia_id, peso, activa "
        "FROM regla_inferencia WHERE activa = 1 ORDER BY id",
    )


# ------------------------------------------------------------------ inferidas


def list_inferidas(conn: sqlite3.Connection, estudiante_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT id, competencia_id, estado_inferencia, grado_confianza, score, explicacion, "
        "regla_version, nuevas_evidencias, modificado_en FROM competencia_estudiante "
        "WHERE estudiante_id = ? AND origen = 'inferida' ORDER BY competencia_id",
        (estudiante_id,),
    )


def get_inferida(conn: sqlite3.Connection, estudiante_id: int, inferida_id: int) -> sqlite3.Row | None:
    return fetch_one(
        conn,
        "SELECT id, competencia_id, estado_inferencia, grado_confianza, score, explicacion, "
        "regla_version, nuevas_evidencias, modificado_en FROM competencia_estudiante "
        "WHERE id = ? AND estudiante_id = ? AND origen = 'inferida'",
        (inferida_id, estudiante_id),
    )


def evidencias_sustentantes(conn: sqlite3.Connection, inferida_id: int) -> list[sqlite3.Row]:
    return fetch_all(
        conn,
        "SELECT tipo_fuente, fuente_id, regla_id, puntos, revisada FROM inferencia_evidencia "
        "WHERE competencia_estudiante_id = ?",
        (inferida_id,),
    )


def insert_inferida(conn: sqlite3.Connection, estudiante_id: int, c, ahora: str) -> int:
    cur = execute(
        conn,
        "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen, estado_inferencia, "
        "grado_confianza, score, explicacion, regla_version, nuevas_evidencias, fecha_origen) "
        "VALUES (?, ?, 'inferida', ?, ?, ?, ?, ?, ?, ?)",
        (
            estudiante_id, c.competencia_id, c.estado_inferencia, c.grado_confianza, c.score,
            c.explicacion, c.regla_version, int(c.nuevas_evidencias), ahora,
        ),
    )
    return cur.lastrowid


def update_inferida(conn: sqlite3.Connection, inferida_id: int, c, ahora: str) -> None:
    execute(
        conn,
        "UPDATE competencia_estudiante SET estado_inferencia = ?, grado_confianza = ?, score = ?, "
        "explicacion = ?, regla_version = ?, nuevas_evidencias = ?, modificado_en = ? WHERE id = ?",
        (
            c.estado_inferencia, c.grado_confianza, c.score, c.explicacion, c.regla_version,
            int(c.nuevas_evidencias), ahora, inferida_id,
        ),
    )


def insert_evidencia_sustentante(conn: sqlite3.Connection, inferida_id: int, e, ahora: str) -> None:
    execute(
        conn,
        "INSERT INTO inferencia_evidencia (competencia_estudiante_id, tipo_fuente, fuente_id, regla_id, "
        "puntos, incorporada_en, revisada) VALUES (?, ?, ?, ?, ?, ?, 0)",
        (inferida_id, e.tipo_fuente, e.fuente_id, e.regla_id, e.puntos, ahora),
    )


def update_evidencia_sustentante(conn: sqlite3.Connection, inferida_id: int, e, ahora: str, mejorada: bool) -> None:
    if mejorada:
        execute(
            conn,
            "UPDATE inferencia_evidencia SET regla_id = ?, puntos = ?, incorporada_en = ?, revisada = 0 "
            "WHERE competencia_estudiante_id = ? AND tipo_fuente = ? AND fuente_id = ?",
            (e.regla_id, e.puntos, ahora, inferida_id, e.tipo_fuente, e.fuente_id),
        )
    else:
        execute(
            conn,
            "UPDATE inferencia_evidencia SET regla_id = ?, puntos = ? "
            "WHERE competencia_estudiante_id = ? AND tipo_fuente = ? AND fuente_id = ?",
            (e.regla_id, e.puntos, inferida_id, e.tipo_fuente, e.fuente_id),
        )


def delete_evidencia_sustentante(conn: sqlite3.Connection, inferida_id: int, tipo_fuente: str, fuente_id: int) -> None:
    execute(
        conn,
        "DELETE FROM inferencia_evidencia WHERE competencia_estudiante_id = ? AND tipo_fuente = ? AND fuente_id = ?",
        (inferida_id, tipo_fuente, fuente_id),
    )


def marcar_evidencias_revisadas(conn: sqlite3.Connection, inferida_id: int) -> None:
    execute(conn, "UPDATE inferencia_evidencia SET revisada = 1 WHERE competencia_estudiante_id = ?", (inferida_id,))


def delete_inferida(conn: sqlite3.Connection, inferida_id: int) -> None:
    """Elimina una inferida y sus evidencias sustentantes (olvido, REQ-06 AC4).

    Los eventos de confirmacion/rechazo se CONSERVAN desvinculados: solo quedan
    ``id``, ``accion``, ``fecha`` y ``usuario_id`` (REQ-07 AC4), sin referencia a la
    competencia. No se guarda ninguna copia de evidencias, explicacion ni puntos.
    """
    execute(conn, "DELETE FROM inferencia_evidencia WHERE competencia_estudiante_id = ?", (inferida_id,))
    # Se desvincula de forma explicita (ademas de ON DELETE SET NULL) para no depender del PRAGMA.
    execute(
        conn,
        "UPDATE inferencia_evento SET competencia_estudiante_id = NULL WHERE competencia_estudiante_id = ?",
        (inferida_id,),
    )
    execute(conn, "DELETE FROM competencia_estudiante WHERE id = ?", (inferida_id,))


def set_estado(conn: sqlite3.Connection, inferida_id: int, estado: str, ahora: str) -> None:
    """Confirmar o rechazar: fija el estado y da por revisadas las evidencias nuevas."""
    execute(
        conn,
        "UPDATE competencia_estudiante SET estado_inferencia = ?, nuevas_evidencias = 0, modificado_en = ? WHERE id = ?",
        (estado, ahora, inferida_id),
    )
    marcar_evidencias_revisadas(conn, inferida_id)


def clear_nuevas_evidencias(conn: sqlite3.Connection, inferida_id: int, ahora: str) -> None:
    execute(
        conn,
        "UPDATE competencia_estudiante SET nuevas_evidencias = 0, modificado_en = ? WHERE id = ?",
        (ahora, inferida_id),
    )
    marcar_evidencias_revisadas(conn, inferida_id)


def insert_evento(conn: sqlite3.Connection, inferida_id: int, accion: str, usuario_id: int, ahora: str) -> None:
    execute(
        conn,
        "INSERT INTO inferencia_evento (competencia_estudiante_id, accion, fecha, usuario_id) VALUES (?, ?, ?, ?)",
        (inferida_id, accion, ahora, usuario_id),
    )
