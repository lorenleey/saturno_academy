"""Properties 6 y 7 sobre el motor puro (tareas 4.4 y 4.8)."""

from __future__ import annotations

import dataclasses

from hypothesis import given, settings
from hypothesis import strategies as st

from app.inference.engine import (
    EstadoExistente,
    HechoAsignatura,
    HechoEvidenciaExperiencia,
    HechoExperiencia,
    Regla,
    estado_desde_resultado,
    evaluate,
)

CFG = settings(max_examples=100, deadline=None)

TEMAS = ["desarrollo_web", "gestion_de_proyectos", "aprendizaje_automatico", "trabajo_en_equipo"]
CODIGOS = ["8800", "8826", "8801"]
TITULO = st.text(alphabet=st.characters(whitelist_categories=("L", "N")), min_size=1, max_size=20)
FECHA = st.one_of(st.none(), st.sampled_from(["2023-01-01", "2024-06-30", "2025-02-01"]))


@st.composite
def hechos(draw):
    n_exp = draw(st.integers(0, 5))
    experiencias = [
        HechoExperiencia(
            id=i + 1,
            tipo=draw(st.sampled_from(["laboral", "proyecto", "voluntariado", "certificacion"])),
            titulo=draw(TITULO),
            temas=tuple(sorted(draw(st.sets(st.sampled_from(TEMAS), max_size=3)))),
            verificada=draw(st.booleans()),
            fecha=draw(FECHA),
        )
        for i in range(n_exp)
    ]
    asignaturas = [
        HechoAsignatura(
            id=100 + i,
            codigo=draw(st.one_of(st.none(), st.sampled_from(CODIGOS))),
            nombre=draw(TITULO),
            nota=draw(st.one_of(st.none(), st.integers(50, 100).map(lambda n: n / 10))),
            fecha=draw(FECHA),
        )
        for i in range(draw(st.integers(0, 4)))
    ]
    certificados = [
        HechoEvidenciaExperiencia(id=200 + i, experiencia_id=draw(st.integers(1, 6)), titulo=draw(TITULO))
        for i in range(draw(st.integers(0, 3)))
    ]
    todos = [*experiencias, *asignaturas, *certificados]
    return draw(st.permutations(todos))


@st.composite
def reglas(draw):
    salida = []
    for i in range(draw(st.integers(0, 7))):
        fuente = draw(st.sampled_from(["experiencia", "experiencia", "asignatura", "evidencia_experiencia", "otra"]))
        criterio = {"asignatura_codigo": draw(st.sampled_from(CODIGOS))} if fuente == "asignatura" else {"tema": draw(st.sampled_from(TEMAS))}
        salida.append(
            Regla(
                id=i + 1,
                version=draw(st.integers(1, 3)),
                fuente_tipo=fuente,
                criterio=criterio,
                competencia_id=draw(st.integers(1, 4)),
                peso=draw(st.integers(1, 5)),
                activa=draw(st.booleans()),
            )
        )
    return draw(st.permutations(salida))


@st.composite
def estados(draw):
    comps = draw(st.sets(st.integers(1, 4), max_size=4))
    return [
        EstadoExistente(
            competencia_id=c,
            estado=draw(st.sampled_from(["pendiente", "confirmada", "rechazada"])),
            nuevas_evidencias=draw(st.booleans()),
            evidencias={
                (draw(st.sampled_from(["experiencia", "asignatura"])), draw(st.integers(1, 6))): draw(st.integers(1, 4))
                for _ in range(draw(st.integers(0, 3)))
            },
        )
        for c in sorted(comps)
    ]


def _sin_transitorios(resultado):
    return [dataclasses.replace(c, reabierta=False) for c in resultado]


def test_property_6_completitud_de_toda_inferencia_y_vacio_sin_evidencias():
    """**Property 6: Completitud de toda inferencia y vacío sin evidencias**

    **Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.7, 6.8, 15.5, 24.2**
    """

    @CFG
    @given(h=hechos(), r=reglas(), e=estados())
    def propiedad(h, r, e):
        resultado = evaluate(h, r, e)
        activas = [x for x in r if x.activa and x.fuente_tipo in ("asignatura", "experiencia", "evidencia_experiencia")]
        competencias_con_regla = {x.competencia_id for x in activas}
        ids_hechos = {(type(x).__name__, x.id) for x in h}
        assert [c.competencia_id for c in resultado] == sorted({c.competencia_id for c in resultado})  # sin duplicados
        for c in resultado:
            assert c.explicacion.strip().startswith("Inferida porque")
            assert c.grado_confianza in {"alto", "medio", "bajo"}
            assert c.estado_inferencia in {"pendiente", "confirmada", "rechazada"}
            assert len(c.evidencias) >= 1, "ninguna inferencia sin evidencia"
            assert c.score >= 1 and c.score <= 8
            assert not hasattr(c, "nivel")  # confianza != nivel de dominio
            assert c.competencia_id in competencias_con_regla, "solo competencias de reglas existentes"
            for ev in c.evidencias:
                nombre = "HechoAsignatura" if ev.tipo_fuente == "asignatura" else "HechoExperiencia"
                assert (nombre, ev.fuente_id) in ids_hechos
            if len(c.evidencias) == 1:
                assert c.grado_confianza != "alto"
            # la explicacion nombra cada evidencia usada
            for ev in c.evidencias:
                assert ev.frase in c.explicacion
        # sin experiencias, asignaturas aprobadas ni evidencias -> sin competencias
        if not any(isinstance(x, (HechoExperiencia, HechoAsignatura)) for x in h):
            assert resultado == []

    propiedad()


def test_property_6_sin_hechos_nunca_hay_competencias():
    @CFG
    @given(r=reglas(), e=estados())
    def propiedad(r, e):
        assert evaluate([], r, e) == []

    propiedad()


def test_property_7_determinismo_e_idempotencia_del_motor():
    """**Property 7: Determinismo e idempotencia del motor**

    **Validates: Requirements 6.1, 6.3**
    """

    @CFG
    @given(h=hechos(), r=reglas(), e=estados(), semilla=st.randoms(use_true_random=False))
    def propiedad(h, r, e, semilla):
        primero = evaluate(h, r, e)
        # misma entrada -> misma salida
        assert evaluate(h, r, e) == primero
        # el orden de entrada no importa
        h2, r2, e2 = list(h), list(r), list(e)
        semilla.shuffle(h2)
        semilla.shuffle(r2)
        semilla.shuffle(e2)
        assert evaluate(h2, r2, e2) == primero
        # reaplicar sobre su propio resultado no cambia nada
        segundo = evaluate(h, r, estado_desde_resultado(primero))
        assert _sin_transitorios(segundo) == _sin_transitorios(primero)
        tercero = evaluate(h, r, estado_desde_resultado(segundo))
        assert tercero == segundo

    propiedad()
