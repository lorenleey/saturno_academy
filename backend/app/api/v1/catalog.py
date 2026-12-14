"""Rutas del catalogo academico UFV (tareas 3.8 y 3.10). Lectura para ambos roles."""

from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_db
from app.auth.deps import get_current_user
from app.schemas.catalog import AsignaturasPageOut, GradoOut, ResultadosAprendizajeOut
from app.schemas.common import Paginacion
from app.services import catalog_service

# Matriz de permisos: el catalogo lo leen estudiante y mentor (sin asignacion).
router = APIRouter(prefix="/catalog", tags=["catalogo"], dependencies=[Depends(get_current_user)])


@router.get("/degree", response_model=GradoOut)
def get_degree(db: sqlite3.Connection = Depends(get_db)) -> GradoOut:
    """Grado, fuente, version y estado de verificacion por campo."""
    return catalog_service.get_degree(db)


@router.get("/subjects", response_model=AsignaturasPageOut)
def list_subjects(
    grado_id: int | None = Query(None, ge=1),
    curso: int | None = Query(None, ge=1, le=4),
    cuatrimestre: Literal["1", "2", "anual"] | None = None,
    semestre: int | None = Query(None, ge=1, le=8, description="Incluye las anuales que lo abarcan"),
    tipologia: Literal["formacion_basica", "obligatoria"] | None = None,
    pagina: Paginacion = Depends(),
    db: sqlite3.Connection = Depends(get_db),
) -> AsignaturasPageOut:
    """Asignaturas con filtros por grado, curso, cuatrimestre, semestre y tipologia."""
    return catalog_service.list_subjects(
        db,
        grado_id=grado_id,
        curso=curso,
        cuatrimestre=cuatrimestre,
        semestre=semestre,
        tipologia=tipologia,
        limit=pagina.limit,
        offset=pagina.offset,
    )


@router.get("/learning-outcomes", response_model=ResultadosAprendizajeOut)
def get_learning_outcomes(
    asignatura_id: int | None = Query(None, ge=1),
    asignatura_codigo: str | None = Query(None, min_length=1, max_length=20),
    origen: Literal["documentada", "inferida"] | None = None,
    pagina: Paginacion = Depends(),
    db: sqlite3.Connection = Depends(get_db),
) -> ResultadosAprendizajeOut:
    """Resultados globales (COMP1 pendiente) y relaciones documentadas o inferidas."""
    return catalog_service.get_learning_outcomes(
        db,
        asignatura_id=asignatura_id,
        asignatura_codigo=asignatura_codigo,
        origen=origen,
        limit=pagina.limit,
        offset=pagina.offset,
    )
