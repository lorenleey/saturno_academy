"""Pruebas de ejemplo del motor de inferencia puro (tareas 4.1 a 4.7)."""

from __future__ import annotations

import random

import pytest

from app.inference.engine import (
    Candidato,
    EstadoExistente,
    HechoAsignatura,
    HechoEvidenciaExperiencia,
    HechoExperiencia,
    Regla,
    estado_desde_resultado,
    evaluate,
    grado_desde_score,
)

WEB = 1  # competencia Desarrollo_Web
PROY = 2

R_WEB_01 = Regla(1, 1, "experiencia", {"regla_codigo": "R-WEB-01", "tema": "desarrollo_web"}, WEB, 1)
R_WEB_02 = Regla(2, 1, "evidencia_experiencia", {"regla_codigo": "R-WEB-02", "tema": "desarrollo_web"}, WEB, 1)
R_PROY_01 = Regla(3, 1, "experiencia", {"regla_codigo": "R-PROY-01", "tema": "gestion_de_proyectos"}, PROY, 1)

PABLO = HechoExperiencia(5, "proyecto", "Proyecto web personal", ("desarrollo_web",), False)
BOOTCAMP = HechoExperiencia(9, "certificacion", "Bootcamp de desarrollo web", ("desarrollo_web",), False)


def _uno(resultado, competencia=WEB) -> Candidato:
    return next(c for c in resultado if c.competencia_id == competencia)


# ------------------------------------------------------------------ 4.1


def test_sin_hechos_ni_reglas_devuelve_lista_vacia():
    assert evaluate([], [], []) == []


def test_sin_hechos_con_reglas_no_propone_nada():
    assert evaluate([], [R_WEB_01, R_PROY_01], []) == []


def test_hechos_sin_reglas_no_proponen_nada():
    assert evaluate([PABLO], [], []) == []


def test_el_motor_rechaza_tipos_de_hecho_no_permitidos():
    class Interes:  # p. ej. un interes, disponibilidad, preferencia o necesidad
        id = 1

    with pytest.raises(TypeError):
        evaluate([Interes()], [R_WEB_01])


# ------------------------------------------------------------------ 4.2


def test_experiencia_con_tema_y_regla_genera_candidato_para_desarrollo_web():
    r = evaluate([PABLO], [R_WEB_01, R_PROY_01], [])
    assert [c.competencia_id for c in r] == [WEB]
    assert r[0].evidencias[0].tipo_fuente == "experiencia"
    assert r[0].evidencias[0].fuente_id == 5
    assert r[0].evidencias[0].regla_id == 1


def test_no_se_generan_competencias_sin_regla_ni_tema():
    otra = HechoExperiencia(7, "laboral", "Prácticas", ("trabajo_en_equipo",))
    sin_tema = HechoExperiencia(8, "laboral", "Prácticas", ())
    assert evaluate([otra, sin_tema], [R_WEB_01, R_PROY_01]) == []


def test_reglas_inactivas_y_de_fuente_desconocida_se_ignoran():
    inactiva = Regla(10, 1, "experiencia", {"tema": "desarrollo_web"}, WEB, 1, activa=False)
    rara = Regla(11, 1, "otra_fuente", {"tema": "desarrollo_web"}, WEB, 1)
    assert evaluate([PABLO], [inactiva, rara]) == []


def test_asignatura_aprobada_solo_cuenta_si_una_regla_la_vincula():
    regla = Regla(20, 1, "asignatura", {"asignatura_codigo": "8826"}, 3, 1)
    ml = HechoAsignatura(1, "8826", "Aprendizaje Automático I", 8.0)
    otra = HechoAsignatura(2, "8801", "Cálculo", 9.0)
    r = evaluate([ml, otra], [regla])
    assert [c.competencia_id for c in r] == [3]
    assert [e.fuente_id for e in r[0].evidencias] == [1]
    assert evaluate([otra], [regla]) == []


