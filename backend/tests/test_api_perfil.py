"""Pruebas de /me/academic (3.12) y /me/profile (3.14)."""

from __future__ import annotations

from conftest import id_usuario, sql

ME = "/api/v1/me"


def test_academic_de_lucia_60_creditos_coincide_catalogo(client, auth):
    r = client.get(f"{ME}/academic", headers=auth("Lucía"))
    assert r.status_code == 200
    a = r.json()
    assert a["origen_dato"] == "expediente_sintetico"
    assert a["creditos_superados"] == 60
    assert a["nota_media"] == 7.5
    assert len(a["matriculas"]) == 11
    assert all(m["creditos_estado"] == "coincide_catalogo" for m in a["matriculas"])
    assert all(m["creditos"] == m["asignatura"]["ects"] for m in a["matriculas"])
    assert a["ultima_actualizacion"] == "2023-06-30"
    assert a["mensaje"] is None


def test_academic_de_marcos_y_elena(client, auth):
    assert client.get(f"{ME}/academic", headers=auth("Marcos")).json()["creditos_superados"] == 66
    elena = client.get(f"{ME}/academic", headers=auth("Elena")).json()
    assert elena["creditos_superados"] == 30
    assert elena["nota_media"] == 7.0


def test_academic_sin_expediente_informa_ausencia_sin_fabricar(client, auth):
    a = client.get(f"{ME}/academic", headers=auth("Pablo")).json()
    assert a["matriculas"] == []
    assert a["creditos_superados"] == 0
    assert a["nota_media"] is None
    assert a["ultima_actualizacion"] is None
    assert "No hay expediente" in a["mensaje"]


def test_academic_es_solo_lectura(client, auth):
    h = auth("Lucía")
    assert client.post(f"{ME}/academic", headers=h, json={}).status_code == 405
    assert client.put(f"{ME}/academic", headers=h, json={}).status_code == 405
    assert client.delete(f"{ME}/academic", headers=h).status_code == 405


def test_academic_solo_devuelve_el_expediente_propio(client, auth, db_path):
    # Mismo endpoint, distinto token: cada estudiante ve el suyo
    lucia = client.get(f"{ME}/academic", headers=auth("Lucía")).json()
    marcos = client.get(f"{ME}/academic", headers=auth("Marcos")).json()
    assert lucia["creditos_superados"] != marcos["creditos_superados"]
    # No hay forma de pedir el de otro: el endpoint no acepta un id
    assert client.get(f"{ME}/academic", params={"estudiante_id": id_usuario(db_path, "Marcos")},
                      headers=auth("Lucía")).json()["creditos_superados"] == 60


def test_creditos_superados_son_multiplos_de_3(client, auth):
    for nombre in ("Lucía", "Marcos", "Elena"):
        assert client.get(f"{ME}/academic", headers=auth(nombre)).json()["creditos_superados"] % 3 == 0


# ----------------------------------------------------------------- perfil


def _recorrer_datos(perfil: dict):
    """Todos los objetos de dato del perfil (los que deben llevar ``meta``)."""
    for clave in (
        "experiencias", "competencias_declaradas", "competencias_acreditadas",
        "competencias_inferidas", "intereses", "objetivos", "necesidades_funcionales",
    ):
        yield from perfil[clave]
    yield from perfil["academico"]["matriculas"]
    for clave in ("disponibilidad", "preferencias_aprendizaje"):
        if perfil[clave] is not None:
            yield perfil[clave]


def test_cada_dato_del_perfil_de_lucia_lleva_origen_y_creado_en(client, auth):
    p = client.get(f"{ME}/profile", headers=auth("Lucía")).json()
    datos = list(_recorrer_datos(p))
    assert datos
    for d in datos:
        assert d["meta"]["origen"] in {
            "catalogo_oficial", "expediente_sintetico", "declarado", "autoevaluado", "inferido"
        }
        assert d["meta"]["creado_en"]


