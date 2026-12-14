"""Pruebas de los endpoints de catalogo (tareas 3.8 y 3.10)."""

from __future__ import annotations

import pytest

from conftest import id_usuario

BASE = "/api/v1/catalog"


@pytest.fixture()
def cab(client, db_path):
    def _cab(nombre="Lucía"):
        uid = id_usuario(db_path, nombre)
        t = client.post("/api/v1/auth/demo-login", json={"user_id": uid}).json()["access_token"]
        return {"Authorization": f"Bearer {t}"}

    return _cab


def _todas(client, cab, **params):
    r = client.get(f"{BASE}/subjects", params={"limit": 200, **params}, headers=cab())
    assert r.status_code == 200
    return r.json()


def test_catalogo_exige_autenticacion(client):
    assert client.get(f"{BASE}/degree").status_code == 401
    assert client.get(f"{BASE}/subjects").status_code == 401
    assert client.get(f"{BASE}/learning-outcomes").status_code == 401


def test_catalogo_lo_leen_estudiante_y_mentor(client, cab):
    assert client.get(f"{BASE}/degree", headers=cab("Lucía")).status_code == 200
    assert client.get(f"{BASE}/degree", headers=cab("Mentor 2")).status_code == 200


def test_degree(client, cab):
    g = client.get(f"{BASE}/degree", headers=cab()).json()
    assert g["ects_totales"] == 240
    assert g["origen_dato"] == "catalogo_oficial"
    assert g["fuente"]["codigo_fuente"] == "F1"
    assert g["estado_campos"]["ects_totales"] == "verificado"


def test_subjects_total_y_paginacion_por_defecto(client, cab):
    r = client.get(f"{BASE}/subjects", headers=cab()).json()
    assert r["total"] == 54  # 34 de 1o-3o + 20 solo-F4
    assert r["limit"] == 50 and r["offset"] == 0
    assert len(r["items"]) == 50
    resto = client.get(f"{BASE}/subjects", params={"offset": 50}, headers=cab()).json()
    assert len(resto["items"]) == 4


def test_subjects_limit_invalido_devuelve_422(client, cab):
    assert client.get(f"{BASE}/subjects", params={"limit": 0}, headers=cab()).status_code == 422
    assert client.get(f"{BASE}/subjects", params={"limit": 100000}, headers=cab()).status_code == 422


def test_semestre_1_incluye_la_anual_8805_y_tambien_semestre_2(client, cab):
    for semestre in (1, 2):
        codigos = {a["codigo"] for a in _todas(client, cab, semestre=semestre)["items"]}
        assert "8805" in codigos, f"8805 (anual) debe aparecer en el semestre {semestre}"
    s3 = {a["codigo"] for a in _todas(client, cab, semestre=3)["items"]}
    assert "8805" not in s3


def test_8805_es_anual_de_primero(client, cab):
    a = next(x for x in _todas(client, cab, curso=1)["items"] if x["codigo"] == "8805")
    assert (a["cuatrimestre"], a["semestre_inicio"], a["semestre_fin"]) == ("anual", 1, 2)


def test_filtros_curso_cuatrimestre_tipologia(client, cab):
    for a in _todas(client, cab, curso=2)["items"]:
        assert a["curso"] == 2
    for a in _todas(client, cab, cuatrimestre="anual")["items"]:
        assert a["cuatrimestre"] == "anual"
    for a in _todas(client, cab, tipologia="formacion_basica")["items"]:
        assert a["tipologia"] == "formacion_basica"


def test_filtro_invalido_devuelve_422(client, cab):
    assert client.get(f"{BASE}/subjects", params={"cuatrimestre": "3"}, headers=cab()).status_code == 422
    assert client.get(f"{BASE}/subjects", params={"curso": 9}, headers=cab()).status_code == 422


def test_parametro_con_inyeccion_sql_no_rompe(client, cab):
    r = client.get(f"{BASE}/subjects", params={"tipologia": "x' OR '1'='1"}, headers=cab())
    assert r.status_code == 422


