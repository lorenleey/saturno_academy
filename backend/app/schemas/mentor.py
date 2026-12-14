"""Esquemas de la vista del mentor (REQ-19, REQ-20, REQ-21, REQ-22).

``MentorProfileOut`` es un tipo DISTINTO de ``StudentProfileOut`` y solo declara
campos autorizados: un campo no autorizado (experiencias, competencias
declaradas, inferidas pendientes o rechazadas, autoevaluaciones, historial)
no puede serializarse por error.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.schemas.profile import (
    AcademicOut,
    CompetenciaRefOut,
    DisponibilidadOut,
    InteresOut,
    NecesidadFuncionalOut,
    ObjetivoOut,
    PreferenciasAprendizajeOut,
)


class EstudianteResumenOut(BaseModel):
    id: int
    nombre_demo: str


class AssignedStudentsOut(BaseModel):
    items: list[EstudianteResumenOut]
    total: int
    limit: int
    offset: int
    mensaje: str | None = None


class FortalezaOut(BaseModel):
    """Competencia acreditada o inferida confirmada, etiquetada con su estado."""

    competencia: CompetenciaRefOut
    estado: Literal["acreditada", "inferida_confirmada"]
    nivel: str | None = None
    grado_confianza: str | None = None
    fecha: str | None
    nota: str


class MentorProfileOut(BaseModel):
    estudiante: EstudianteResumenOut
    academico: AcademicOut
    fortalezas: list[FortalezaOut]
    objetivos: list[ObjetivoOut]
    # Categorias opcionales: ``None`` si el estudiante NO las ha activado; si
    # estan activadas, su contenido (lista vacia o ``None`` en disponibilidad y
    # preferencias si todavia no hay datos).
    contexto_disponibilidad: DisponibilidadOut | None
    preferencias_aprendizaje: PreferenciasAprendizajeOut | None
    necesidades_funcionales: list[NecesidadFuncionalOut] | None
    intereses: list[InteresOut] | None
    categorias_visibles: list[str]
    ultima_actualizacion: str | None
    ausencias: list[str]
