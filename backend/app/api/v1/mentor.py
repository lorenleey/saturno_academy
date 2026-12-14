"""Rutas del mentor (``/mentor/*``).

El router exige rol mentor (403 generico para un estudiante). Las rutas con
``{student_id}`` exigen ademas asignacion activa: sin ella, 404 uniforme
identico al de un estudiante inexistente, con el intento registrado.
"""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends

from app.api.deps import get_db
from app.auth.deps import CurrentUser
from app.auth.permissions import require_mentor, require_mentor_for
from app.schemas.common import Paginacion
from app.schemas.mentor import AssignedStudentsOut, MentorProfileOut
from app.services import mentor_service

router = APIRouter(prefix="/mentor", tags=["mentor"], dependencies=[Depends(require_mentor)])


@router.get("/students", response_model=AssignedStudentsOut)
def list_students(
    pagina: Paginacion = Depends(),
    user: CurrentUser = Depends(require_mentor),
    db: sqlite3.Connection = Depends(get_db),
):
    """Solo los estudiantes con asignacion activa."""
    return mentor_service.list_assigned(db, user.id, pagina.limit, pagina.offset)


@router.get("/students/{student_id}/summary", response_model=MentorProfileOut)
def student_summary(
    student_id: int = Depends(require_mentor_for),
    db: sqlite3.Connection = Depends(get_db),
):
    """Resumen filtrado por ``PrivacyFilter`` (sin inferidas pendientes ni declaradas)."""
    return mentor_service.mentor_view(db, student_id)