def test_asignaturas_solo_f4_se_marcan_pendientes(client, cab):
    items = _todas(client, cab)["items"]
    f4 = [a for a in items if a["estado_campos"]["ects"] == "pendiente_de_verificar"]
    assert len(f4) == 20
    assert all(a["ects"] is None and a["codigo"] is None for a in f4)
    assert all(a["fuente"]["codigo_fuente"] == "F4" for a in f4)


def test_asignaturas_verificadas_1_a_3_suman_180_ects(client, cab):
    items = _todas(client, cab)["items"]
    verif = [a for a in items if a["estado_campos"]["ects"] == "verificado"]
    assert len(verif) == 34 and sum(a["ects"] for a in verif) == 180
    assert all(a["origen_dato"] == "catalogo_oficial" for a in items)


# ------------------------------------------------------------------- 3.10


def test_resultados_globales_con_comp1_pendiente(client, cab):
    r = client.get(f"{BASE}/learning-outcomes", headers=cab()).json()
    globales = {x["codigo"]: x for x in r["resultados_globales"]}
    assert len(globales) == 26
    assert globales["COMP1"]["estado"] == "pendiente_de_verificar"
    assert globales["COMP1"]["texto"] is None
    assert globales["CONT1"]["estado"] == "verificado" and globales["CONT1"]["texto"]
    assert all(x["fuente"]["codigo_fuente"] == "F2" for x in globales.values())


def test_8826_tiene_relacion_documentada_texto_identico(client, cab):
    r = client.get(
        f"{BASE}/learning-outcomes", params={"asignatura_codigo": "8826"}, headers=cab()
    ).json()
    items = r["relaciones"]["items"]
    assert items
    doc = [x for x in items if x["origen"] == "documentada"]
    assert doc
    for x in doc:
        assert x["metodo_vinculo"] == "texto_identico"
        assert x["fuente"]["tipo"] == "guia_docente"
        assert x["asignatura"]["codigo"] == "8826"


def test_relaciones_documentadas_son_52_y_solo_de_1o_y_2o(client, cab):
    r = client.get(
        f"{BASE}/learning-outcomes",
        params={"origen": "documentada", "limit": 200},
        headers=cab(),
    ).json()
    assert r["relaciones"]["total"] == 52
    codigos = {x["asignatura"]["codigo"] for x in r["relaciones"]["items"]}
    asig = {a["codigo"]: a for a in _todas(client, cab)["items"] if a["codigo"]}
    assert len(codigos) == 23
    assert all(asig[c]["curso"] in (1, 2) for c in codigos)


def test_asignatura_de_3o_no_tiene_relaciones_documentadas(client, cab):
    tercero = [a for a in _todas(client, cab, curso=3)["items"] if a["codigo"]]
    assert tercero
    for a in tercero:
        r = client.get(
            f"{BASE}/learning-outcomes",
            params={"asignatura_id": a["id"], "origen": "documentada"},
            headers=cab(),
        ).json()
        assert r["relaciones"]["total"] == 0, a["codigo"]


def test_resultados_propios_de_asignatura_se_distinguen_de_los_globales(client, cab):
    r = client.get(
        f"{BASE}/learning-outcomes", params={"asignatura_codigo": "8826", "limit": 200}, headers=cab()
    ).json()
    # Los resultados propios de la guia (5 en 8826) van aparte de los globales
    assert len(r["resultados_propios"]) == 5
    assert all(p["asignatura"]["codigo"] == "8826" and p["texto"] for p in r["resultados_propios"])
    assert all(p["fuente"]["tipo"] == "guia_docente" for p in r["resultados_propios"])
    assert len(r["resultados_globales"]) == 26
    todas = client.get(f"{BASE}/learning-outcomes", headers=cab()).json()
    assert {p["asignatura"]["codigo"] for p in todas["resultados_propios"]} == {"8805", "8807", "8826"}


def test_filtro_origen_invalido_devuelve_422(client, cab):
    assert client.get(f"{BASE}/learning-outcomes", params={"origen": "otra"}, headers=cab()).status_code == 422
