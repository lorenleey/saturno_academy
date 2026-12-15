"""Pruebas del servicio e endpoints de inferencias (tareas 4.9, 4.11, 4.12 y 4.13)."""

from __future__ import annotations

from conftest import id_usuario, sql

ME = "/api/v1/me"
INF = f"{ME}/competencies/inferred"
EXP = f"{ME}/experiences"


def _inferidas(client, headers):
    return client.get(INF, headers=headers).json()["items"]


def _de(client, headers, codigo):
    return next((i for i in _inferidas(client, headers) if i["competencia"]["codigo"] == codigo), None)


def _nueva_exp(client, headers, titulo, tema, **extra):
    r = client.post(EXP, headers=headers, json={"tipo": "proyecto", "titulo": titulo, "temas": [tema], **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _certificar(client, headers, experiencia_id):
    r = client.post(f"{EXP}/{experiencia_id}/evidences", headers=headers, json={"titulo": "Certificado de participación"})
    assert r.status_code == 201, r.text


# ------------------------------------------------------------------ 4.12


def test_crear_experiencia_con_tema_genera_inferida_pendiente(client, auth, db_path):
    h = auth("Lucía")
    assert _inferidas(client, h) == []
    _nueva_exp(client, h, "Mi sitio web", "desarrollo_web")
    i = _de(client, h, "Desarrollo_Web")
    assert i is not None
    assert (i["estado_inferencia"], i["grado_confianza"], i["nuevas_evidencias"]) == ("pendiente", "bajo", False)
    assert i["explicacion"] == "Inferida porque declaraste mi sitio web. Confianza bajo: 1 evidencia, 0 verificadas."
    fila = sql(db_path, "SELECT origen, estado_inferencia, score, nivel FROM competencia_estudiante WHERE estudiante_id = ?", (id_usuario(db_path, "Lucía"),))
    assert fila == [("inferida", "pendiente", 1, None)]


def test_la_inferida_nunca_lleva_nivel_de_dominio(client, auth):
    h = auth("Lucía")
    _nueva_exp(client, h, "Sitio", "desarrollo_web")
    assert "nivel" not in _de(client, h, "Desarrollo_Web")


def test_sin_tema_no_hay_inferencia(client, auth):
    h = auth("Lucía")
    client.post(EXP, headers=h, json={"tipo": "proyecto", "titulo": "Sin tema"})
    assert _inferidas(client, h) == []


def test_las_inferidas_solo_salen_de_reglas_existentes(client, auth):
    h = auth("Lucía")
    for tema in ("desarrollo_web", "gestion_de_proyectos", "aprendizaje_automatico", "procesamiento_datos", "trabajo_en_equipo"):
        _nueva_exp(client, h, f"Exp {tema}", tema)
    codigos = {i["competencia"]["codigo"] for i in _inferidas(client, h)}
    assert codigos == {"Desarrollo_Web", "Gestión_de_proyectos", "Aprendizaje_Automatico", "Procesamiento_Datos", "Trabajo_en_Equipo"}


def test_una_experiencia_sin_regla_asociada_no_inventa_competencias(client, auth, db_path):
    h = auth("Lucía")
    exp = _nueva_exp(client, h, "Sitio", "desarrollo_web")
    assert len(_inferidas(client, h)) == 1
    # Si la regla se desactiva, la siguiente evaluacion ya no puede sostener la inferencia
    sql(db_path, "UPDATE regla_inferencia SET activa = 0")
    client.put(f"{EXP}/{exp}", headers=h, json={"tipo": "proyecto", "titulo": "Sitio", "temas": []})
    assert _inferidas(client, h) == []


def test_dos_experiencias_del_mismo_tema_no_duplican_la_competencia(client, auth, db_path):
    h = auth("Lucía")
    _nueva_exp(client, h, "Web uno", "desarrollo_web")
    _nueva_exp(client, h, "Web dos", "desarrollo_web")
    items = [i for i in _inferidas(client, h) if i["competencia"]["codigo"] == "Desarrollo_Web"]
    assert len(items) == 1 and items[0]["grado_confianza"] == "bajo"
    assert len(items[0]["evidencias"]) == 2


def test_ver_el_perfil_no_recalcula_ni_cambia_los_seeds(client, auth):
    i = client.get(f"{ME}/profile", headers=auth("Pablo")).json()["competencias_inferidas"][0]
    assert i["explicacion"] == "Inferida porque declaraste un proyecto web personal. Confianza bajo: 1 evidencia, 0 verificadas."
    d = client.get(INF, headers=auth("Daniel")).json()["items"][0]
    assert (d["estado_inferencia"], d["grado_confianza"]) == ("pendiente", "bajo")


def test_el_recalculo_de_pablo_sin_cambios_reproduce_su_inferencia_sembrada(client, auth, db_path):
    """Editar la experiencia de Pablo sin tocar su tema da exactamente la inferencia del seed."""
    h = auth("Pablo")
    exp = client.get(EXP, headers=h).json()["items"][0]
    r = client.put(f"{EXP}/{exp['id']}", headers=h, json={"tipo": exp["tipo"], "titulo": exp["titulo"], "temas": exp["temas"]})
    assert r.status_code == 200
    i = _de(client, h, "Desarrollo_Web")
    assert i["explicacion"] == "Inferida porque declaraste un proyecto web personal. Confianza bajo: 1 evidencia, 0 verificadas."
    assert (i["estado_inferencia"], i["grado_confianza"], i["nuevas_evidencias"]) == ("pendiente", "bajo", False)
    assert len(sql(db_path, "SELECT id FROM competencia_estudiante WHERE estudiante_id = ? AND origen = 'inferida'", (id_usuario(db_path, "Pablo"),))) == 1


# ------------------------------------------------------------------ 4.9 Escenario G


def test_escenario_g_pablo_pasa_de_bajo_a_medio_sin_acreditar(client, auth, db_path):
    h = auth("Pablo")
    inicial = _de(client, h, "Desarrollo_Web")
    assert (inicial["grado_confianza"], inicial["nuevas_evidencias"]) == ("bajo", False)
    acreditadas_antes = client.get(f"{ME}/competencies/accredited", headers=h).json()["items"]

    bootcamp = _nueva_exp(client, h, "Bootcamp de desarrollo web", "desarrollo_web")
    intermedio = _de(client, h, "Desarrollo_Web")
    assert intermedio["grado_confianza"] == "bajo"  # 1 + 1 = 2 puntos
    assert intermedio["nuevas_evidencias"] is True

    _certificar(client, h, bootcamp)
    i = _de(client, h, "Desarrollo_Web")
    fila = sql(db_path, "SELECT score FROM competencia_estudiante WHERE id = ?", (i["id"],))[0][0]
    assert fila == 3
    assert (i["grado_confianza"], i["estado_inferencia"], i["nuevas_evidencias"]) == ("medio", "pendiente", True)
    assert i["explicacion"] == (
        "Inferida porque declaraste un proyecto web personal y verificaste un bootcamp de desarrollo web. "
        "Confianza medio: 2 evidencias, 1 verificada."
    )
    assert [e["titulo"] for e in i["evidencias"]] == ["Proyecto web personal", "Bootcamp de desarrollo web"]
    assert [e["puntos"] for e in i["evidencias"]] == [1, 2]
    # el certificado de participacion NO acredita
    assert client.get(f"{ME}/competencies/accredited", headers=h).json()["items"] == acreditadas_antes
    assert sql(db_path, "SELECT COUNT(*) FROM competencia_estudiante WHERE estudiante_id = ? AND origen = 'acreditada'", (id_usuario(db_path, "Pablo"),))[0][0] == 0


def test_verificar_la_propia_experiencia_sube_los_puntos_pero_no_acredita(client, auth):
    h = auth("Pablo")
    exp = client.get(EXP, headers=h).json()["items"][0]["id"]
    _certificar(client, h, exp)
    i = _de(client, h, "Desarrollo_Web")
    assert i["evidencias"][0]["puntos"] == 2 and i["nuevas_evidencias"] is True
    assert client.get(f"{ME}/competencies/accredited", headers=h).json()["items"] == []


def test_quitar_el_certificado_baja_los_puntos_sin_marcar_nuevas_evidencias(client, auth):
    h = auth("Pablo")
    exp = client.get(EXP, headers=h).json()["items"][0]["id"]
    _certificar(client, h, exp)
    client.post(f"{INF}/{_de(client, h, 'Desarrollo_Web')['id']}/mark-reviewed", headers=h)
    ev = client.get(EXP, headers=h).json()["items"][0]["evidencias"][0]["id"]
    assert client.delete(f"{EXP}/{exp}/evidences/{ev}", headers=h).status_code == 200
    i = _de(client, h, "Desarrollo_Web")
    assert i["evidencias"][0]["puntos"] == 1 and i["nuevas_evidencias"] is False


def test_una_confirmada_se_conserva_pero_pide_revision_con_evidencia_nueva(client, auth):
    h = auth("Pablo")
    ident = _de(client, h, "Desarrollo_Web")["id"]
    assert client.post(f"{INF}/{ident}/confirm", headers=h).status_code == 200
    _certificar(client, h, client.get(EXP, headers=h).json()["items"][0]["id"])
    i = _de(client, h, "Desarrollo_Web")
    assert (i["estado_inferencia"], i["nuevas_evidencias"]) == ("confirmada", True)
    r = client.post(f"{INF}/{ident}/mark-reviewed", headers=h)
    assert r.status_code == 200 and r.json()["nuevas_evidencias"] is False
    assert r.json()["estado_inferencia"] == "confirmada"
    # idempotente
    assert client.post(f"{INF}/{ident}/mark-reviewed", headers=h).status_code == 200


# ------------------------------------------------------------------ 4.13


def test_listar_incluye_explicacion_confianza_y_evidencias(client, auth):
    r = client.get(INF, headers=auth("Pablo"))
    assert r.status_code == 200
    i = r.json()["items"][0]
    assert set(i) >= {"explicacion", "grado_confianza", "evidencias", "estado_inferencia", "meta"}
    assert i["evidencias"][0]["titulo"] == "Proyecto web personal"
    assert "nivel" not in i


def test_listado_vacio_informa_ausencia_de_evidencias(client, auth):
    j = client.get(INF, headers=auth("Elena")).json()
    assert j["items"] == [] and "evidencias suficientes" in j["mensaje"]


def test_confirmar_cambia_estado_registra_evento_y_no_acredita(client, auth, db_path):
    h = auth("Pablo")
    ident = _de(client, h, "Desarrollo_Web")["id"]
    r = client.post(f"{INF}/{ident}/confirm", headers=h)
    assert r.status_code == 200 and r.json()["estado_inferencia"] == "confirmada"
    assert r.json()["meta"]["estado"] == "confirmada" and r.json()["meta"]["origen"] == "inferido"
    eventos = sql(db_path, "SELECT accion, usuario_id FROM inferencia_evento WHERE competencia_estudiante_id = ?", (ident,))
    assert eventos == [("confirmada", id_usuario(db_path, "Pablo"))]
    assert client.get(f"{ME}/competencies/accredited", headers=h).json()["items"] == []
    assert sql(db_path, "SELECT origen FROM competencia_estudiante WHERE id = ?", (ident,)) == [("inferida",)]
    assert sql(db_path, "SELECT COUNT(*) FROM acreditacion WHERE competencia_estudiante_id = ?", (ident,))[0][0] == 0


def test_daniel_rechaza_y_la_segunda_llamada_da_409(client, auth, db_path):
    h = auth("Daniel")
    ident = _de(client, h, "Gestión_de_proyectos")["id"]
    r = client.post(f"{INF}/{ident}/reject", headers=h)
    assert r.status_code == 200 and r.json()["estado_inferencia"] == "rechazada"
    r2 = client.post(f"{INF}/{ident}/reject", headers=h)
    assert r2.status_code == 409 and r2.json()["error"]["code"] == "conflict"
    assert sql(db_path, "SELECT accion FROM inferencia_evento WHERE competencia_estudiante_id = ?", (ident,)) == [("rechazada",)]


def test_no_se_puede_confirmar_una_rechazada_ni_rechazar_una_confirmada(client, auth):
    h = auth("Daniel")
    ident = _de(client, h, "Gestión_de_proyectos")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)
    assert client.post(f"{INF}/{ident}/confirm", headers=h).status_code == 409
    hp = auth("Pablo")
    p = _de(client, hp, "Desarrollo_Web")["id"]
    client.post(f"{INF}/{p}/confirm", headers=hp)
    assert client.post(f"{INF}/{p}/reject", headers=hp).status_code == 409
    assert client.post(f"{INF}/{p}/confirm", headers=hp).status_code == 409


def test_confirmar_o_rechazar_la_inferida_de_otro_estudiante_da_404(client, auth):
    pablo = _de(client, auth("Pablo"), "Desarrollo_Web")["id"]
    h = auth("Lucía")
    for accion in ("confirm", "reject", "mark-reviewed"):
        assert client.post(f"{INF}/{pablo}/{accion}", headers=h).status_code == 404
    assert client.post(f"{INF}/99999/confirm", headers=h).status_code == 404
    assert _de(client, auth("Pablo"), "Desarrollo_Web")["estado_inferencia"] == "pendiente"


def test_no_se_puede_confirmar_una_competencia_declarada_ni_acreditada(client, auth, db_path):
    sofia = auth("Sofía")
    acreditada = sql(db_path, "SELECT id FROM competencia_estudiante WHERE origen = 'acreditada' AND estudiante_id = ?", (id_usuario(db_path, "Sofía"),))[0][0]
    assert client.post(f"{INF}/{acreditada}/confirm", headers=sofia).status_code == 404


def test_las_rutas_de_inferencias_exigen_estudiante(client, auth):
    ident = 1
    assert client.get(INF).status_code == 401
    assert client.post(f"{INF}/{ident}/confirm", headers=auth("Mentor 1")).status_code == 403
    assert client.get(INF, headers=auth("Mentor 1")).status_code == 403


def test_el_mentor_no_recibe_inferencias_pendientes_ni_rechazadas_y_si_las_confirmadas(client, auth, db_path):
    pablo_id = id_usuario(db_path, "Pablo")
    daniel_id = id_usuario(db_path, "Daniel")
    resumen = lambda eid: client.get(f"/api/v1/mentor/students/{eid}/summary", headers=auth("Mentor 1")).json()  # noqa: E731
    assert resumen(pablo_id)["fortalezas"] == [] and resumen(daniel_id)["fortalezas"] == []
    # rechazada: sigue fuera
    d = _de(client, auth("Daniel"), "Gestión_de_proyectos")["id"]
    client.post(f"{INF}/{d}/reject", headers=auth("Daniel"))
    assert resumen(daniel_id)["fortalezas"] == []
    # confirmada: aparece etiquetada como inferida confirmada, no como acreditada
    p = _de(client, auth("Pablo"), "Desarrollo_Web")["id"]
    client.post(f"{INF}/{p}/confirm", headers=auth("Pablo"))
    f = resumen(pablo_id)["fortalezas"]
    assert [(x["competencia"]["codigo"], x["estado"]) for x in f] == [("Desarrollo_Web", "inferida_confirmada")]
    assert "nivel" not in f[0] or f[0]["nivel"] is None


def test_si_la_inferencia_ya_no_tiene_evidencia_se_elimina(client, auth, db_path):
    h = auth("Pablo")
    exp = client.get(EXP, headers=h).json()["items"][0]["id"]
    client.delete(f"{EXP}/{exp}", headers=h)
    assert _inferidas(client, h) == []
    assert sql(db_path, "SELECT COUNT(*) FROM inferencia_evidencia WHERE competencia_estudiante_id NOT IN (SELECT id FROM competencia_estudiante)")[0][0] == 0


def test_cambiar_el_tema_de_la_experiencia_actualiza_o_retira_la_inferencia(client, auth):
    h = auth("Pablo")
    exp = client.get(EXP, headers=h).json()["items"][0]
    client.put(f"{EXP}/{exp['id']}", headers=h, json={"tipo": exp["tipo"], "titulo": exp["titulo"], "temas": ["trabajo_en_equipo"]})
    codigos = [i["competencia"]["codigo"] for i in _inferidas(client, h)]
    assert codigos == ["Trabajo_en_Equipo"]


# ------------------------------------------------------------------ 4.11 Escenario C


def test_daniel_rechazada_no_vuelve_sin_evidencia_nueva_relevante(client, auth, db_path):
    h = auth("Daniel")
    ident = _de(client, h, "Gestión_de_proyectos")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)

    # evidencia nueva de poca relevancia (declarada, 1 punto): no reabre
    _nueva_exp(client, h, "Otro proyecto menor", "gestion_de_proyectos")
    i = _de(client, h, "Gestión_de_proyectos")
    assert i["id"] == ident and i["estado_inferencia"] == "rechazada"
    assert [x for x in _inferidas(client, h) if x["estado_inferencia"] == "pendiente"] == []
    # Lo que se congela es la decision, no el contenido: la evidencia menor SI se registra
    assert len(i["evidencias"]) == 2 and i["nuevas_evidencias"] is False
    assert sql(db_path, "SELECT accion FROM inferencia_evento WHERE competencia_estudiante_id = ? ORDER BY id", (ident,)) == [("rechazada",)]