def test_origen_del_expediente_y_de_la_disponibilidad(client, auth):
    p = client.get(f"{ME}/profile", headers=auth("Lucía")).json()
    assert {m["meta"]["origen"] for m in p["academico"]["matriculas"]} == {"expediente_sintetico"}
    assert p["disponibilidad"]["meta"]["origen"] == "declarado"
    assert p["disponibilidad"]["horas_semanales"] == 12
    assert p["disponibilidad"]["franjas"] == ["tardes"]


def test_historial_de_sofia_da_la_fecha_de_incorporacion_y_la_de_modificacion(client, auth):
    p = client.get(f"{ME}/profile", headers=auth("Sofía")).json()
    d = p["disponibilidad"]
    assert d["horas_semanales"] == 3  # valor actual (2024-09-10)
    assert d["meta"]["creado_en"] == "2024-01-15"  # primera version conservada
    assert d["meta"]["modificado_en"] == "2024-09-10"
    assert len(p["experiencias"]) == 3
    assert len(p["competencias_acreditadas"]) == 5


def test_pablo_inferida_pendiente_con_explicacion_y_sin_nivel(client, auth):
    p = client.get(f"{ME}/profile", headers=auth("Pablo")).json()
    assert len(p["competencias_inferidas"]) == 1
    i = p["competencias_inferidas"][0]
    assert i["competencia"]["codigo"] == "Desarrollo_Web"
    assert i["estado_inferencia"] == "pendiente"
    assert i["grado_confianza"] == "bajo"
    assert "nivel" not in i
    assert i["explicacion"] == "Inferida porque declaraste un proyecto web personal. Confianza bajo: 1 evidencia, 0 verificadas."
    assert i["meta"]["origen"] == "inferido"
    assert i["meta"]["estado"] == "pendiente"
    assert [e["titulo"] for e in i["evidencias"]] == ["Proyecto web personal"]
    assert p["experiencias"][0]["estado_verificacion"] == "declarada"
    assert p["experiencias"][0]["temas"] == ["desarrollo_web"]


def test_elena_perfil_vacio_con_ausencias_honestas(client, auth):
    p = client.get(f"{ME}/profile", headers=auth("Elena")).json()
    assert p["experiencias"] == [] and p["competencias_declaradas"] == []
    assert p["competencias_inferidas"] == [] and p["objetivos"] == []
    assert p["disponibilidad"] is None and p["preferencias_aprendizaje"] is None
    assert p["ausencias"]  # informa de lo que falta
    assert p["visibilidad"] == {
        "contexto_disponibilidad": False, "preferencias_aprendizaje": False,
        "necesidades_funcionales": False, "intereses": False,
    }


def test_irene_necesidades_del_catalogo_cerrado(client, auth):
    p = client.get(f"{ME}/profile", headers=auth("Irene")).json()
    assert [n["codigo"] for n in p["necesidades_funcionales"]] == ["objetivos_pequenos", "recordatorios_frecuentes"]
    assert all(set(n) == {"codigo", "etiqueta", "meta"} for n in p["necesidades_funcionales"])
    assert p["visibilidad"]["necesidades_funcionales"] is False


def test_disponibilidad_sin_etiquetas_negativas(client, auth):
    texto = client.get(f"{ME}/profile", headers=auth("Sofía")).text.lower()
    for palabra in ("limitada", "restringida", "bajo rendimiento", "limitado"):
        assert palabra not in texto


def test_perfil_requiere_estudiante(client, auth):
    assert client.get(f"{ME}/profile").status_code == 401
    assert client.get(f"{ME}/profile", headers=auth("Mentor 1")).status_code == 403
    assert client.get(f"{ME}/academic", headers=auth("Mentor 1")).status_code == 403


def test_visibilidad_activada_se_refleja_en_el_perfil(client, auth, db_path):
    sql(
        db_path,
        "INSERT INTO visibilidad_categoria (estudiante_id, categoria, visible_mentor) VALUES (?, 'intereses', 1)",
        (id_usuario(db_path, "Lucía"),),
    )
    v = client.get(f"{ME}/profile", headers=auth("Lucía")).json()["visibilidad"]
    assert v["intereses"] is True and v["necesidades_funcionales"] is False
