"""Properties 10 y 8 sobre el flujo completo de inferencias (tareas 4.10 y 4.14)."""

from __future__ import annotations

import dataclasses

from hypothesis import given, settings
from hypothesis import strategies as st

from app.inference.engine import (
    EstadoExistente,
    HechoExperiencia,
    Regla,
    evaluate,
)

CFG = settings(max_examples=100, deadline=None)
ME = "/api/v1/me"
TEMAS = [None, "desarrollo_web", "gestion_de_proyectos", "trabajo_en_equipo", "procesamiento_datos"]
TITULO = st.text(alphabet=st.characters(whitelist_categories=("L", "N")), min_size=1, max_size=15)
ORDEN_GRADO = {"bajo": 1, "medio": 2, "alto": 3}


def _experiencias(pbt, h):
    return pbt.client.get(f"{ME}/experiences", headers=h, params={"limit": 200}).json()["items"]


def _inferidas(pbt, h):
    return pbt.client.get(f"{ME}/competencies/inferred", headers=h).json()["items"]


def _puntos(i):
    return min(8, sum(e["puntos"] for e in i["evidencias"]))


# --------------------------------------------------------------------------- Property 10


def test_property_10_clasificacion_de_la_experiencia_y_efecto_de_la_verificacion(pbt):
    """**Property 10: Clasificación de la experiencia y efecto de la verificación**

    **Validates: Requirements 3.4, 3.5, 6.9**
    """
    operacion = st.one_of(
        st.tuples(st.just("crear"), st.sampled_from(TEMAS), TITULO),
        st.tuples(st.just("anadir"), st.integers(0, 20), TITULO),
        st.tuples(st.just("quitar"), st.integers(0, 20)),
    )

    @CFG
    @given(estudiante=st.sampled_from(["Lucía", "Pablo", "Daniel", "Marcos"]), ops=st.lists(operacion, min_size=1, max_size=8))
    def propiedad(estudiante, ops):
        pbt.restaurar()
        h = pbt.headers(estudiante)
        acreditadas = pbt.client.get(f"{ME}/competencies/accredited", headers=h).json()["items"]
        for op in ops:
            antes = {i["competencia"]["codigo"]: i for i in _inferidas(pbt, h)}
            lista = _experiencias(pbt, h)
            subida = False
            if op[0] == "crear":
                cuerpo = {"tipo": "proyecto", "titulo": op[2], "temas": [op[1]] if op[1] else []}
                assert pbt.client.post(f"{ME}/experiences", headers=h, json=cuerpo).status_code == 201
            elif lista and op[0] == "anadir":
                e = lista[op[1] % len(lista)]
                r = pbt.client.post(f"{ME}/experiences/{e['id']}/evidences", headers=h, json={"titulo": op[2]})
                assert r.status_code == 201
                subida = True
            elif lista and op[0] == "quitar":
                e = lista[op[1] % len(lista)]
                if e["evidencias"]:
                    pbt.client.delete(f"{ME}/experiences/{e['id']}/evidences/{e['evidencias'][0]['id']}", headers=h)

            # Clasificacion: verificada si y solo si tiene evidencias (REQ-03 AC4, AC5)
            for e in _experiencias(pbt, h):
                assert e["estado_verificacion"] == ("verificada" if e["evidencias"] else "declarada")
            # Verificar una experiencia nunca baja los puntos ni la confianza de una inferencia existente...
            despues = {i["competencia"]["codigo"]: i for i in _inferidas(pbt, h)}
            if subida:
                for codigo, previa in antes.items():
                    if codigo in despues:
                        assert _puntos(despues[codigo]) >= _puntos(previa)
                        assert ORDEN_GRADO[despues[codigo]["grado_confianza"]] >= ORDEN_GRADO[previa["grado_confianza"]]
            # ...y nunca acredita (REQ-06 AC9)
            assert pbt.client.get(f"{ME}/competencies/accredited", headers=h).json()["items"] == acreditadas
            for i in despues.values():
                assert i["estado_inferencia"] in {"pendiente", "confirmada", "rechazada"}
                assert "nivel" not in i
        n_acreditadas = pbt.sql(
            "SELECT COUNT(*) FROM competencia_estudiante WHERE origen = 'acreditada' AND estudiante_id = ?",
            (pbt.id(estudiante),),
        )[0][0]
        assert n_acreditadas == len(acreditadas)

    try:
        propiedad()
    finally:
        pbt.restaurar()


# --------------------------------------------------------------------------- Property 8


