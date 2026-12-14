"""Properties 18, 15 y 9: creditos coherentes, trazabilidad y acreditacion (3.13, 3.15, 3.19)."""

from __future__ import annotations

import sqlite3

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

CFG = settings(max_examples=100, deadline=None)

ESTUDIANTES = ["Lucía", "Marcos", "Sofía", "Daniel", "Elena", "Pablo", "Irene"]
ORIGENES = {"catalogo_oficial", "expediente_sintetico", "declarado", "autoevaluado", "inferido"}
TITULO = st.text(alphabet=st.characters(whitelist_categories=("L", "N")), min_size=1, max_size=30)


# --------------------------------------------------------------------------- Property 18


def test_property_18_coherencia_de_creditos_del_expediente(pbt):
    """**Property 18: Coherencia de créditos del expediente sintético**

    **Validates: Requirements 2.5, 2.6**
    """
    asignaturas = pbt.sql("SELECT id, ects, ects_estado FROM asignatura ORDER BY id")
    info = {i: (ects, estado) for i, ects, estado in asignaturas}
    irene = pbt.id("Irene")

    fila = st.tuples(
        st.sampled_from(sorted(info)),
        st.sampled_from(["aprobada", "suspensa", "cursando"]),
        st.integers(0, 100).map(lambda n: n / 10),
        st.sampled_from([3, 6, 9, 12]),  # creditos provisionales (solo si el ECTS no esta verificado)
    )

    @CFG
    @given(filas=st.lists(fila, max_size=20, unique_by=lambda f: f[0]))
    def propiedad(filas):
        pbt.sql("DELETE FROM matricula WHERE estudiante_id = ?", (irene,))
        esperado = 0
        notas = []
        for asig, estado, nota, provisional in filas:
            ects, ects_estado = info[asig]
            if ects_estado == "verificado":
                creditos, c_estado = ects, "coincide_catalogo"
            else:
                creditos, c_estado = provisional, "provisional_sintetico"
            pbt.sql(
                "INSERT INTO matricula (estudiante_id, asignatura_id, estado, nota, creditos, creditos_estado, fecha) "
                "VALUES (?, ?, ?, ?, ?, ?, '2024-06-30')",
                (irene, asig, estado, nota, creditos, c_estado),
            )
            if estado == "aprobada":
                esperado += creditos
                notas.append(nota)
        a = pbt.client.get("/api/v1/me/academic", headers=pbt.headers("Irene")).json()
        assert a["creditos_superados"] == esperado
        assert len(a["matriculas"]) == len(filas)
        for m in a["matriculas"]:
            ects, ects_estado = info[m["asignatura"]["id"]]
            if ects_estado == "verificado":
                assert m["creditos_estado"] == "coincide_catalogo" and m["creditos"] == ects
            else:
                assert m["creditos_estado"] == "provisional_sintetico"
        if notas:
            assert abs(a["nota_media"] - sum(notas) / len(notas)) <= 0.01
        else:
            assert a["nota_media"] is None

    try:
        propiedad()
    finally:
        pbt.sql("DELETE FROM matricula WHERE estudiante_id = ?", (irene,))


def test_property_18_el_esquema_rechaza_creditos_incoherentes(pbt):
    """Un expediente incoherente con el catalogo no se puede almacenar (RN-23)."""
    verificada = pbt.sql("SELECT id, ects FROM asignatura WHERE ects_estado = 'verificado' LIMIT 1")[0]
    with pytest.raises(sqlite3.IntegrityError):
        pbt.sql(
            "INSERT INTO matricula (estudiante_id, asignatura_id, estado, nota, creditos, creditos_estado) "
            "VALUES (?, ?, 'aprobada', 7, ?, 'coincide_catalogo')",
            (pbt.id("Irene"), verificada[0], verificada[1] + 3),
        )


# --------------------------------------------------------------------------- Property 15


