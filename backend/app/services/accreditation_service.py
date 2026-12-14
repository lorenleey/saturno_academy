"""AcreditationService: competencias acreditadas (REQ-05, RN-24).

Solo se listan competencias con ``origen='acreditada'`` que tienen una
evidencia de competencia asociada. No hay ningun metodo que cree
acreditaciones: ni aprobar una asignatura, ni una evidencia de experiencia, ni
una autoevaluacion acreditan (la acreditacion del prototipo es sintetica).
"""

from __future__ import annotations

import sqlite3

from app.repositories import perfil_repo
from app.schemas.profile import AccreditedCompetenciesOut, EvidenciaAcademicaOut
from app.services.profile_service import MSG_SIN_ACREDITADAS, build_acreditadas


def list_accredited(db: sqlite3.Connection, estudiante_id: int) -> AccreditedCompetenciesOut:
    items = build_acreditadas(db, estudiante_id)
    return AccreditedCompetenciesOut(
        items=items,
        # Evidencia academica por separado: respalda inferencias, no acredita (REQ-05 AC6).
        evidencias_academicas=[
            EvidenciaAcademicaOut(id=e["id"], titulo=e["titulo"], fecha=e["fecha"])
            for e in perfil_repo.list_evidencias_academicas(db, estudiante_id)
        ],
        mensaje=None if items else MSG_SIN_ACREDITADAS,
    )
