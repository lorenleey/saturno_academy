"""PrivacyFilter: UNICO punto que decide que ve un mentor (design.md).

``to_mentor_view`` recibe el perfil completo del estudiante y su configuracion
de visibilidad y devuelve el ``MentorProfileOut``. Es la misma funcion que usan
``GET /mentor/students/{id}/summary`` y la pantalla del estudiante "Que ve mi
mentor" (``GET /me/mentor-view``), por lo que ambas vistas son identicas por
construccion (REQ-19).

Reglas (REQ-19, REQ-21, REQ-22, RN-21):
- Siempre visible: expediente, competencias acreditadas, inferidas CONFIRMADAS
  y objetivos.
- Nunca visible: inferidas pendientes o rechazadas, competencias declaradas,
  experiencias, autoevaluaciones, historial y configuracion de visibilidad.
- Las cuatro categorias opcionales solo si el estudiante las activo (por
  defecto, ninguna).

Es una funcion pura: no accede a la base de datos.
"""

from __future__ import annotations

from app.schemas.mentor import EstudianteResumenOut, FortalezaOut, MentorProfileOut
from app.schemas.profile import CATEGORIAS_OPCIONALES, StudentProfileOut

NOTA_ACREDITADA = "Competencia acreditada con evidencia de competencia."
NOTA_INFERIDA_CONFIRMADA = (
    "Inferida y confirmada por el estudiante: reconocimiento personal, no certificación."
)
MSG_SIN_FORTALEZAS = "El estudiante todavía no tiene competencias acreditadas ni inferidas confirmadas."
MSG_SIN_OBJETIVOS = "El estudiante todavía no ha definido objetivos."
MSG_SIN_EXPEDIENTE = "No hay expediente académico registrado para este estudiante."


def _categorias_visibles(visibilidad: dict[str, bool]) -> list[str]:
    return [c for c in CATEGORIAS_OPCIONALES if visibilidad.get(c, False) is True]


def to_mentor_view(profile: StudentProfileOut, visibility: dict[str, bool] | None = None) -> MentorProfileOut:
    visibilidad = profile.visibilidad if visibility is None else visibility
    visibles = _categorias_visibles(visibilidad)

    fortalezas: list[FortalezaOut] = [
        FortalezaOut(
            competencia=c.competencia,
            estado="acreditada",
            nivel=c.nivel,
            fecha=c.fecha_obtencion,
            nota=NOTA_ACREDITADA,
        )
        for c in profile.competencias_acreditadas
    ]
    fortalezas += [
        FortalezaOut(
            competencia=c.competencia,
            estado="inferida_confirmada",
            grado_confianza=c.grado_confianza,
            fecha=c.meta.modificado_en or c.meta.creado_en,
            nota=NOTA_INFERIDA_CONFIRMADA,
        )
        for c in profile.competencias_inferidas
        if c.estado_inferencia == "confirmada"
    ]

    contexto = profile.disponibilidad if "contexto_disponibilidad" in visibles else None
    preferencias = profile.preferencias_aprendizaje if "preferencias_aprendizaje" in visibles else None
    necesidades = profile.necesidades_funcionales if "necesidades_funcionales" in visibles else None
    intereses = profile.intereses if "intereses" in visibles else None

    # La fecha de ultima actualizacion solo se calcula con datos que el mentor ve:
    # asi no revela actividad en categorias que el estudiante no ha compartido.
    fechas: list[str | None] = [profile.academico.ultima_actualizacion]
    fechas += [f.fecha for f in fortalezas]
    for objetivo in profile.objetivos:
        fechas += [objetivo.meta.creado_en, objetivo.meta.modificado_en]
    for dato in (contexto, preferencias):
        if dato is not None:
            fechas += [dato.meta.creado_en, dato.meta.modificado_en]
    for lista in (necesidades, intereses):
        for dato in lista or []:
            fechas += [dato.meta.creado_en, dato.meta.modificado_en]
    ultima = max((f for f in fechas if f), default=None)

    ausencias: list[str] = []
    if not profile.academico.matriculas:
        ausencias.append(MSG_SIN_EXPEDIENTE)
    if not fortalezas:
        ausencias.append(MSG_SIN_FORTALEZAS)
    if not profile.objetivos:
        ausencias.append(MSG_SIN_OBJETIVOS)

    return MentorProfileOut(
        estudiante=EstudianteResumenOut(id=profile.estudiante.id, nombre_demo=profile.estudiante.nombre_demo),
        academico=profile.academico,
        fortalezas=fortalezas,
        objetivos=profile.objetivos,
        contexto_disponibilidad=contexto,
        preferencias_aprendizaje=preferencias,
        necesidades_funcionales=necesidades,
        intereses=intereses,
        categorias_visibles=visibles,
        ultima_actualizacion=ultima,
        ausencias=ausencias,
    )
