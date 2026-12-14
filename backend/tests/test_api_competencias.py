"""Pruebas de competencias declaradas (3.17) y acreditadas (3.18)."""

from __future__ import annotations

import sqlite3

import pytest

from conftest import id_usuario, sql

DECL = "/api/v1/me/competencies/declared"
ACRED = "/api/v1/me/competencies/accredited"


def _competencia_id(db_path, codigo):
    return sql(db_path, "SELECT id FROM competencia WHERE codigo = ?", (codigo,))[0][0]


def test_declarar_con_nivel_persiste_origen_declarada_y_nivel(client, auth, db_path):
    cid = _competencia_id(db_path, "Desarrollo_Web")
    r = client.post(DECL, headers=auth("Lucía"), json={"competencia_id": cid, "nivel": "intermedio"})
    assert r.status_code == 201
    d = r.json()
    assert d["nivel"] == "intermedio"
    assert d["meta"]["origen"] == "declarado" and d["meta"]["creado_en"]
    assert d["competencia"]["codigo"] == "Desarrollo_Web"
    fila = sql(db_path, "SELECT origen, nivel FROM competencia_estudiante WHERE id = ?", (d["id"],))[0]
    assert fila == ("declarada", "intermedio")


def test_declarar_sin_nivel(client, auth, db_path):
    r = client.post(DECL, headers=auth("Lucía"), json={"competencia_id": _competencia_id(db_path, "Trabajo_en_Equipo")})
    assert r.status_code == 201 and r.json()["nivel"] is None


def test_declarar_duplicada_da_409(client, auth, db_path):
    cid = _competencia_id(db_path, "Desarrollo_Web")
    h = auth("Lucía")
    assert client.post(DECL, headers=h, json={"competencia_id": cid}).status_code == 201
    r = client.post(DECL, headers=h, json={"competencia_id": cid})
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict"


def test_validaciones(client, auth, db_path):
    h = auth("Lucía")
    cid = _competencia_id(db_path, "Desarrollo_Web")
    assert client.post(DECL, headers=h, json={"competencia_id": 99999}).status_code == 422
    assert client.post(DECL, headers=h, json={"competencia_id": cid, "nivel": "experto"}).status_code == 422
    assert client.post(DECL, headers=h, json={"competencia_id": cid, "origen": "acreditada"}).status_code == 422
    assert client.post(DECL, headers=h, json={"competencia_id": 0}).status_code == 422


def test_el_cliente_no_puede_declarar_directamente_una_acreditada(client, auth, db_path):
    cid = _competencia_id(db_path, "Desarrollo_Web")
    h = auth("Lucía")
    client.post(DECL, headers=h, json={"competencia_id": cid, "nivel": "avanzado"})
    assert client.get(ACRED, headers=h).json()["items"] == []


def test_modificar_y_eliminar(client, auth, db_path):
    h = auth("Lucía")
    cid = _competencia_id(db_path, "Desarrollo_Web")
    did = client.post(DECL, headers=h, json={"competencia_id": cid, "nivel": "basico"}).json()["id"]
    r = client.put(f"{DECL}/{did}", headers=h, json={"nivel": "avanzado"})
    assert r.status_code == 200 and r.json()["nivel"] == "avanzado" and r.json()["meta"]["modificado_en"]
    assert client.delete(f"{DECL}/{did}", headers=h).status_code == 204
    assert client.get(DECL, headers=h).json()["items"] == []
    assert sql(db_path, "SELECT categoria FROM registro_modificacion") == [("competencias_declaradas",)]
    assert sql(db_path, "SELECT categoria FROM registro_eliminacion") == [("competencias_declaradas",)]


def test_listado_vacio_informa_ausencia(client, auth):
    r = client.get(DECL, headers=auth("Elena")).json()
    assert r["items"] == [] and r["mensaje"]


def test_no_se_puede_tocar_la_declarada_de_otro(client, auth, db_path):
    cid = _competencia_id(db_path, "Desarrollo_Web")
    did = client.post(DECL, headers=auth("Marcos"), json={"competencia_id": cid}).json()["id"]
    h = auth("Lucía")
    assert client.put(f"{DECL}/{did}", headers=h, json={"nivel": "basico"}).status_code == 404
    assert client.delete(f"{DECL}/{did}", headers=h).status_code == 404


