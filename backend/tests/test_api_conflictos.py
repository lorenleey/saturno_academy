"""Pruebas de conflictos declarada vs acreditada (tarea 4.15, RN-20)."""

from __future__ import annotations

from conftest import id_usuario, sql

DECL = "/api/v1/me/competencies/declared"
ACRED = "/api/v1/me/competencies/accredited"
PERFIL = "/api/v1/me/profile"


def _competencia(db_path, codigo):
    return sql(db_path, "SELECT id FROM competencia WHERE codigo = ?", (codigo,))[0][0]


def acreditar(db_path, estudiante: str, codigo: str, nivel):
    """Crea una acreditacion sintetica con su evidencia de competencia (como el seed)."""
    uid, cid = id_usuario(db_path, estudiante), _competencia(db_path, codigo)
    ce = sql(
        db_path,
        "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen, nivel) VALUES (?, ?, 'acreditada', ?) RETURNING id",
        (uid, cid, nivel),
    )[0][0]
    ev = sql(
        db_path,
        "INSERT INTO evidencia (estudiante_id, tipo_evidencia, subtipo, titulo, competencia_estudiante_id) "
        "VALUES (?, 'de_competencia', 'titulo', 'Titulo sintetico', ?) RETURNING id",
        (uid, ce),
    )[0][0]
    sql(db_path, "INSERT INTO acreditacion (competencia_estudiante_id, evidencia_id) VALUES (?, ?)", (ce, ev))
    return ce


def declarar(client, headers, db_path, codigo, nivel):
    r = client.post(DECL, headers=headers, json={"competencia_id": _competencia(db_path, codigo), "nivel": nivel})
    assert r.status_code == 201, r.text
    return r.json()


def _conflictos(db_path):
    return sql(db_path, "SELECT estado FROM conflicto_competencia")