def test_una_regla_de_evidencia_de_experiencia_no_puntua_aparte():
    cert = HechoEvidenciaExperiencia(1, 5, "Certificado de participación")
    # solo el certificado, sin experiencia que lo respalde -> nada
    assert evaluate([cert], [R_WEB_01, R_WEB_02]) == []
    # con la experiencia: verifica (2 puntos), no suma un tercero
    r = _uno(evaluate([PABLO, cert], [R_WEB_01, R_WEB_02]))
    assert r.score == 2 and len(r.evidencias) == 1 and r.evidencias[0].verificada


# ------------------------------------------------------------------ 4.3


def test_pablo_una_experiencia_declarada_puntua_1():
    assert _uno(evaluate([PABLO], [R_WEB_01])).score == 1


@pytest.mark.parametrize("nota, esperado", [(7.0, 2), (10.0, 2), (6.99, 1), (5.0, 1), (None, 1)])
def test_asignatura_nota_7_o_mas_2_puntos_si_no_1(nota, esperado):
    regla = Regla(20, 1, "asignatura", {"asignatura_codigo": "8826"}, 3, 1)
    r = evaluate([HechoAsignatura(1, "8826", "ML", nota)], [regla])
    assert r[0].score == esperado


def test_experiencia_verificada_2_puntos_declarada_1():
    verificada = HechoExperiencia(5, "proyecto", "X", ("desarrollo_web",), True)
    assert _uno(evaluate([verificada], [R_WEB_01])).score == 2
    assert _uno(evaluate([PABLO], [R_WEB_01])).score == 1


def test_el_peso_multiplica_y_se_acota_a_2():
    pesado = Regla(5, 1, "experiencia", {"tema": "desarrollo_web"}, WEB, 5)
    assert _uno(evaluate([PABLO], [pesado])).score == 2  # 1 * min(5, 2)
    doble = Regla(6, 1, "experiencia", {"tema": "desarrollo_web"}, WEB, 2)
    assert _uno(evaluate([PABLO], [doble])).score == 2


def test_la_suma_se_acota_a_8():
    hechos = [HechoExperiencia(i, "proyecto", f"P{i}", ("desarrollo_web",), True) for i in range(1, 8)]
    doble = Regla(6, 1, "experiencia", {"tema": "desarrollo_web"}, WEB, 2)
    c = _uno(evaluate(hechos, [doble]))
    assert sum(e.puntos for e in c.evidencias) == 28 and c.score == 8


def test_una_evidencia_cuenta_una_sola_vez_por_competencia_aunque_emparejen_dos_reglas():
    segunda = Regla(30, 1, "experiencia", {"tema": "desarrollo_web"}, WEB, 2)
    c = _uno(evaluate([PABLO], [R_WEB_01, segunda]))
    assert len(c.evidencias) == 1
    assert c.score == 2 and c.evidencias[0].regla_id == 30  # gana la de mayor peso


# ------------------------------------------------------------------ 4.5


@pytest.mark.parametrize(
    "score, n, esperado",
    [(1, 1, "bajo"), (2, 2, "bajo"), (3, 2, "medio"), (4, 2, "medio"), (5, 2, "alto"), (8, 3, "alto")],
)
def test_umbrales_de_grado_de_confianza(score, n, esperado):
    assert grado_desde_score(score, n) == esperado


def test_score_cero_o_sin_evidencias_no_propone():
    assert grado_desde_score(0, 0) is None
    assert grado_desde_score(0, 3) is None
    assert grado_desde_score(3, 0) is None


def test_una_unica_evidencia_nunca_supera_medio():
    assert grado_desde_score(8, 1) == "medio"
    assert grado_desde_score(5, 1) == "medio"
    assert grado_desde_score(8, 2) == "alto"


def test_pablo_grado_bajo():
    assert _uno(evaluate([PABLO], [R_WEB_01])).grado_confianza == "bajo"


def test_confianza_y_nivel_son_conceptos_distintos():
    c = _uno(evaluate([PABLO], [R_WEB_01]))
    assert not hasattr(c, "nivel") and "nivel" not in c.__dataclass_fields__


# ------------------------------------------------------------------ 4.6


def test_explicacion_de_pablo_coincide_con_design_md():
    c = _uno(evaluate([PABLO], [R_WEB_01]))
    assert c.explicacion == "Inferida porque declaraste un proyecto web personal. Confianza bajo: 1 evidencia, 0 verificadas."


