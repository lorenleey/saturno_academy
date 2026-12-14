"""Pruebas de la autoevaluacion de resultados de aprendizaje (tarea 4.18, REQ-30 AC8)."""

from __future__ import annotations

from conftest import id_usuario, sql

ME = "/api/v1/me"


def _matricula(db_path, estudiante, codigo):
    return sql(
        db_path,
        "SELECT m.id FROM matricula m JOIN asignatura a ON a.id = m.asignatura_id WHERE m.estudiante_id = ? AND a.codigo = ?",
        (id_usuario(db_path, estudiante), codigo),
    )[0][0]


def _resultado_global_de(client, h, codigo_asignatura):
    r = client.get("/api/v1/catalog/learning-outcomes", params={"asignatura_codigo": codigo_asignatura, "limit": 200}, headers=h).json()
    return next(x["resultado"] for x in r["relaciones"]["items"] if x["resultado"]["ambito"] == "global")


def _url(matricula, ra):
    return f"{ME}/subjects/{matricula}/learning-outcomes/{ra}/self-assess"


def test_autoevaluar_no_cambia_las_acreditadas_ni_las_inferidas(client, auth, db_path):
    h = auth("Lucía")
    mat = _matricula(db_path, "Lucía", "8805")
    ra = _resultado_global_de(client, h, "8805")
    antes_acred = client.get(f"{ME}/competencies/accredited", headers=h).json()
    antes_inf = client.get(f"{ME}/competencies/inferred", headers=h).json()
    r = client.post(_url(mat, ra["id"]), headers=h)
    assert r.status_code == 201
    j = r.json()
    assert (j["origen"], j["ambito"], j["resultado_id"], j["codigo"]) == ("autoevaluado", "global", ra["id"], ra["codigo"])
    assert j["meta"]["origen"] == "autoevaluado" and "no es una acreditación" in j["nota"]
    assert client.get(f"{ME}/competencies/accredited", headers=h).json() == antes_acred
    assert client.get(f"{ME}/competencies/inferred", headers=h).json() == antes_inf
    # en la base: sin acreditacion ni competencia nueva
    assert sql(db_path, "SELECT COUNT(*) FROM acreditacion")[0][0] == 5  # solo las de Sofia
    assert sql(db_path, "SELECT COUNT(*) FROM competencia_estudiante WHERE estudiante_id = ?", (id_usuario(db_path, "Lucía"),))[0][0] == 0


def test_la_autoevaluacion_aparece_en_el_perfil_con_origen_autoevaluado(client, auth, db_path):
    h = auth("Lucía")
    ra = _resultado_global_de(client, h, "8805")
    client.post(_url(_matricula(db_path, "Lucía", "8805"), ra["id"]), headers=h)
    p = client.get(f"{ME}/profile", headers=h).json()
    assert [a["meta"]["origen"] for a in p["autoevaluaciones"]] == ["autoevaluado"]
    assert p["competencias_acreditadas"] == [] and p["competencias_inferidas"] == []


def test_autoevaluar_un_resultado_propio_de_la_guia(client, auth, db_path):
    h = auth("Lucía")
    mat = _matricula(db_path, "Lucía", "8805")
    propio = client.get("/api/v1/catalog/learning-outcomes", params={"asignatura_codigo": "8805"}, headers=h).json()["resultados_propios"][0]
    r = client.post(_url(mat, propio["id"]), params={"ambito": "asignatura"}, headers=h)
    assert r.status_code == 201 and r.json()["ambito"] == "asignatura" and r.json()["texto"] == propio["texto"]


def test_duplicado_da_409_y_borrar_lo_elimina(client, auth, db_path):
    h = auth("Lucía")
    mat = _matricula(db_path, "Lucía", "8805")
    ra = _resultado_global_de(client, h, "8805")["id"]
    assert client.post(_url(mat, ra), headers=h).status_code == 201
    assert client.post(_url(mat, ra), headers=h).status_code == 409
    assert client.delete(_url(mat, ra), headers=h).status_code == 204
    assert client.delete(_url(mat, ra), headers=h).status_code == 404
    assert client.get(f"{ME}/profile", headers=h).json()["autoevaluaciones"] == []
    assert sql(db_path, "SELECT categoria FROM registro_eliminacion") == [("autoevaluaciones",)]


def test_un_resultado_que_no_pertenece_a_la_asignatura_da_404(client, auth, db_path):
    h = auth("Lucía")
    mat_8805 = _matricula(db_path, "Lucía", "8805")
    otro = sql(db_path, "SELECT id FROM resultado_aprendizaje WHERE id NOT IN (SELECT resultado_id FROM relacion_asignatura_resultado WHERE asignatura_id = (SELECT asignatura_id FROM matricula WHERE id = ?) AND resultado_id IS NOT NULL) LIMIT 1", (mat_8805,))[0][0]
    assert client.post(_url(mat_8805, otro), headers=h).status_code == 404
    assert client.post(_url(mat_8805, 99999), headers=h).status_code == 404
    assert client.post(_url(mat_8805, 99999), params={"ambito": "asignatura"}, headers=h).status_code == 404


def test_la_matricula_de_otro_estudiante_da_404(client, auth, db_path):
    ra = _resultado_global_de(client, auth("Lucía"), "8805")["id"]
    mat_lucia = _matricula(db_path, "Lucía", "8805")
    assert client.post(_url(mat_lucia, ra), headers=auth("Marcos")).status_code == 404
    assert client.post(_url(99999, ra), headers=auth("Lucía")).status_code == 404
    assert sql(db_path, "SELECT COUNT(*) FROM autoevaluacion_resultado")[0][0] == 0


def test_ambito_invalido_da_422_y_el_mentor_recibe_403(client, auth, db_path):
    mat = _matricula(db_path, "Lucía", "8805")
    assert client.post(_url(mat, 1), params={"ambito": "otro"}, headers=auth("Lucía")).status_code == 422
    assert client.post(_url(mat, 1), headers=auth("Mentor 1")).status_code == 403
    assert client.post(_url(mat, 1)).status_code == 401


def test_el_mentor_no_ve_las_autoevaluaciones(client, auth, db_path):
    h = auth("Lucía")
    ra = _resultado_global_de(client, h, "8805")
    client.post(_url(_matricula(db_path, "Lucía", "8805"), ra["id"]), headers=h)
    r = client.get(f"/api/v1/mentor/students/{id_usuario(db_path, 'Lucía')}/summary", headers=auth("Mentor 1"))
    assert "autoevalua" not in r.text.lower() and ra["codigo"] not in r.text
    assert client.get(f"{ME}/mentor-view", headers=h).json() == r.json()


def test_autoevaluar_no_crea_inferencias_aunque_el_resultado_coincida_con_una_competencia(client, auth, db_path):
    h = auth("Pablo")  # Pablo no tiene expediente: sin matricula no se puede autoevaluar
    assert client.post(_url(1, 1), headers=h).status_code == 404
    assert [i["estado_inferencia"] for i in client.get(f"{ME}/competencies/inferred", headers=h).json()["items"]] == ["pendiente"]
