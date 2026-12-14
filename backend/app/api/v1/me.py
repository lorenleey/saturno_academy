"""Rutas del estudiante sobre su propio perfil (``/me/*``).

El router completo exige rol estudiante (403 generico para un mentor). Los
datos siempre se resuelven con el id del token, nunca con un id de la peticion.
"""

from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import get_db
from app.auth.deps import CurrentUser
from app.auth.permissions import require_student_self
from app.schemas.common import Paginacion
from app.schemas.mentor import MentorProfileOut
from app.schemas.profile import (
    AcademicOut,
    AccreditedCompetenciesOut,
    AutoevaluacionOut,
    CompetenciaDeclaradaOut,
    CompetenciaInferidaOut,
    ConflictoOut,
    InferredCompetenciesOut,
    DeclaredCompetenciesOut,
    DeclaredCompetencyIn,
    DeclaredCompetencyUpdateIn,
    EvidenceIn,
    ExperienceIn,
    ExperienceOut,
    ExperiencesPageOut,
    StudentProfileOut,
)
from app.services import (
    accreditation_service,
    competency_service,
    conflict_service,
    experience_service,
    inference_service,
    mentor_service,
    profile_service,
    self_assessment_service,
)

router = APIRouter(prefix="/me", tags=["estudiante"], dependencies=[Depends(require_student_self)])


@router.get("/academic", response_model=AcademicOut)
def academic(user: CurrentUser = Depends(require_student_self), db: sqlite3.Connection = Depends(get_db)):
    """Expediente, notas, creditos y fecha de ultima actualizacion (solo lectura)."""
    return profile_service.get_academic(db, user.id)


@router.get("/profile", response_model=StudentProfileOut)
def profile(user: CurrentUser = Depends(require_student_self), db: sqlite3.Connection = Depends(get_db)):
    """Perfil con origen, fechas y estado por dato."""
    return profile_service.get_student_profile(db, user.id)


@router.get("/mentor-view", response_model=MentorProfileOut)
def mentor_view(user: CurrentUser = Depends(require_student_self), db: sqlite3.Connection = Depends(get_db)):
    """Lo que ve el mentor: la MISMA funcion de filtrado que usa el endpoint del mentor."""
    return mentor_service.mentor_view(db, user.id)


# ------------------------------------------------------------------ experiencias


@router.get("/experiences", response_model=ExperiencesPageOut)
def list_experiences(
    pagina: Paginacion = Depends(),
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    return experience_service.list_experiences(db, user.id, pagina.limit, pagina.offset)


@router.post("/experiences", response_model=ExperienceOut, status_code=201)
def create_experience(
    entrada: ExperienceIn,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    return experience_service.create_experience(db, user.id, entrada)


@router.put("/experiences/{experience_id}", response_model=ExperienceOut)
def update_experience(
    experience_id: int,
    entrada: ExperienceIn,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    return experience_service.update_experience(db, user.id, experience_id, entrada)


@router.delete("/experiences/{experience_id}", status_code=204)
def delete_experience(
    experience_id: int,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
) -> Response:
    experience_service.delete_experience(db, user.id, experience_id)
    return Response(status_code=204)


@router.post("/experiences/{experience_id}/evidences", response_model=ExperienceOut, status_code=201)
def add_evidence(
    experience_id: int,
    entrada: EvidenceIn,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    return experience_service.add_evidence(db, user.id, experience_id, entrada)


@router.delete("/experiences/{experience_id}/evidences/{evidence_id}", response_model=ExperienceOut)
def delete_evidence(
    experience_id: int,
    evidence_id: int,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    return experience_service.delete_evidence(db, user.id, experience_id, evidence_id)


# ------------------------------------------------------------------ competencias


@router.get("/competencies/declared", response_model=DeclaredCompetenciesOut)
def list_declared(user: CurrentUser = Depends(require_student_self), db: sqlite3.Connection = Depends(get_db)):
    return competency_service.list_declared(db, user.id)


@router.post("/competencies/declared", response_model=CompetenciaDeclaradaOut, status_code=201)
def declare_competency(
    entrada: DeclaredCompetencyIn,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    return competency_service.declare(db, user.id, entrada)


@router.put("/competencies/declared/{declared_id}", response_model=CompetenciaDeclaradaOut)
def update_declared(
    declared_id: int,
    entrada: DeclaredCompetencyUpdateIn,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    return competency_service.update_declared(db, user.id, declared_id, entrada)


@router.delete("/competencies/declared/{declared_id}", status_code=204)
def delete_declared(
    declared_id: int,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
) -> Response:
    competency_service.delete_declared(db, user.id, declared_id)
    return Response(status_code=204)


@router.post(
    "/subjects/{matricula_id}/learning-outcomes/{ra_id}/self-assess",
    response_model=AutoevaluacionOut,
    status_code=201,
)
def self_assess(
    matricula_id: int,
    ra_id: int,
    ambito: Literal["global", "asignatura"] = Query("global", description="Ambito del resultado: global del grado o propio de la guia"),
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    """Autoevaluacion del estudiante: no acredita ni confirma competencias."""
    return self_assessment_service.self_assess(db, user.id, matricula_id, ra_id, ambito)


@router.delete("/subjects/{matricula_id}/learning-outcomes/{ra_id}/self-assess", status_code=204)
def remove_self_assessment(
    matricula_id: int,
    ra_id: int,
    ambito: Literal["global", "asignatura"] = Query("global"),
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
) -> Response:
    self_assessment_service.remove(db, user.id, matricula_id, ra_id, ambito)
    return Response(status_code=204)


@router.post("/conflicts/{conflict_id}/mark-reviewed", response_model=ConflictoOut)
def mark_conflict_reviewed(
    conflict_id: int,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    """Marca un conflicto como revisado por el estudiante. No lo resuelve ni cambia ningun dato."""
    return conflict_service.mark_reviewed(db, user.id, conflict_id)


@router.get("/competencies/inferred", response_model=InferredCompetenciesOut)
def list_inferred(user: CurrentUser = Depends(require_student_self), db: sqlite3.Connection = Depends(get_db)):
    """Inferidas con explicacion, confianza, evidencias y estado. Son posibilidades, no hechos."""
    return inference_service.list_inferred(db, user.id)


@router.post("/competencies/inferred/{inferred_id}/confirm", response_model=CompetenciaInferidaOut)
def confirm_inferred(
    inferred_id: int,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    """Reconocimiento personal: no es una certificacion ni acredita la competencia."""
    return inference_service.confirm(db, user.id, inferred_id)


@router.post("/competencies/inferred/{inferred_id}/reject", response_model=CompetenciaInferidaOut)
def reject_inferred(
    inferred_id: int,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    return inference_service.reject(db, user.id, inferred_id)


@router.post("/competencies/inferred/{inferred_id}/mark-reviewed", response_model=CompetenciaInferidaOut)
def mark_inferred_reviewed(
    inferred_id: int,
    user: CurrentUser = Depends(require_student_self),
    db: sqlite3.Connection = Depends(get_db),
):
    """Limpia la marca de evidencias nuevas pendientes de revision."""
    return inference_service.mark_reviewed(db, user.id, inferred_id)


@router.get("/competencies/accredited", response_model=AccreditedCompetenciesOut)
def list_accredited(user: CurrentUser = Depends(require_student_self), db: sqlite3.Connection = Depends(get_db)):
    return accreditation_service.list_accredited(db, user.id)
