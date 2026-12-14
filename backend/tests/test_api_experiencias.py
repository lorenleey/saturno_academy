"""Pruebas de experiencias y evidencias (tarea 3.16)."""

from __future__ import annotations

from conftest import id_usuario, sql

EXP = "/api/v1/me/experiences"

NUEVA = {
    "tipo": "proyecto",
    "titulo": "Mi proyecto",
    "descripcion": "Descripción del proyecto",
    "fecha_inicio": "2024-01-01",
    "fecha_fin": "2024-03-01",
    "temas": [],
}


def test_experiencia_sin_evidencias_es_declarada(client, auth):
    r = client.post(EXP, headers=auth("Lucía"), json=NUEVA)
    assert r.status_code == 201
    e = r.json()
    assert e["estado_verificacion"] == "declarada"
    assert e["evidencias"] == []
    assert e["meta"]["origen"] == "declarado" and e["meta"]["creado_en"]
    assert e["meta"]["modificado_en"] is None


def test_anadir_evidencia_de_experiencia_la_pasa_a_verificada(client, auth):
    h = auth("Lucía")
    eid = client.post(EXP, headers=h, json=NUEVA).json()["id"]
    r = client.post(f"{EXP}/{eid}/evidences", headers=h, json={"titulo": "Certificado de participación"})
    assert r.status_code == 201
    e = r.json()
    assert e["estado_verificacion"] == "verificada"
    assert e["evidencias"][0]["tipo_evidencia"] == "de_experiencia"
    assert e["meta"]["modificado_en"] is not None


def test_quitar_la_ultima_evidencia_vuelve_a_declarada(client, auth):
    h = auth("Lucía")
    eid = client.post(EXP, headers=h, json=NUEVA).json()["id"]
    ev = client.post(f"{EXP}/{eid}/evidences", headers=h, json={"titulo": "Cert"}).json()["evidencias"][0]["id"]
    e = client.delete(f"{EXP}/{eid}/evidences/{ev}", headers=h).json()
    assert e["estado_verificacion"] == "declarada" and e["evidencias"] == []


def test_el_cliente_no_puede_fijar_estado_verificacion(client, auth):
    r = client.post(EXP, headers=auth("Lucía"), json={**NUEVA, "estado_verificacion": "verificada"})
    assert r.status_code == 422
    eid = client.post(EXP, headers=auth("Lucía"), json=NUEVA).json()["id"]
    r = client.put(f"{EXP}/{eid}", headers=auth("Lucía"), json={**NUEVA, "estado_verificacion": "verificada"})
    assert r.status_code == 422


def test_una_evidencia_de_experiencia_no_acredita(client, auth):
    h = auth("Lucía")
    eid = client.post(EXP, headers=h, json=NUEVA).json()["id"]
    client.post(f"{EXP}/{eid}/evidences", headers=h, json={"titulo": "Cert"})
    acred = client.get("/api/v1/me/competencies/accredited", headers=h).json()
    assert acred["items"] == []


def test_validaciones_de_entrada(client, auth):
    h = auth("Lucía")
    assert client.post(EXP, headers=h, json={**NUEVA, "tipo": "otro"}).status_code == 422
    assert client.post(EXP, headers=h, json={**NUEVA, "titulo": ""}).status_code == 422
    assert client.post(EXP, headers=h, json={**NUEVA, "titulo": "x" * 201}).status_code == 422
    assert client.post(EXP, headers=h, json={**NUEVA, "fecha_inicio": "2024-05-01", "fecha_fin": "2024-01-01"}).status_code == 422
    assert client.post(EXP, headers=h, json={**NUEVA, "fecha_inicio": "ayer"}).status_code == 422
    assert client.post(EXP, headers=h, json={**NUEVA, "temas": ["inventado"]}).status_code == 422
    assert client.post(EXP, headers=h, json={**NUEVA, "temas": ["desarrollo_web", "desarrollo_web"]}).status_code == 422


def test_temas_de_lista_cerrada(client, auth):
    e = client.post(EXP, headers=auth("Lucía"), json={**NUEVA, "temas": ["desarrollo_web", "trabajo_en_equipo"]}).json()
    assert e["temas"] == ["desarrollo_web", "trabajo_en_equipo"]


def test_listado_paginado_y_mensaje_de_ausencia(client, auth):
    vacio = client.get(EXP, headers=auth("Elena")).json()
    assert vacio["items"] == [] and vacio["total"] == 0 and vacio["mensaje"]
    h = auth("Sofía")
    r = client.get(EXP, headers=h, params={"limit": 2}).json()
    assert r["total"] == 3 and len(r["items"]) == 2 and r["limit"] == 2
    assert len(client.get(EXP, headers=h, params={"limit": 2, "offset": 2}).json()["items"]) == 1