def test_no_se_pueden_editar_por_aqui_las_acreditadas_ni_inferidas(client, auth, db_path):
    h = auth("Sofía")
    acreditada = sql(db_path, "SELECT id FROM competencia_estudiante WHERE origen='acreditada' LIMIT 1")[0][0]
    assert client.put(f"{DECL}/{acreditada}", headers=h, json={"nivel": "basico"}).status_code == 404
    assert client.delete(f"{DECL}/{acreditada}", headers=h).status_code == 404
    inferida = sql(db_path, "SELECT id FROM competencia_estudiante WHERE origen='inferida' LIMIT 1")[0][0]
    assert client.delete(f"{DECL}/{inferida}", headers=auth("Pablo")).status_code == 404


# ------------------------------------------------------------------ acreditadas


def test_estudiante_sin_acreditadas_recibe_lista_vacia_con_mensaje(client, auth):
    r = client.get(ACRED, headers=auth("Lucía"))
    assert r.status_code == 200
    j = r.json()
    assert j["items"] == [] and j["mensaje"] and j["evidencias_academicas"] == []


def test_sofia_tiene_5_acreditadas_con_evidencia_de_competencia(client, auth):
    j = client.get(ACRED, headers=auth("Sofía")).json()
    assert len(j["items"]) == 5 and j["mensaje"] is None
    for c in j["items"]:
        assert c["evidencia"]["tipo_evidencia"] == "de_competencia"
        assert c["evidencia"]["subtipo"] in {
            "certificado_aprovechamiento_con_evaluacion", "titulo", "certificacion_externa_verificable"
        }
        assert c["fecha_obtencion"]
        assert c["meta"]["estado"] == "acreditada"


def test_aprobar_asignaturas_no_genera_acreditadas(client, auth):
    # Lucia tiene 11 asignaturas aprobadas y ninguna acreditacion
    h = auth("Lucía")
    assert client.get("/api/v1/me/academic", headers=h).json()["creditos_superados"] == 60
    assert client.get(ACRED, headers=h).json()["items"] == []


def test_una_acreditada_sin_acreditacion_no_se_lista(client, auth, db_path):
    sofia = id_usuario(db_path, "Sofía")
    cid = _competencia_id(db_path, "Pensamiento_Critico")
    sql(db_path, "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen) VALUES (?, ?, 'acreditada')", (sofia, cid))
    assert len(client.get(ACRED, headers=auth("Sofía")).json()["items"]) == 5


def test_la_evidencia_academica_va_por_separado(client, auth, db_path):
    lucia = id_usuario(db_path, "Lucía")
    mat = sql(db_path, "SELECT id FROM matricula WHERE estudiante_id = ? LIMIT 1", (lucia,))[0][0]
    sql(db_path, "INSERT INTO evidencia (estudiante_id, tipo_evidencia, titulo, matricula_id) VALUES (?, 'academica', 'Nota de Programación', ?)", (lucia, mat))
    j = client.get(ACRED, headers=auth("Lucía")).json()
    assert j["items"] == []
    assert [e["titulo"] for e in j["evidencias_academicas"]] == ["Nota de Programación"]


def test_solo_una_evidencia_de_competencia_puede_acreditar_en_la_base(db_path):
    lucia = id_usuario(db_path, "Lucía")
    cid = _competencia_id(db_path, "Resolucion_de_Problemas")
    sql(db_path, "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen) VALUES (?, ?, 'acreditada')", (lucia, cid))
    ce = sql(db_path, "SELECT id FROM competencia_estudiante WHERE estudiante_id = ? AND origen='acreditada'", (lucia,))[0][0]
    exp = sql(db_path, "INSERT INTO experiencia (estudiante_id, tipo, titulo) VALUES (?, 'proyecto', 'x') RETURNING id", (lucia,))[0][0]
    ev = sql(db_path, "INSERT INTO evidencia (estudiante_id, tipo_evidencia, titulo, experiencia_id) VALUES (?, 'de_experiencia', 'Cert', ?) RETURNING id", (lucia, exp))[0][0]
    with pytest.raises(sqlite3.IntegrityError):
        sql(db_path, "INSERT INTO acreditacion (competencia_estudiante_id, evidencia_id) VALUES (?, ?)", (ce, ev))


def test_requiere_estudiante(client, auth):
    assert client.get(ACRED).status_code == 401
    assert client.get(ACRED, headers=auth("Mentor 1")).status_code == 403
    assert client.get(DECL, headers=auth("Mentor 1")).status_code == 403
