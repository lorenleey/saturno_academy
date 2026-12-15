"""Propiedad de cierre del Bloque 4: invariante del estado PERSISTIDO de las inferencias.

Tras cualquier secuencia de acciones del estudiante (crear, editar, borrar experiencias,
anadir o quitar certificados, confirmar, rechazar, marcar como revisada):

- toda inferencia persistida conserva al menos una evidencia sustentante valida;
- su contenido (evidencias, score, confianza, explicacion) es coherente con las
  evidencias ACTUALES y el estado persistido es un punto fijo del motor;
- no hay inferencias de mas ni de menos, ni filas huerfanas;
- una rechazada nunca tiene ``nuevas_evidencias`` y no se reabre al quitar evidencia;
- los eventos nunca se pierden: solo pueden quedar desvinculados de la competencia;
- recalcular sobre el estado persistido no cambia nada (idempotencia).
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from app.db.connection import get_connection
from app.services import inference_service
from inferencia_invariantes import comprobar_invariantes, instantanea

ME = "/api/v1/me"
CFG = settings(max_examples=100, deadline=None)
TEMAS = [None, "desarrollo_web", "gestion_de_proyectos", "trabajo_en_equipo"]
TITULO = st.text(alphabet=st.characters(whitelist_categories=("L", "N")), min_size=1, max_size=12)

OPERACION = st.one_of(
    st.tuples(st.just("crear"), st.sampled_from(TEMAS), TITULO),
    st.tuples(st.just("editar"), st.integers(0, 10), st.sampled_from(TEMAS)),
    st.tuples(st.just("borrar"), st.integers(0, 10)),
    st.tuples(st.just("certificar"), st.integers(0, 10)),
    st.tuples(st.just("quitar_certificado"), st.integers(0, 10)),
    st.tuples(st.just("confirmar"), st.integers(0, 10)),
    st.tuples(st.just("rechazar"), st.integers(0, 10)),
    st.tuples(st.just("revisar"), st.integers(0, 10)),
)


def _aplicar(pbt, h, op):
    c = pbt.client
    experiencias = c.get(f"{ME}/experiences", headers=h, params={"limit": 200}).json()["items"]
    inferidas = c.get(f"{ME}/competencies/inferred", headers=h).json()["items"]
    nombre = op[0]
    if nombre == "crear":
        r = c.post(f"{ME}/experiences", headers=h, json={"tipo": "proyecto", "titulo": op[2], "temas": [op[1]] if op[1] else []})
        assert r.status_code == 201
    elif nombre in ("editar", "borrar", "certificar", "quitar_certificado") and experiencias:
        e = experiencias[op[1] % len(experiencias)]
        if nombre == "editar":
            r = c.put(f"{ME}/experiences/{e['id']}", headers=h, json={"tipo": e["tipo"], "titulo": e["titulo"], "temas": [op[2]] if op[2] else []})
            assert r.status_code == 200
        elif nombre == "borrar":
            assert c.delete(f"{ME}/experiences/{e['id']}", headers=h).status_code == 204
        elif nombre == "certificar":
            assert c.post(f"{ME}/experiences/{e['id']}/evidences", headers=h, json={"titulo": "Cert"}).status_code == 201
        elif e["evidencias"]:
            assert c.delete(f"{ME}/experiences/{e['id']}/evidences/{e['evidencias'][-1]['id']}", headers=h).status_code == 200
    elif nombre in ("confirmar", "rechazar", "revisar") and inferidas:
        i = inferidas[op[1] % len(inferidas)]
        accion = {"confirmar": "confirm", "rechazar": "reject", "revisar": "mark-reviewed"}[nombre]
        r = c.post(f"{ME}/competencies/inferred/{i['id']}/{accion}", headers=h)
        assert r.status_code in (200, 409)
    return nombre


def test_property_invariante_de_las_inferencias_persistidas(pbt):
    """Toda inferencia persistida conserva evidencia valida y es coherente con las evidencias actuales."""

    @CFG
    @given(estudiante=st.sampled_from(["Lucía", "Pablo", "Daniel"]), ops=st.lists(OPERACION, min_size=1, max_size=7))
    def propiedad(estudiante, ops):
        pbt.restaurar()
        uid, h = pbt.id(estudiante), pbt.headers(estudiante)
        # Las explicaciones sembradas a mano se normalizan en el primer recalculo (decision 6 del Bloque 4)
        conn = get_connection(pbt.db_path)
        try:
            inference_service.recalcular(conn, uid)
            conn.commit()
        finally:
            conn.close()
        comprobar_invariantes(pbt.db_path, uid)

        for op in ops:
            antes = instantanea(pbt.db_path, uid)
            rechazadas_antes = {i[0]: i for i in antes["inferidas"] if i[2] == "rechazada"}
            _aplicar(pbt, h, op)
            comprobar_invariantes(pbt.db_path, uid)
            despues = instantanea(pbt.db_path, uid)

            # Los eventos nunca se pierden ni cambian (solo pueden quedar desvinculados)
            previos = {e[0]: (e[2], e[3], e[4]) for e in antes["eventos"]}
            actuales = {e[0]: (e[2], e[3], e[4]) for e in despues["eventos"]}
            assert previos.items() <= actuales.items(), "se perdio o altero un evento"
            vinculados = {e[0] for e in despues["eventos"] if e[1] is not None}
            existentes = {i[0] for i in despues["inferidas"]}
            assert {e[1] for e in despues["eventos"] if e[1] is not None} <= existentes
            assert vinculados <= set(actuales)

            # Quitar evidencia nunca reabre una rechazada: sigue rechazada o desaparece
            if op[0] in ("borrar", "quitar_certificado"):
                for ident, fila in rechazadas_antes.items():
                    nueva = next((i for i in despues["inferidas"] if i[0] == ident), None)
                    assert nueva is None or nueva[2] == "rechazada"
                eventos_reapertura = lambda s: [e for e in s["eventos"] if e[2] == "reabierta_por_evidencia"]  # noqa: E731
                assert eventos_reapertura(despues) == eventos_reapertura(antes)

            # Idempotencia: recalcular sobre el estado persistido no cambia nada
            conn = get_connection(pbt.db_path)
            try:
                inference_service.recalcular(conn, uid)
                conn.commit()
            finally:
                conn.close()
            assert instantanea(pbt.db_path, uid) == despues, "el recalculo no es idempotente"

        # Una rechazada nunca llega a las fortalezas del mentor
        final = instantanea(pbt.db_path, uid)
        rechazadas = {i[1] for i in final["inferidas"] if i[2] == "rechazada"}
        vista = pbt.client.get(f"/api/v1/mentor/students/{uid}/summary", headers=pbt.headers("Mentor 1")).json()
        assert vista["fortalezas"] == [] or {f["estado"] for f in vista["fortalezas"]} <= {"inferida_confirmada", "acreditada"}
        codigos_rechazados = {r[0] for r in pbt.sql(
            "SELECT c.codigo FROM competencia c WHERE c.id IN (%s)" % ",".join("?" for _ in rechazadas), tuple(rechazadas))} if rechazadas else set()
        assert not ({f["competencia"]["codigo"] for f in vista["fortalezas"]} & codigos_rechazados)

    try:
        propiedad()
    finally:
        pbt.restaurar()