def test_property_8_rechazadas_fuera_de_las_fortalezas_y_sin_confirmacion_acreditada(pbt):
    """**Property 8: Rechazadas fuera del mapa y de las fortalezas**

    **Validates: Requirements 7.3, 15.3, 22.5**

    El mapa se construye en el Bloque 6; aqui se comprueba el contrato que lo alimenta:
    solo las acreditadas y las inferidas CONFIRMADAS llegan a las fortalezas del mentor.
    """
    operacion = st.one_of(
        st.tuples(st.just("crear"), st.sampled_from(TEMAS[1:]), st.booleans(), TITULO),
        st.tuples(st.just("confirmar"), st.integers(0, 10)),
        st.tuples(st.just("rechazar"), st.integers(0, 10)),
        st.tuples(st.just("revisar"), st.integers(0, 10)),
    )

    @CFG
    @given(estudiante=st.sampled_from(["Pablo", "Daniel", "Lucía"]), ops=st.lists(operacion, min_size=1, max_size=10))
    def propiedad(estudiante, ops):
        pbt.restaurar()
        h = pbt.headers(estudiante)
        for op in ops:
            if op[0] == "crear":
                r = pbt.client.post(f"{ME}/experiences", headers=h, json={"tipo": "proyecto", "titulo": op[3], "temas": [op[1]]})
                assert r.status_code == 201
                if op[2]:
                    pbt.client.post(f"{ME}/experiences/{r.json()['id']}/evidences", headers=h, json={"titulo": "Cert"})
            else:
                lista = _inferidas(pbt, h)
                if not lista:
                    continue
                i = lista[op[1] % len(lista)]
                accion = {"confirmar": "confirm", "rechazar": "reject", "revisar": "mark-reviewed"}[op[0]]
                r = pbt.client.post(f"{ME}/competencies/inferred/{i['id']}/{accion}", headers=h)
                esperado = 200 if (accion == "mark-reviewed" or i["estado_inferencia"] == "pendiente") else 409
                assert r.status_code == esperado

        inferidas = _inferidas(pbt, h)
        por_estado = {e: {i["competencia"]["codigo"] for i in inferidas if i["estado_inferencia"] == e}
                      for e in ("pendiente", "confirmada", "rechazada")}
        vista = pbt.client.get(f"/api/v1/mentor/students/{pbt.id(estudiante)}/summary", headers=pbt.headers("Mentor 1")).json()
        fortalezas = {f["competencia"]["codigo"] for f in vista["fortalezas"]}
        assert fortalezas == por_estado["confirmada"], "solo las confirmadas (no hay acreditadas en estos estudiantes)"
        assert not (fortalezas & por_estado["rechazada"])
        assert not (fortalezas & por_estado["pendiente"])
        assert all(f["estado"] == "inferida_confirmada" for f in vista["fortalezas"])
        # confirmar nunca acredita
        assert pbt.client.get(f"{ME}/competencies/accredited", headers=h).json()["items"] == []
        assert pbt.sql(
            "SELECT COUNT(*) FROM competencia_estudiante WHERE estudiante_id = ? AND origen = 'acreditada'", (pbt.id(estudiante),)
        )[0][0] == 0
        # la vista del estudiante coincide con la del mentor
        assert pbt.client.get(f"{ME}/mentor-view", headers=h).json() == vista

    try:
        propiedad()
    finally:
        pbt.restaurar()


def test_property_8_motor_una_rechazada_solo_reaparece_con_evidencia_nueva_de_2_o_mas_puntos():
    """Complemento a nivel de motor: la decision del estudiante se respeta salvo evidencia relevante nueva."""
    regla = Regla(1, 1, "experiencia", {"tema": "desarrollo_web"}, 1, 1)
    base = HechoExperiencia(1, "proyecto", "Web", ("desarrollo_web",), False)

    @CFG
    @given(extra=st.lists(st.tuples(st.booleans(), st.booleans()), max_size=4))
    def propiedad(extra):
        hechos = [base] + [
            HechoExperiencia(10 + i, "proyecto", f"Extra {i}", ("desarrollo_web",), verificada)
            for i, (verificada, _) in enumerate(extra)
        ]
        previo = EstadoExistente(1, "rechazada", False, {("experiencia", 1): 1})
        r = evaluate(hechos, [regla], [previo])
        hay_relevante = any(verificada for verificada, _ in extra)
        assert len(r) == 1
        if hay_relevante:
            assert r[0].estado_inferencia == "pendiente" and r[0].reabierta and r[0].nuevas_evidencias
        else:
            assert r[0].estado_inferencia == "rechazada" and r[0].congelada and not r[0].reabierta
        assert dataclasses.replace(r[0], reabierta=False) == dataclasses.replace(
            evaluate(hechos, [regla], [previo])[0], reabierta=False
        )

    propiedad()
