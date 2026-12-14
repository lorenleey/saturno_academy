"""MentorService: vista filtrada del estudiante para su mentor (REQ-20, REQ-21, REQ-23)."""

from __future__ import annotations

import sqlite3

from app.privacy.filter import to_mentor_view
from app.repositories import usuario_repo
from app.schemas.mentor import AssignedStudentsOut, EstudianteResumenOut, MentorProfileOut
from app.services.profile_service import get_student_profile

MSG_SIN_ASIGNADOS = "No tienes estudiantes asignados."


def list_assigned(db: sqlite3.Connection, mentor_id: int, limit: int, offset: int) -> AssignedStudentsOut:
    """Solo estudiantes con asignacion activa (REQ-23 AC1)."""
    total = usuario_repo.count_assigned_students(db, mentor_id)
    filas = usuario_repo.list_assigned_students(db, mentor_id, limit, offset)
    return AssignedStudentsOut(
        items=[EstudianteResumenOut(id=f["id"], nombre_demo=f["nombre_demo"]) for f in filas],
        total=total,
        limit=limit,
        offset=offset,
        mensaje=None if total else MSG_SIN_ASIGNADOS,
    )


def mentor_view(db: sqlite3.Connection, estudiante_id: int) -> MentorProfileOut:
    """Perfil completo -> ``PrivacyFilter``. El servicio nunca devuelve el perfil sin filtrar."""
    return to_mentor_view(get_student_profile(db, estudiante_id))