def test_explicacion_escenario_g_con_experiencia_verificada():
    bootcamp = HechoExperiencia(9, "certificacion", "Bootcamp de desarrollo web", ("desarrollo_web",), False)
    cert = HechoEvidenciaExperiencia(1, 9, "Certificado de participación")
    c = _uno(evaluate([PABLO, bootcamp, cert], [R_WEB_01, R_WEB_02]))
    assert c.score == 3 and c.grado_confianza == "medio"
    assert c.explicacion == (
        "Inferida porque declaraste un proyecto web personal y verificaste un bootcamp de desarrollo web. "
        "Confianza medio: 2 evidencias, 1 verificada."
    )


def test_la_explicacion_nombra_todas_las_evidencias_con_orden_estable():
    a = HechoExperiencia(3, "laboral", "Prácticas en soporte técnico", ("desarrollo_web",), False, "2024-02-01")
    b = HechoExperiencia(1, "proyecto", "Coordinación de una web", ("desarrollo_web",), False, "2023-05-01")
    c = HechoExperiencia(2, "proyecto", "Portal", ("desarrollo_web",), True, "2025-01-01")
    for orden in ([a, b, c], [c, b, a], [b, c, a]):
        cand = _uno(evaluate(orden, [R_WEB_01]))
        assert cand.explicacion.startswith(
            "Inferida porque declaraste una coordinación de una web, declaraste unas prácticas en soporte técnico "
            "y verificaste un portal."
        )


def test_titulos_que_ya_empiezan_por_determinante_no_llevan_otro_articulo():
    def frase(titulo):
        h = HechoExperiencia(1, "proyecto", titulo, ("desarrollo_web",))
        return _uno(evaluate([h], [R_WEB_01])).evidencias[0].frase

    assert frase("Mi sitio web") == "declaraste mi sitio web"
    assert frase("La tienda online") == "declaraste la tienda online"
    assert frase("API de pagos").endswith(" API de pagos")  # las siglas conservan su mayuscula
    assert frase("Programa de mentoría") == "declaraste un programa de mentoría"


def test_las_asignaturas_se_nombran_y_van_antes_que_las_experiencias():
    regla = Regla(20, 1, "asignatura", {"asignatura_codigo": "8826"}, WEB, 1)
    r = _uno(evaluate([PABLO, HechoAsignatura(1, "8826", "Aprendizaje Automático I", 8.0)], [R_WEB_01, regla]))
    assert r.explicacion.startswith("Inferida porque aprobaste la asignatura Aprendizaje Automático I y declaraste un proyecto")


def test_la_explicacion_usa_lenguaje_de_posibilidad_no_de_certeza():
    texto = _uno(evaluate([PABLO], [R_WEB_01])).explicacion.lower()
    assert texto.startswith("inferida porque")
    assert "tiene la competencia" not in texto and "domina" not in texto and "acreditad" not in texto


# ------------------------------------------------------------------ 4.7


def test_determinismo_mismo_resultado_con_hechos_y_reglas_en_cualquier_orden():
    hechos = [PABLO, BOOTCAMP, HechoExperiencia(11, "proyecto", "Gestión", ("gestion_de_proyectos",))]
    reglas = [R_WEB_01, R_PROY_01, R_WEB_02]
    esperado = evaluate(hechos, reglas)
    rng = random.Random(7)
    for _ in range(20):
        h, r = hechos[:], reglas[:]
        rng.shuffle(h)
        rng.shuffle(r)
        assert evaluate(h, r) == esperado
    assert evaluate(hechos, reglas) == esperado


def test_idempotencia_reaplicar_sobre_su_propio_resultado_no_cambia_nada():
    hechos = [PABLO, BOOTCAMP]
    primero = evaluate(hechos, [R_WEB_01])
    segundo = evaluate(hechos, [R_WEB_01], estado_desde_resultado(primero))
    assert segundo == primero


def test_clave_unica_por_competencia_no_duplica():
    r = evaluate([PABLO, BOOTCAMP], [R_WEB_01])
    assert [c.competencia_id for c in r] == [WEB]