def _datos(perfil: dict):
    for clave in (
        "experiencias", "competencias_declaradas", "competencias_acreditadas",
        "competencias_inferidas", "intereses", "objetivos", "necesidades_funcionales",
    ):
        yield from perfil[clave]
    yield from perfil["academico"]["matriculas"]
    for clave in ("disponibilidad", "preferencias_aprendizaje"):
        if perfil[clave] is not None:
            yield perfil[clave]


def test_property_15_trazabilidad_en_todo_dato(pbt):
    """**Property 15: Trazabilidad en todo dato**

    **Validates: Requirements 17.1, 17.2, 17.4, 2.2**
    """
    competencias = [r[0] for r in pbt.sql("SELECT id FROM competencia ORDER BY id")]
    operacion = st.one_of(
        st.tuples(st.just("experiencia"), TITULO, st.sampled_from(["laboral", "proyecto", "voluntariado", "certificacion"])),
        st.tuples(st.just("evidencia"), TITULO, st.integers(0, 50)),
        st.tuples(st.just("editar"), TITULO, st.integers(0, 50)),
        st.tuples(st.just("declarar"), st.sampled_from(competencias), st.sampled_from([None, "basico", "intermedio", "avanzado"])),
    )

    @CFG
    @given(estudiante=st.sampled_from(ESTUDIANTES), ops=st.lists(operacion, max_size=6))
    def propiedad(estudiante, ops):
        cab = pbt.headers(estudiante)
        modificadas: set[int] = set()
        for op in ops:
            if op[0] == "experiencia":
                r = pbt.client.post("/api/v1/me/experiences", headers=cab, json={"tipo": op[2], "titulo": op[1]})
                assert r.status_code == 201
            elif op[0] in ("evidencia", "editar"):
                lista = pbt.client.get("/api/v1/me/experiences", headers=cab, params={"limit": 200}).json()["items"]
                if not lista:
                    continue
                e = lista[op[2] % len(lista)]
                if op[0] == "evidencia":
                    r = pbt.client.post(f"/api/v1/me/experiences/{e['id']}/evidences", headers=cab, json={"titulo": op[1]})
                else:
                    r = pbt.client.put(f"/api/v1/me/experiences/{e['id']}", headers=cab, json={"tipo": e["tipo"], "titulo": op[1]})
                assert r.status_code in (200, 201)
                modificadas.add(e["id"])
            else:
                r = pbt.client.post("/api/v1/me/competencies/declared", headers=cab, json={"competencia_id": op[1], "nivel": op[2]})
                assert r.status_code in (201, 409)

        perfil = pbt.client.get("/api/v1/me/profile", headers=cab).json()
        for d in _datos(perfil):
            meta = d["meta"]
            assert meta["origen"] in ORIGENES
            assert isinstance(meta["creado_en"], str) and meta["creado_en"]
        for e in perfil["experiencias"]:
            if e["id"] in modificadas:
                assert e["meta"]["modificado_en"], "un dato modificado muestra su fecha de modificacion"
        for i in perfil["competencias_inferidas"]:
            assert i["meta"]["origen"] == "inferido"
            assert i["explicacion"].strip()
            assert i["estado_inferencia"] in {"pendiente", "confirmada", "rechazada"}
            assert i["meta"]["estado"] == i["estado_inferencia"]
            assert "nivel" not in i
            assert i["evidencias"], "una inferida siempre muestra sus evidencias sustentantes"
        for m in perfil["academico"]["matriculas"]:
            assert m["meta"]["origen"] == "expediente_sintetico"

    propiedad()


# --------------------------------------------------------------------------- Property 9


