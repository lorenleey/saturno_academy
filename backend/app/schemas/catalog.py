"""Esquemas del catalogo academico UFV (REQ-29, REQ-30)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.schemas.common import FuenteOut

EstadoVerificacion = Literal["verificado", "pendiente_de_verificar"]


class GradoOut(BaseModel):
    id: int
    nombre: str
    institucion: str
    ubicacion: str | None
    url_oficial: str | None
    ects_totales: int
    duracion_anios: int
    modalidad: str | None
    idioma: str | None
    origen_dato: Literal["catalogo_oficial"] = "catalogo_oficial"
    # La tabla `grado` no guarda un estado por campo: un campo sin valor se
    # informa como pendiente_de_verificar y uno con valor como verificado.
    estado_campos: dict[str, EstadoVerificacion]
    fuente: FuenteOut


class EstadoCamposAsignaturaOut(BaseModel):
    codigo: EstadoVerificacion
    curso: EstadoVerificacion
    cuatrimestre: EstadoVerificacion
    ects: EstadoVerificacion
    tipologia: EstadoVerificacion
    idioma: EstadoVerificacion


class AsignaturaOut(BaseModel):
    id: int
    grado_id: int
    codigo: str | None
    nombre: str
    curso: int | None
    cuatrimestre: Literal["1", "2", "anual"] | None
    semestre_inicio: int | None
    semestre_fin: int | None
    ects: int | None
    tipologia: Literal["formacion_basica", "obligatoria"] | None
    idioma: Literal["es", "en"] | None
    curso_atribucion: str | None
    estado_campos: EstadoCamposAsignaturaOut
    version_academica: str | None
    origen_dato: Literal["catalogo_oficial"] = "catalogo_oficial"
    fuente: FuenteOut


class AsignaturasPageOut(BaseModel):
    items: list[AsignaturaOut]
    total: int
    limit: int
    offset: int


class ResultadoGlobalOut(BaseModel):
    id: int
    codigo: str
    tipo: Literal["CONT", "HAB", "COMP"]
    texto: str | None
    estado: EstadoVerificacion
    fecha_documento: str | None
    fuente: FuenteOut


class ResultadoRelacionadoOut(BaseModel):
    """Resultado vinculado a una asignatura: global o propio de la guia docente."""

    ambito: Literal["global", "asignatura"]
    #: Id del resultado en su ambito (global o propio); lo usa la autoevaluacion.
    id: int | None = None
    codigo: str | None
    tipo: str | None
    texto: str | None
    estado: EstadoVerificacion | None = None


class AsignaturaResumenOut(BaseModel):
    id: int
    codigo: str | None
    nombre: str


class RelacionAsignaturaResultadoOut(BaseModel):
    id: int
    asignatura: AsignaturaResumenOut
    resultado: ResultadoRelacionadoOut
    origen: Literal["documentada", "inferida"]
    metodo_vinculo: str | None
    revision_manual: bool
    fuente: FuenteOut | None


class RelacionesPageOut(BaseModel):
    items: list[RelacionAsignaturaResultadoOut]
    total: int
    limit: int
    offset: int


class ResultadoPropioOut(BaseModel):
    """Resultado propio de la guia docente de una asignatura (no es un resultado global)."""

    id: int
    asignatura: AsignaturaResumenOut
    texto: str
    orden: int | None
    revision_manual: bool
    fuente: FuenteOut | None


class ResultadosAprendizajeOut(BaseModel):
    resultados_globales: list[ResultadoGlobalOut]
    resultados_propios: list[ResultadoPropioOut]
    relaciones: RelacionesPageOut