def test_editar_registra_solo_fecha_y_categoria(client, auth, db_path):
    h = auth("Lucía")
    eid = client.post(EXP, headers=h, json=NUEVA).json()["id"]
    r = client.put(f"{EXP}/{eid}", headers=h, json={**NUEVA, "titulo": "Nuevo título"})
    assert r.status_code == 200
    assert r.json()["titulo"] == "Nuevo título"
    assert r.json()["meta"]["modificado_en"] is not None
    filas = sql(db_path, "SELECT categoria, usuario_id FROM registro_modificacion")
    assert filas == [("experiencias", id_usuario(db_path, "Lucía"))]
    # El valor anterior no se conserva en ninguna tabla de historial
    assert sql(db_path, "SELECT COUNT(*) FROM historial_version WHERE snapshot_json LIKE '%Mi proyecto%'")[0][0] == 0


def test_eliminar_experiencia_conserva_traza_minima_sin_contenido(client, auth, db_path):
    h = auth("Lucía")
    eid = client.post(EXP, headers=h, json={**NUEVA, "titulo": "Titulo secreto unico"}).json()["id"]
    client.post(f"{EXP}/{eid}/evidences", headers=h, json={"titulo": "Cert"})
    assert client.delete(f"{EXP}/{eid}", headers=h).status_code == 204
    assert client.get(EXP, headers=h).json()["total"] == 0
    assert sql(db_path, "SELECT categoria FROM registro_eliminacion") == [("experiencias",)]
    assert sql(db_path, "SELECT COUNT(*) FROM evidencia WHERE estudiante_id = ?", (id_usuario(db_path, "Lucía"),))[0][0] == 0
    assert sql(db_path, "SELECT COUNT(*) FROM experiencia_tema WHERE experiencia_id = ?", (eid,))[0][0] == 0


def test_no_se_puede_acceder_a_la_experiencia_de_otro_estudiante(client, auth, db_path):
    pablo_exp = sql(db_path, "SELECT id FROM experiencia WHERE estudiante_id = ?", (id_usuario(db_path, "Pablo"),))[0][0]
    h = auth("Lucía")
    assert client.put(f"{EXP}/{pablo_exp}", headers=h, json=NUEVA).status_code == 404
    assert client.delete(f"{EXP}/{pablo_exp}", headers=h).status_code == 404
    assert client.post(f"{EXP}/{pablo_exp}/evidences", headers=h, json={"titulo": "x"}).status_code == 404
    # La experiencia de Pablo sigue intacta
    assert sql(db_path, "SELECT COUNT(*) FROM experiencia WHERE id = ?", (pablo_exp,))[0][0] == 1


def test_inexistente_y_ajena_dan_la_misma_respuesta(client, auth, db_path):
    pablo_exp = sql(db_path, "SELECT id FROM experiencia WHERE estudiante_id = ?", (id_usuario(db_path, "Pablo"),))[0][0]
    h = auth("Lucía")
    ajena = client.delete(f"{EXP}/{pablo_exp}", headers=h)
    inexistente = client.delete(f"{EXP}/99999", headers=h)
    assert (ajena.status_code, ajena.content) == (inexistente.status_code, inexistente.content)


def test_evidencia_de_otra_experiencia_no_se_puede_borrar(client, auth):
    h = auth("Lucía")
    a = client.post(EXP, headers=h, json=NUEVA).json()["id"]
    b = client.post(EXP, headers=h, json=NUEVA).json()["id"]
    ev = client.post(f"{EXP}/{a}/evidences", headers=h, json={"titulo": "Cert"}).json()["evidencias"][0]["id"]
    assert client.delete(f"{EXP}/{b}/evidences/{ev}", headers=h).status_code == 404


def test_borrar_la_experiencia_que_sustenta_una_inferencia_limpia_la_inferencia(client, auth, db_path):
    """Una inferida sin evidencia sustentante no es valida: se retira con su soporte."""
    pablo = id_usuario(db_path, "Pablo")
    h = auth("Pablo")
    eid = client.get(EXP, headers=h).json()["items"][0]["id"]
    assert len(client.get("/api/v1/me/profile", headers=h).json()["competencias_inferidas"]) == 1
    assert client.delete(f"{EXP}/{eid}", headers=h).status_code == 204
    assert client.get("/api/v1/me/profile", headers=h).json()["competencias_inferidas"] == []
    assert sql(db_path, "SELECT COUNT(*) FROM competencia_estudiante WHERE estudiante_id = ?", (pablo,))[0][0] == 0
    assert sql(db_path, "SELECT COUNT(*) FROM inferencia_evidencia")[0][0] == 1  # solo la de Daniel


def test_requiere_estudiante(client, auth):
    assert client.get(EXP).status_code == 401
    assert client.post(EXP, json=NUEVA, headers=auth("Mentor 1")).status_code == 403