def test_property_9_solo_la_evidencia_de_competencia_acredita(pbt):
    """**Property 9: Solo la evidencia de competencia acredita**

    **Validates: Requirements 5.1, 5.3, 5.6, 5.7, 30.6, 30.7, 30.8, 3.7**
    """
    verificadas = [r[0] for r in pbt.sql("SELECT id FROM asignatura WHERE ects_estado = 'verificado' ORDER BY id")]
    competencias = [r[0] for r in pbt.sql("SELECT id FROM competencia ORDER BY id")]

    operacion = st.one_of(
        st.tuples(st.just("experiencia"), TITULO),
        st.tuples(st.just("evidencia"), TITULO, st.integers(0, 50)),
        st.tuples(st.just("declarar"), st.sampled_from(competencias), st.sampled_from([None, "basico", "avanzado"])),
        st.tuples(st.just("aprobar"), st.sampled_from(verificadas)),
    )

    @CFG
    @given(estudiante=st.sampled_from(["Lucía", "Sofía", "Marcos"]), ops=st.lists(operacion, min_size=1, max_size=6))
    def propiedad(estudiante, ops):
        cab = pbt.headers(estudiante)
        uid = pbt.id(estudiante)
        antes = pbt.client.get("/api/v1/me/competencies/accredited", headers=cab).json()
        acred_db_antes = pbt.sql(
            "SELECT COUNT(*) FROM competencia_estudiante WHERE estudiante_id = ? AND origen = 'acreditada'", (uid,)
        )[0][0]
        acreditaciones_antes = pbt.sql("SELECT COUNT(*) FROM acreditacion")[0][0]

        for op in ops:
            if op[0] == "experiencia":
                pbt.client.post("/api/v1/me/experiences", headers=cab, json={"tipo": "proyecto", "titulo": op[1]})
            elif op[0] == "evidencia":
                lista = pbt.client.get("/api/v1/me/experiences", headers=cab, params={"limit": 200}).json()["items"]
                if lista:
                    e = lista[op[2] % len(lista)]
                    r = pbt.client.post(f"/api/v1/me/experiences/{e['id']}/evidences", headers=cab, json={"titulo": op[1]})
                    # la evidencia de experiencia verifica la actividad...
                    assert r.json()["estado_verificacion"] == "verificada"
            elif op[0] == "declarar":
                pbt.client.post("/api/v1/me/competencies/declared", headers=cab, json={"competencia_id": op[1], "nivel": op[2]})
            else:
                # aprobar una asignatura (directamente en el expediente sintetico)
                ects = pbt.sql("SELECT ects FROM asignatura WHERE id = ?", (op[1],))[0][0]
                pbt.sql(
                    "INSERT OR IGNORE INTO matricula (estudiante_id, asignatura_id, estado, nota, creditos, creditos_estado, fecha) "
                    "VALUES (?, ?, 'aprobada', 9, ?, 'coincide_catalogo', '2025-01-30')",
                    (uid, op[1], ects),
                )

        # ...pero ninguna de esas acciones acredita competencias
        despues = pbt.client.get("/api/v1/me/competencies/accredited", headers=cab).json()
        assert [c["id"] for c in despues["items"]] == [c["id"] for c in antes["items"]]
        assert pbt.sql(
            "SELECT COUNT(*) FROM competencia_estudiante WHERE estudiante_id = ? AND origen = 'acreditada'", (uid,)
        )[0][0] == acred_db_antes
        assert pbt.sql("SELECT COUNT(*) FROM acreditacion")[0][0] == acreditaciones_antes
        for c in despues["items"]:
            assert c["evidencia"]["tipo_evidencia"] == "de_competencia"

        # Ninguna evidencia que no sea de competencia puede usarse como acreditacion
        no_competencia = pbt.sql(
            "SELECT id FROM evidencia WHERE estudiante_id = ? AND tipo_evidencia <> 'de_competencia'", (uid,)
        )
        destino = pbt.sql(
            "SELECT id FROM competencia_estudiante WHERE estudiante_id = ? LIMIT 1", (uid,)
        )
        if no_competencia and destino:
            with pytest.raises(sqlite3.IntegrityError):
                pbt.sql(
                    "INSERT INTO acreditacion (competencia_estudiante_id, evidencia_id) VALUES (?, ?)",
                    (destino[0][0], no_competencia[0][0]),
                )

    propiedad()
