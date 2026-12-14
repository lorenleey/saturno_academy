"""Esquemas del perfil del estudiante (REQ-02, REQ-03, REQ-04, REQ-05, REQ-17, REQ-24).

Todo dato del perfil lleva un ``meta`` (:class:`DataItemMeta`) con su origen,
fecha de creacion, fecha de ultima modificacion y estado (REQ-17).
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.auth import UsuarioOut
from app.schemas.common import DataItemMeta

TipoExperiencia = Literal["laboral", "proyecto", "voluntariado", "certificacion"]
# Nivel_Dominio declarado por el estudiante. La lista cerrada es una decision del
# prototipo (los requisitos no fijan los valores).
NivelDominio = Literal["basico", "intermedio", "avanzado"]

CATEGORIAS_OPCIONALES = (
    "contexto_disponibilidad",
    "preferencias_aprendizaje",
    "necesidades_funcionales",
    "intereses",
)

# --------------------------------------------------------------------- academico


class AsignaturaExpedienteOut(BaseModel):
    id: int
    codigo: str | None
    nombre: str
    curso: int | None
    cuatrimestre: str | None
    tipologia: str | None
    ects: int | None
    ects_estado: Literal["verificado", "pendiente_de_verificar"]


class MatriculaOut(BaseModel):
    id: int
    asignatura: AsignaturaExpedienteOut
    estado: Literal["aprobada", "suspensa", "cursando"]
    nota: float | None
    creditos: int
    creditos_estado: Literal["coincide_catalogo", "provisional_sintetico"]
    fecha: str | None
    meta: DataItemMeta


class AcademicOut(BaseModel):
    origen_dato: Literal["expediente_sintetico"] = "expediente_sintetico"
    matriculas: list[MatriculaOut]
    creditos_superados: int
    nota_media: float | None
    ultima_actualizacion: str | None
    mensaje: str | None = None


# --------------------------------------------------------------------- experiencias


class ExperienceIn(BaseModel):
    """Entrada de experiencia. ``estado_verificacion`` NO se acepta: lo deriva el servicio."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    tipo: TipoExperiencia
    titulo: str = Field(min_length=1, max_length=200)
    descripcion: str | None = Field(default=None, max_length=2000)
    fecha_inicio: date | None = None
    fecha_fin: date | None = None
    temas: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _fechas_coherentes(self) -> "ExperienceIn":
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValueError("fecha_fin no puede ser anterior a fecha_inicio")
        return self

    @field_validator("temas")
    @classmethod
    def _temas_sin_duplicados(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("temas no puede tener valores repetidos")
        return v


class EvidenceIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    titulo: str = Field(min_length=1, max_length=200)
    fecha: date | None = None
    # Solo metadato local del fichero (evolucion futura: almacenamiento externo).
    archivo_ref: str | None = Field(default=None, max_length=255)


class EvidenciaExperienciaOut(BaseModel):
    id: int
    tipo_evidencia: Literal["de_experiencia"] = "de_experiencia"
    titulo: str
    fecha: str | None
    archivo_ref: str | None
    creado_en: str


class ExperienceOut(BaseModel):
    id: int
    tipo: TipoExperiencia
    titulo: str
    descripcion: str | None
    fecha_inicio: str | None
    fecha_fin: str | None
    estado_verificacion: Literal["declarada", "verificada"]
    temas: list[str]
    evidencias: list[EvidenciaExperienciaOut]
    meta: DataItemMeta


class ExperiencesPageOut(BaseModel):
    items: list[ExperienceOut]
    total: int
    limit: int
    offset: int
    mensaje: str | None = None


# --------------------------------------------------------------------- competencias


class CompetenciaRefOut(BaseModel):
    id: int
    codigo: str
    nombre: str
    ambito: Literal["prototipo"] = "prototipo"


class ConflictoRefOut(BaseModel):
    """Afirmaciones comparables e incompatibles (declarada vs acreditada), pendientes de revision humana.

    Ambos datos permanecen visibles; el sistema no resuelve el conflicto (RN-20).
    """

    id: int
    estado: Literal["pendiente", "revisado_por_estudiante"]
    detectado_en: str
    revisado_en: str | None
    nivel_declarado: str
    nivel_acreditado: str


class ConflictoOut(ConflictoRefOut):
    competencia: CompetenciaRefOut


class DeclaredCompetencyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    competencia_id: int = Field(gt=0)
    nivel: NivelDominio | None = None


class DeclaredCompetencyUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nivel: NivelDominio | None = None


class CompetenciaDeclaradaOut(BaseModel):
    id: int
    competencia: CompetenciaRefOut
    nivel: NivelDominio | None
    meta: DataItemMeta
    conflicto: ConflictoRefOut | None = None


class DeclaredCompetenciesOut(BaseModel):
    items: list[CompetenciaDeclaradaOut]
    mensaje: str | None = None


class EvidenciaCompetenciaOut(BaseModel):
    id: int
    tipo_evidencia: Literal["de_competencia"] = "de_competencia"
    subtipo: Literal[
        "certificado_aprovechamiento_con_evaluacion", "titulo", "certificacion_externa_verificable"
    ]
    titulo: str
    fecha: str | None


class CompetenciaAcreditadaOut(BaseModel):
    id: int
    competencia: CompetenciaRefOut
    nivel: str | None
    fecha_obtencion: str
    evidencia: EvidenciaCompetenciaOut
    meta: DataItemMeta
    conflicto: ConflictoRefOut | None = None


class EvidenciaAcademicaOut(BaseModel):
    """Nota de una asignatura: respalda inferencias, nunca acredita (REQ-05 AC6, RN-24)."""

    id: int
    titulo: str
    fecha: str | None


class AccreditedCompetenciesOut(BaseModel):
    items: list[CompetenciaAcreditadaOut]
    evidencias_academicas: list[EvidenciaAcademicaOut]
    mensaje: str | None = None


class EvidenciaSustentanteOut(BaseModel):
    tipo_fuente: Literal["asignatura", "experiencia", "evidencia_experiencia"]
    fuente_id: int
    titulo: str | None
    puntos: int
    incorporada_en: str
    revisada: bool


class CompetenciaInferidaOut(BaseModel):
    """Inferida: muestra Grado_Confianza, NUNCA un nivel de dominio (RN-05)."""

    id: int
    competencia: CompetenciaRefOut
    estado_inferencia: Literal["pendiente", "confirmada", "rechazada"]
    grado_confianza: Literal["alto", "medio", "bajo"]
    explicacion: str
    nuevas_evidencias: bool
    evidencias: list[EvidenciaSustentanteOut]
    meta: DataItemMeta


class InferredCompetenciesOut(BaseModel):
    """Posibilidades que el estudiante debe validar (no hechos confirmados)."""

    items: list[CompetenciaInferidaOut]
    mensaje: str | None = None

# --------------------------------------------------------------------- informacion temporal


class InteresOut(BaseModel):
    id: int
    texto: str
    meta: DataItemMeta


class ObjetivoOut(BaseModel):
    id: int
    titulo: str
    descripcion: str | None
    estado: str
    competencias: list[CompetenciaRefOut]
    meta: DataItemMeta


class DisponibilidadOut(BaseModel):
    """Pares neutros, sin etiquetas negativas (REQ-26)."""

    horas_semanales: int
    franjas: list[str]
    modalidad: str
    carga_deseada: str
    compromisos_simultaneos: int | None
    meta: DataItemMeta


class PreferenciasAprendizajeOut(BaseModel):
    estrategias: list[str]
    formato_sesion: str
    meta: DataItemMeta


class NecesidadFuncionalOut(BaseModel):
    codigo: str
    etiqueta: str
    meta: DataItemMeta


# --------------------------------------------------------------------- perfil completo


class InferredCompetenciesOut(BaseModel):
    """Posibilidades que el estudiante debe validar (no hechos confirmados)."""

    items: list[CompetenciaInferidaOut]
    mensaje: str | None = None


class AutoevaluacionOut(BaseModel):
    """Autoevaluacion de un resultado de aprendizaje: NO es una acreditacion (RN-24)."""

    id: int
    matricula_id: int
    ambito: Literal["global", "asignatura"]
    resultado_id: int
    codigo: str | None
    texto: str | None
    origen: Literal["autoevaluado"] = "autoevaluado"
    nota: str = "Autoevaluación del estudiante: no es una acreditación ni confirma competencias."
    meta: DataItemMeta


class StudentProfileOut(BaseModel):
    """Perfil completo del propio estudiante (nunca se entrega a un mentor)."""

    estudiante: UsuarioOut
    academico: AcademicOut
    experiencias: list[ExperienceOut]
    competencias_declaradas: list[CompetenciaDeclaradaOut]
    competencias_acreditadas: list[CompetenciaAcreditadaOut]
    competencias_inferidas: list[CompetenciaInferidaOut]
    intereses: list[InteresOut]
    objetivos: list[ObjetivoOut]
    disponibilidad: DisponibilidadOut | None
    preferencias_aprendizaje: PreferenciasAprendizajeOut | None
    necesidades_funcionales: list[NecesidadFuncionalOut]
    autoevaluaciones: list[AutoevaluacionOut]
    conflictos: list[ConflictoOut]
    visibilidad: dict[str, bool]
    ausencias: list[str]