def test_declarar_un_nivel_incompatible_con_una_acreditacion_crea_conflicto_pendiente(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    d = declarar(client, auth("Lucía"), db_path, "Desarrollo_Web", "basico")
    assert _conflictos(db_path) == [("pendiente",)]
    assert d["conflicto"]["estado"] == "pendiente"
    assert (d["conflicto"]["nivel_declarado"], d["conflicto"]["nivel_acreditado"]) == ("basico", "avanzado")


def test_ambos_datos_permanecen_visibles_y_sin_resolucion_automatica(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    h = auth("Lucía")
    declarar(client, h, db_path, "Desarrollo_Web", "basico")
    acred = client.get(ACRED, headers=h).json()["items"][0]
    decl = client.get(DECL, headers=h).json()["items"][0]
    assert (acred["nivel"], decl["nivel"]) == ("avanzado", "basico")
    assert acred["conflicto"]["id"] == decl["conflicto"]["id"]
    p = client.get(PERFIL, headers=h).json()
    assert len(p["conflictos"]) == 1 and p["conflictos"][0]["competencia"]["codigo"] == "Desarrollo_Web"


def test_mismo_nivel_no_es_conflicto(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "intermedio")
    d = declarar(client, auth("Lucía"), db_path, "Desarrollo_Web", "intermedio")
    assert _conflictos(db_path) == [] and d["conflicto"] is None


def test_sin_nivel_declarado_o_acreditado_no_es_comparable(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    acreditar(db_path, "Lucía", "Trabajo_en_Equipo", None)
    h = auth("Lucía")
    declarar(client, h, db_path, "Desarrollo_Web", None)  # sin nivel declarado
    declarar(client, h, db_path, "Trabajo_en_Equipo", "basico")  # acreditada sin nivel
    assert _conflictos(db_path) == []


def test_una_competencia_solo_acreditada_o_solo_declarada_no_genera_conflicto(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    declarar(client, auth("Lucía"), db_path, "Pensamiento_Critico", "basico")
    assert _conflictos(db_path) == []


def test_una_inferida_nunca_genera_conflicto(client, auth, db_path):
    h = auth("Pablo")  # tiene Desarrollo_Web inferida (sin nivel)
    acreditar(db_path, "Pablo", "Desarrollo_Web", "avanzado")
    assert _conflictos(db_path) == []
    declarar(client, h, db_path, "Desarrollo_Web", "avanzado")  # mismo nivel: tampoco
    assert _conflictos(db_path) == []
    assert client.get("/api/v1/me/competencies/inferred", headers=h).json()["items"][0]["estado_inferencia"] == "pendiente"


def test_una_acreditacion_sin_evidencia_de_competencia_no_cuenta(client, auth, db_path):
    uid, cid = id_usuario(db_path, "Lucía"), _competencia(db_path, "Desarrollo_Web")
    sql(db_path, "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen, nivel) VALUES (?, ?, 'acreditada', 'avanzado')", (uid, cid))
    declarar(client, auth("Lucía"), db_path, "Desarrollo_Web", "basico")
    assert _conflictos(db_path) == []


def test_modificar_el_nivel_declarado_crea_o_retira_el_conflicto(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    h = auth("Lucía")
    d = declarar(client, h, db_path, "Desarrollo_Web", "avanzado")
    assert _conflictos(db_path) == []
    r = client.put(f"{DECL}/{d['id']}", headers=h, json={"nivel": "basico"})
    assert r.json()["conflicto"]["estado"] == "pendiente" and _conflictos(db_path) == [("pendiente",)]
    r = client.put(f"{DECL}/{d['id']}", headers=h, json={"nivel": "avanzado"})
    assert r.json()["conflicto"] is None and _conflictos(db_path) == []


def test_eliminar_la_declarada_retira_el_conflicto_y_conserva_la_acreditada(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    h = auth("Lucía")
    d = declarar(client, h, db_path, "Desarrollo_Web", "basico")
    assert client.delete(f"{DECL}/{d['id']}", headers=h).status_code == 204
    assert _conflictos(db_path) == []
    assert len(client.get(ACRED, headers=h).json()["items"]) == 1


def test_marcar_revisado_no_resuelve_el_conflicto_ni_cambia_los_datos(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    h = auth("Lucía")
    d = declarar(client, h, db_path, "Desarrollo_Web", "basico")
    cid = d["conflicto"]["id"]
    r = client.post(f"/api/v1/me/conflicts/{cid}/mark-reviewed", headers=h)
    assert r.status_code == 200
    assert r.json()["estado"] == "revisado_por_estudiante" and r.json()["revisado_en"]
    assert (r.json()["nivel_declarado"], r.json()["nivel_acreditado"]) == ("basico", "avanzado")
    assert client.post(f"/api/v1/me/conflicts/{cid}/mark-reviewed", headers=h).status_code == 200  # idempotente
    assert client.get(DECL, headers=h).json()["items"][0]["nivel"] == "basico"
    assert client.get(ACRED, headers=h).json()["items"][0]["nivel"] == "avanzado"


def test_si_cambia_la_afirmacion_y_sigue_incompatible_vuelve_a_pendiente(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    h = auth("Lucía")
    d = declarar(client, h, db_path, "Desarrollo_Web", "basico")
    client.post(f"/api/v1/me/conflicts/{d['conflicto']['id']}/mark-reviewed", headers=h)
    r = client.put(f"{DECL}/{d['id']}", headers=h, json={"nivel": "intermedio"})
    assert r.json()["conflicto"]["estado"] == "pendiente" and r.json()["conflicto"]["revisado_en"] is None


def test_marcar_revisado_conflicto_ajeno_o_inexistente_da_404(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    d = declarar(client, auth("Lucía"), db_path, "Desarrollo_Web", "basico")
    cid = d["conflicto"]["id"]
    assert client.post(f"/api/v1/me/conflicts/{cid}/mark-reviewed", headers=auth("Marcos")).status_code == 404
    assert client.post("/api/v1/me/conflicts/99999/mark-reviewed", headers=auth("Lucía")).status_code == 404
    assert client.post(f"/api/v1/me/conflicts/{cid}/mark-reviewed", headers=auth("Mentor 1")).status_code == 403
    assert client.post(f"/api/v1/me/conflicts/{cid}/mark-reviewed").status_code == 401


def test_el_mentor_no_ve_las_declaradas_ni_el_conflicto(client, auth, db_path):
    acreditar(db_path, "Lucía", "Desarrollo_Web", "avanzado")
    declarar(client, auth("Lucía"), db_path, "Desarrollo_Web", "basico")
    r = client.get(f"/api/v1/mentor/students/{id_usuario(db_path, 'Lucía')}/summary", headers=auth("Mentor 1"))
    assert r.status_code == 200
    assert "basico" not in r.text and "conflicto" not in r.text