def test_daniel_rechazada_se_reabre_con_evidencia_verificada_nueva(client, auth, db_path):
    h = auth("Daniel")
    ident = _de(client, h, "Gestión_de_proyectos")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)
    nueva = _nueva_exp(client, h, "Curso de gestión de proyectos", "gestion_de_proyectos")
    assert _de(client, h, "Gestión_de_proyectos")["estado_inferencia"] == "rechazada"
    _certificar(client, h, nueva)  # ahora es una experiencia verificada: 2 puntos
    i = _de(client, h, "Gestión_de_proyectos")
    assert i["id"] == ident
    assert (i["estado_inferencia"], i["nuevas_evidencias"]) == ("pendiente", True)
    # conserva el evento de rechazo original y anade el de reapertura
    assert sql(db_path, "SELECT accion FROM inferencia_evento WHERE competencia_estudiante_id = ? ORDER BY id", (ident,)) == [
        ("rechazada",), ("reabierta_por_evidencia",),
    ]


def test_rechazada_cuya_evidencia_desaparece_se_elimina(client, auth):
    h = auth("Daniel")
    ident = _de(client, h, "Gestión_de_proyectos")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)
    exp = client.get(EXP, headers=h).json()["items"][0]["id"]
    client.delete(f"{EXP}/{exp}", headers=h)
    assert _inferidas(client, h) == []