# ------------------------------------------------------------------ 4.9 (parte pura)


def _existente(competencia, estado, evidencias, nuevas=False):
    return EstadoExistente(competencia, estado, nuevas, evidencias)


def test_nueva_evidencia_en_pendiente_marca_nuevas_y_recalcula():
    previo = _existente(WEB, "pendiente", {("experiencia", 5): 1})
    cert = HechoEvidenciaExperiencia(1, 9, "Certificado")
    c = _uno(evaluate([PABLO, BOOTCAMP, cert], [R_WEB_01, R_WEB_02], [previo]))
    assert (c.score, c.grado_confianza, c.nuevas_evidencias, c.estado_inferencia) == (3, "medio", True, "pendiente")
    assert not c.reabierta


def test_sin_evidencia_nueva_no_se_marca_nada():
    previo = _existente(WEB, "pendiente", {("experiencia", 5): 1})
    c = _uno(evaluate([PABLO], [R_WEB_01], [previo]))
    assert c.nuevas_evidencias is False


def test_una_confirmada_se_conserva_pero_exige_revision_con_evidencia_nueva():
    previo = _existente(WEB, "confirmada", {("experiencia", 5): 1})
    c = _uno(evaluate([PABLO, BOOTCAMP], [R_WEB_01], [previo]))
    assert c.estado_inferencia == "confirmada" and c.nuevas_evidencias is True


def test_la_marca_de_revision_se_mantiene_hasta_que_se_revise():
    previo = _existente(WEB, "confirmada", {("experiencia", 5): 1, ("experiencia", 9): 1}, nuevas=True)
    c = _uno(evaluate([PABLO, BOOTCAMP], [R_WEB_01], [previo]))
    assert c.nuevas_evidencias is True


def test_quitar_una_evidencia_no_marca_nuevas_evidencias():
    previo = _existente(WEB, "pendiente", {("experiencia", 5): 1, ("experiencia", 9): 1})
    c = _uno(evaluate([PABLO], [R_WEB_01], [previo]))
    assert c.nuevas_evidencias is False and c.score == 1


# ------------------------------------------------------------------ 4.11 (parte pura)


def test_rechazada_no_reaparece_sin_evidencia_nueva_relevante():
    previo = _existente(PROY, "rechazada", {("experiencia", 4): 1})
    daniel = HechoExperiencia(4, "proyecto", "Coordinación", ("gestion_de_proyectos",))
    extra_baja = HechoExperiencia(12, "proyecto", "Otra", ("gestion_de_proyectos",))  # declarada: 1 punto
    for hechos in ([daniel], [daniel, extra_baja]):
        c = _uno(evaluate(hechos, [R_PROY_01], [previo]), PROY)
        assert c.estado_inferencia == "rechazada" and c.congelada and not c.reabierta


def test_rechazada_se_reabre_con_evidencia_nueva_de_al_menos_2_puntos():
    previo = _existente(PROY, "rechazada", {("experiencia", 4): 1})
    daniel = HechoExperiencia(4, "proyecto", "Coordinación", ("gestion_de_proyectos",))
    verificada = HechoExperiencia(12, "certificacion", "Curso", ("gestion_de_proyectos",), True)
    c = _uno(evaluate([daniel, verificada], [R_PROY_01], [previo]), PROY)
    assert (c.estado_inferencia, c.nuevas_evidencias, c.reabierta, c.congelada) == ("pendiente", True, True, False)


def test_rechazada_se_reabre_si_una_evidencia_existente_pasa_a_verificada():
    previo = _existente(PROY, "rechazada", {("experiencia", 4): 1})
    ahora_verificada = HechoExperiencia(4, "proyecto", "Coordinación", ("gestion_de_proyectos",), True)
    c = _uno(evaluate([ahora_verificada], [R_PROY_01], [previo]), PROY)
    assert c.reabierta and c.estado_inferencia == "pendiente"


def test_rechazada_sin_evidencia_actual_desaparece():
    previo = _existente(PROY, "rechazada", {("experiencia", 4): 1})
    assert evaluate([], [R_PROY_01], [previo]) == []
