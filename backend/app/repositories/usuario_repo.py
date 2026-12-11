"""Repositorio de usuarios y asignaciones (SQL parametrizado)."""

from __future__ import annotations

import sqlite3

from app.repositories.base import execute, fetch_all, fetch_one, fetch_value


def get_by_id(conn: sqlite3.Connection, usuario_id: int) -> sqlite3.Row | None:
    """Usuario por id (``id``, ``nombre_demo``, ``rol``) o ``None``."""
    return fetch_one(
        conn,
        "SELECT id, nombre_demo, rol FROM usuario WHERE id = ?",
        (usuario_id,),
    )


def list_by_rol(conn: sqlite3.Connection, rol: str) -> list[sqlite3.Row]:
    """Usuarios de un rol, ordenados por id."""
    return fetch_all(
        conn,
        "SELECT id, nombre_demo, rol FROM usuario WHERE rol = ? ORDER BY id",
        (rol,),
    )


def list_all(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Todos los usuarios demo, mentores primero y luego por id."""
    return fetch_all(
        conn,
        "SELECT id, nombre_demo, rol FROM usuario ORDER BY CASE rol WHEN 'mentor' THEN 0 ELSE 1 END, id",
    )


def has_active_assignment(conn: sqlite3.Connection, mentor_id: int, estudiante_id: int) -> bool:
    """``True`` si existe una asignacion ACTIVA entre ambos (consulta directa, sin cache)."""
    return (
        fetch_value(
            conn,
            "SELECT 1 FROM asignacion a "
            "JOIN usuario u ON u.id = a.estudiante_id AND u.rol = 'estudiante' "
            "WHERE a.mentor_id = ? AND a.estudiante_id = ? AND a.activa = 1",
            (mentor_id, estudiante_id),
        )
        is not None
    )


def list_assigned_students(
    conn: sqlite3.Connection, mentor_id: int, limit: int, offset: int
) -> list[sqlite3.Row]:
    """Estudiantes con asignacion activa del mentor, paginados."""
    return fetch_all(
        conn,
        "SELECT u.id, u.nombre_demo FROM asignacion a "
        "JOIN usuario u ON u.id = a.estudiante_id AND u.rol = 'estudiante' "
        "WHERE a.mentor_id = ? AND a.activa = 1 ORDER BY u.id LIMIT ? OFFSET ?",
        (mentor_id, limit, offset),
    )


def count_assigned_students(conn: sqlite3.Connection, mentor_id: int) -> int:
    return fetch_value(
        conn,
        "SELECT COUNT(*) FROM asignacion a "
        "JOIN usuario u ON u.id = a.estudiante_id AND u.rol = 'estudiante' "
        "WHERE a.mentor_id = ? AND a.activa = 1",
        (mentor_id,),
        default=0,
    )


def log_mentor_access(
    conn: sqlite3.Connection,
    mentor_id: int,
    estudiante_id_solicitado: int,
    recurso: str,
    resultado: str,
) -> None:
    """Registra un acceso del mentor (solo ids, recurso y resultado; sin contenido)."""
    execute(
        conn,
        "INSERT INTO acceso_mentor_log (mentor_id, estudiante_id_solicitado, recurso, resultado) "
        "VALUES (?, ?, ?, ?)",
        (mentor_id, estudiante_id_solicitado, recurso, resultado),
    )
