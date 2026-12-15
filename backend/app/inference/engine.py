"""Motor de inferencia determinista y explicable (Sistema 01, Bloque 4).

Modulo PURO: sin acceso a base de datos, ficheros, red ni reloj. Recibe hechos
y reglas y devuelve candidatos; la persistencia vive en
``app.services.inference_service``.

Que hace
--------
Propone *competencias inferidas* (posibilidades que el estudiante debe validar,
nunca hechos) a partir de EVIDENCIAS concretas que emparejan con REGLAS
declarativas de la taxonomia del prototipo. No inventa relaciones: solo las que
describe una regla existente. No acredita nada, no asigna nivel de dominio y no
hace recomendaciones.

Que NO recibe (RN-09, RN-10, RN-11, RN-15, REQ-25)
---------------------------------------------------
Los unicos hechos posibles son ``HechoAsignatura``, ``HechoExperiencia`` y
``HechoEvidenciaExperiencia``. No existen tipos de hecho para necesidades
funcionales, disponibilidad, preferencias de aprendizaje ni intereses, ni para
ningun atributo personal.

Puntuacion (design.md, "Puntuacion por evidencia sustentante")
---------------------------------------------------------------
Cada evidencia cuenta UNA sola vez por competencia:

- asignatura aprobada vinculada por regla: nota >= 7 -> 2 puntos; nota < 7 -> 1.
- experiencia con tema relacionado: verificada -> 2; declarada -> 1.

Los puntos base se multiplican por el peso de la regla (entero acotado a 1 o 2;
si varias reglas emparejan la misma evidencia y competencia se usa el mayor) y
el total se acota a 8. Las reglas ``evidencia_experiencia`` NO suman puntos
aparte: un certificado de participacion solo verifica la experiencia (que pasa
de 1 a 2 puntos) y nunca acredita.

Grado_Confianza: >= 5 alto; 3-4 medio; 1-2 bajo; 0 no se propone. Con una unica
evidencia nunca supera "medio". La confianza refleja la solidez de las
evidencias y no tiene ninguna equivalencia con un nivel de dominio.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Union

PUNTOS_MAXIMOS = 8
UMBRAL_ALTO = 5
UMBRAL_MEDIO = 3
NOTA_MINIMA_PUNTOS_ALTOS = 7.0
PESO_MAXIMO = 2

FUENTES_REGLA = ("asignatura", "experiencia", "evidencia_experiencia")
ORDEN_FUENTE = {"asignatura": 0, "experiencia": 1}

Grado = Literal["alto", "medio", "bajo"]
Estado = Literal["pendiente", "confirmada", "rechazada"]

# Una evidencia sustentante se identifica por (tipo_fuente, fuente_id).
ClaveEvidencia = tuple[str, int]

_DETERMINANTES = frozenset(
    {"mi", "mis", "tu", "tus", "su", "sus", "nuestro", "nuestra", "nuestros", "nuestras",
     "el", "la", "los", "las", "un", "una", "unos", "unas"}
)

_MASCULINOS_EN_A = frozenset(
    {
        "programa", "problema", "sistema", "mapa", "idioma", "tema", "día", "dia", "diagrama",
        "esquema", "dilema", "poema", "clima", "telegrama", "análisis", "analisis",
    }
)


# --------------------------------------------------------------------- hechos


@dataclass(frozen=True)
class HechoAsignatura:
    """Asignatura APROBADA del expediente (Evidencia_Academica). ``nota`` puede ser None."""

    id: int
    codigo: str | None
    nombre: str
    nota: float | None = None
    fecha: str | None = None


@dataclass(frozen=True)
class HechoExperiencia:
    """Experiencia del estudiante con sus temas de lista cerrada."""

    id: int
    tipo: str
    titulo: str
    temas: tuple[str, ...] = ()
    verificada: bool = False
    fecha: str | None = None


@dataclass(frozen=True)
class HechoEvidenciaExperiencia:
    """Evidencia de experiencia (p. ej. certificado de participacion).

    Solo verifica la experiencia: no suma puntos aparte ni acredita.
    """

    id: int
    experiencia_id: int
    titulo: str = ""
    fecha: str | None = None


Hecho = Union[HechoAsignatura, HechoExperiencia, HechoEvidenciaExperiencia]


# --------------------------------------------------------------------- reglas y estado


@dataclass(frozen=True)
class Regla:
    """Regla declarativa y versionada (tabla ``regla_inferencia``)."""

    id: int
    version: int
    fuente_tipo: str
    criterio: Mapping[str, Any]
    competencia_id: int
    peso: int = 1
    activa: bool = True


@dataclass(frozen=True)
class EstadoExistente:
    """Estado ya persistido de una inferida del estudiante."""

    competencia_id: int
    estado: Estado
    nuevas_evidencias: bool = False
    evidencias: Mapping[ClaveEvidencia, int] = field(default_factory=dict)  # clave -> puntos


# --------------------------------------------------------------------- resultado


@dataclass(frozen=True)
class EvidenciaSustentante:
    tipo_fuente: str
    fuente_id: int
    regla_id: int
    puntos: int
    verificada: bool
    titulo: str
    fecha: str | None
    frase: str

    @property
    def clave(self) -> ClaveEvidencia:
        return (self.tipo_fuente, self.fuente_id)


@dataclass(frozen=True)
class Candidato:
    """Competencia inferida propuesta. Nunca lleva nivel de dominio."""

    competencia_id: int
    score: int
    grado_confianza: Grado
    explicacion: str
    evidencias: tuple[EvidenciaSustentante, ...]
    estado_inferencia: Estado
    nuevas_evidencias: bool
    regla_version: int
    #: ``True`` solo en el paso en el que una rechazada se reabre por evidencia nueva relevante.
    reabierta: bool = False
    #: ``True`` si es una rechazada que NO se reabre. Lo que se congela es la DECISION del
    #: estudiante (``estado_inferencia='rechazada'``, sin ``nuevas_evidencias`` ni evento de
    #: reapertura), NO el contenido: evidencias, score, confianza y explicacion siguen
    #: reflejando las evidencias actuales y el servicio debe persistirlos.
    congelada: bool = False


InferenceResult = list[Candidato]


# --------------------------------------------------------------------- utilidades


def _multiplicador(regla: Regla) -> int:
    return max(1, min(int(regla.peso), PESO_MAXIMO))


def grado_desde_score(score: int, n_evidencias: int) -> Grado | None:
    """Umbrales de Grado_Confianza. ``None`` si no hay evidencia (score 0)."""
    if score <= 0 or n_evidencias <= 0:
        return None
    if score >= UMBRAL_ALTO:
        grado: Grado = "alto"
    elif score >= UMBRAL_MEDIO:
        grado = "medio"
    else:
        grado = "bajo"
    # Una unica evidencia nunca supera "medio".
    if n_evidencias == 1 and grado == "alto":
        grado = "medio"
    return grado


def _con_articulo(titulo: str) -> str:
    """``'Proyecto web personal'`` -> ``'un proyecto web personal'`` (heuristica determinista)."""
    texto = " ".join(titulo.split())
    if not texto:
        return "una experiencia"
    primera, *resto = texto.split(" ")
    # Se baja la inicial salvo siglas (IA, API...)
    if not (len(primera) > 1 and primera[1].isupper()):
        primera_baja = primera[0].lower() + primera[1:]
    else:
        primera_baja = primera
    clave = primera_baja.lower()
    if clave in _DETERMINANTES:  # "Mi sitio web" -> "mi sitio web" (sin articulo extra)
        return " ".join([primera_baja, *resto])
    if clave.endswith("os"):
        articulo = "unos"
    elif clave.endswith("as"):
        articulo = "unas"
    elif clave in _MASCULINOS_EN_A:
        articulo = "un"
    elif clave.endswith(("ión", "ion", "dad", "tud", "a")):
        articulo = "una"
    else:
        articulo = "un"
    return " ".join([articulo, primera_baja, *resto])


def _unir(frases: Sequence[str]) -> str:
    if len(frases) <= 1:
        return "".join(frases)
    return ", ".join(frases[:-1]) + " y " + frases[-1]


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _frase_asignatura(h: HechoAsignatura) -> str:
    return f"aprobaste la asignatura {h.nombre}"


def _frase_experiencia(h: HechoExperiencia, verificada: bool) -> str:
    verbo = "verificaste" if verificada else "declaraste"
    return f"{verbo} {_con_articulo(h.titulo)}"


def explicar(evidencias: Sequence[EvidenciaSustentante], grado: Grado) -> str:
    """Plantilla: ``Inferida porque {evidencias}. Confianza {grado}: {n} evidencias, {k} verificadas.``"""
    n = len(evidencias)
    k = sum(1 for e in evidencias if e.verificada)
    return (
        f"Inferida porque {_unir([e.frase for e in evidencias])}. "
        f"Confianza {grado}: {_plural(n, 'evidencia', 'evidencias')}, "
        f"{_plural(k, 'verificada', 'verificadas')}."
    )


def _clave_orden(e: EvidenciaSustentante) -> tuple:
    return (ORDEN_FUENTE.get(e.tipo_fuente, 9), e.fecha or "", e.fuente_id)


def _reglas_validas(reglas: Iterable[Regla]) -> list[Regla]:
    return sorted(
        (r for r in reglas if r.activa and r.fuente_tipo in FUENTES_REGLA),
        key=lambda r: (r.competencia_id, r.id),
    )


# --------------------------------------------------------------------- evaluacion


def _emparejar(hechos: Sequence[Hecho], reglas: Sequence[Regla]) -> dict[int, dict[ClaveEvidencia, tuple]]:
    """``competencia_id -> {clave: (puntos, regla, EvidenciaSustentante)}`` (una vez por evidencia)."""
    certificadas = {h.experiencia_id for h in hechos if isinstance(h, HechoEvidenciaExperiencia)}
    encontradas: dict[int, dict[ClaveEvidencia, tuple]] = {}

    def anotar(competencia_id: int, regla: Regla, puntos: int, evidencia: EvidenciaSustentante) -> None:
        por_clave = encontradas.setdefault(competencia_id, {})
        previa = por_clave.get(evidencia.clave)
        # Una evidencia cuenta una sola vez por competencia: gana el mayor peso (y la regla de menor id).
        if previa is None or (puntos, -regla.id) > (previa[0], -previa[1].id):
            por_clave[evidencia.clave] = (puntos, regla, evidencia)

    for hecho in hechos:
        if isinstance(hecho, HechoAsignatura):
            base = 2 if hecho.nota is not None and hecho.nota >= NOTA_MINIMA_PUNTOS_ALTOS else 1
            for regla in reglas:
                if regla.fuente_tipo != "asignatura":
                    continue
                codigo = regla.criterio.get("asignatura_codigo")
                if codigo is None or hecho.codigo is None or codigo != hecho.codigo:
                    continue
                puntos = base * _multiplicador(regla)
                anotar(
                    regla.competencia_id,
                    regla,
                    puntos,
                    EvidenciaSustentante(
                        "asignatura", hecho.id, regla.id, puntos, True, hecho.nombre, hecho.fecha,
                        _frase_asignatura(hecho),
                    ),
                )
        elif isinstance(hecho, HechoExperiencia):
            verificada = hecho.verificada or hecho.id in certificadas
            base = 2 if verificada else 1
            for regla in reglas:
                if regla.fuente_tipo != "experiencia":
                    continue
                tema = regla.criterio.get("tema")
                if tema is None or tema not in hecho.temas:
                    continue
                puntos = base * _multiplicador(regla)
                anotar(
                    regla.competencia_id,
                    regla,
                    puntos,
                    EvidenciaSustentante(
                        "experiencia", hecho.id, regla.id, puntos, verificada, hecho.titulo, hecho.fecha,
                        _frase_experiencia(hecho, verificada),
                    ),
                )
        # HechoEvidenciaExperiencia: solo verifica la experiencia (arriba); no puntua aparte.
    return encontradas


def _evidencia_relevante_nueva(evidencias: Sequence[EvidenciaSustentante], previas: Mapping[ClaveEvidencia, int]) -> bool:
    """Evidencia nueva o mejorada con al menos 2 puntos (reabre una rechazada).

    ``previas`` son las evidencias registradas en la ultima sincronizacion. Que una
    evidencia desaparezca no cuenta como evidencia nueva.
    """
    return any(e.puntos >= 2 and e.puntos > previas.get(e.clave, 0) for e in evidencias)


def _hay_evidencia_nueva_o_mejorada(evidencias: Sequence[EvidenciaSustentante], previas: Mapping[ClaveEvidencia, int]) -> bool:
    return any(e.puntos > previas.get(e.clave, 0) for e in evidencias)


def evaluate(
    facts: Iterable[Hecho],
    rules: Iterable[Regla],
    existing_state: Iterable[EstadoExistente] = (),
) -> InferenceResult:
    """Candidatos de competencias inferidas. Determinista e idempotente.

    - Sin evidencias (o sin reglas que emparejen) devuelve ``[]``.
    - Una competencia solo aparece si al menos una evidencia concreta la sustenta.
    - Una rechazada conserva su decision (``rechazada``) salvo evidencia NUEVA o MEJORADA
      con >= 2 puntos respecto a las evidencias ya registradas, que la reabre como
      ``pendiente``. Su contenido (evidencias, score, confianza, explicacion) se recalcula
      siempre; quitar una evidencia nunca la reabre.
    - Recalcular con evidencia nueva o mejorada marca ``nuevas_evidencias``.
    """
    hechos = list(facts)
    for h in hechos:
        if not isinstance(h, (HechoAsignatura, HechoExperiencia, HechoEvidenciaExperiencia)):
            raise TypeError(f"Tipo de hecho no permitido en el motor: {type(h).__name__}")
    hechos.sort(key=lambda h: (type(h).__name__, h.id))
    reglas = _reglas_validas(rules)
    previos = {e.competencia_id: e for e in existing_state}

    resultado: InferenceResult = []
    for competencia_id, por_clave in sorted(_emparejar(hechos, reglas).items()):
        elementos = sorted(por_clave.values(), key=lambda t: _clave_orden(t[2]))
        evidencias = tuple(t[2] for t in elementos)
        score = min(PUNTOS_MAXIMOS, sum(e.puntos for e in evidencias))
        grado = grado_desde_score(score, len(evidencias))
        if grado is None:
            continue
        version = max(t[1].version for t in elementos)
        explicacion = explicar(evidencias, grado)
        previo = previos.get(competencia_id)

        estado: Estado = "pendiente"
        nuevas = False
        reabierta = False
        congelada = False
        if previo is not None:
            if previo.estado == "rechazada":
                if _evidencia_relevante_nueva(evidencias, previo.evidencias):
                    estado, nuevas, reabierta = "pendiente", True, True
                else:
                    estado, congelada = "rechazada", True
            else:
                estado = previo.estado
                nuevas = previo.nuevas_evidencias or _hay_evidencia_nueva_o_mejorada(evidencias, previo.evidencias)

        resultado.append(
            Candidato(
                competencia_id=competencia_id,
                score=score,
                grado_confianza=grado,
                explicacion=explicacion,
                evidencias=evidencias,
                estado_inferencia=estado,
                nuevas_evidencias=nuevas,
                regla_version=version,
                reabierta=reabierta,
                congelada=congelada,
            )
        )
    return resultado


def estado_desde_resultado(resultado: Iterable[Candidato]) -> list[EstadoExistente]:
    """Estado persistido equivalente a un resultado (para comprobar idempotencia)."""
    return [
        EstadoExistente(
            competencia_id=c.competencia_id,
            estado=c.estado_inferencia,
            nuevas_evidencias=c.nuevas_evidencias,
            evidencias={e.clave: e.puntos for e in c.evidencias},
        )
        for c in resultado
    ]
