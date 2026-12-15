"""Regresion del cierre correctivo del Bloque 4.

Cubre las decisiones A (trazabilidad minima desvinculada), B (rechazadas: se congela
la decision, no el contenido) y C (olvido al desaparecer toda la evidencia).
"""

from __future__ import annotations

import sqlite3

from app.db.connection import get_connection
from app.services import inference_service
from inferencia_invariantes import comprobar_invariantes, eventos_sin_vinculo, instantanea

from conftest import id_usuario, sql

ME = "/api/v1/me"
INF = f"{ME}/competencies/inferred"
EXP = f"{ME}/experiences"


def _inferidas(client, h):
    return client.get(INF, headers=h).json()["items"]


def _inferida(client, h, codigo):
    return next((i for i in _inferidas(client, h) if i["competencia"]["codigo"] == codigo), None)


def _exp(client, h, titulo, tema="desarrollo_web"):
    r = client.post(EXP, headers=h, json={"tipo": "proyecto", "titulo": titulo, "temas": [tema]})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _certificar(client, h, exp_id, titulo="Certificado de participación"):
    r = client.post(f"{EXP}/{exp_id}/evidences", headers=h, json={"titulo": titulo})
    assert r.status_code == 201
    return r.json()["evidencias"][-1]["id"]


def _acciones(db_path, inferida_id):
    return [r[0] for r in sql(db_path, "SELECT accion FROM inferencia_evento WHERE competencia_estudiante_id = ? ORDER BY id", (inferida_id,))]


def _volcado(db_path) -> str:
    conn = sqlite3.connect(str(db_path))
    try:
        return "\n".join(conn.iterdump()).lower()
    finally:
        conn.close()


def _fortalezas_mentor(client, auth, db_path, estudiante):
    r = client.get(f"/api/v1/mentor/students/{id_usuario(db_path, estudiante)}/summary", headers=auth("Mentor 1"))
    assert r.status_code == 200
    return r.json()["fortalezas"]


# ============================================================ B: rechazadas (se congela la decision)


def test_rechazar_anadir_evidencia_de_un_punto_y_eliminar_la_original(client, auth, db_path):
    h = auth("Lucía")
    a = _exp(client, h, "Sitio A")
    ident = _inferida(client, h, "Desarrollo_Web")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)

    b = _exp(client, h, "Sitio B")  # 1 punto: no reabre, pero SI se registra
    i = _inferida(client, h, "Desarrollo_Web")
    assert (i["estado_inferencia"], i["nuevas_evidencias"]) == ("rechazada", False)
    assert [e["titulo"] for e in i["evidencias"]] == ["Sitio A", "Sitio B"]
    assert sql(db_path, "SELECT score, grado_confianza FROM competencia_estudiante WHERE id = ?", (ident,)) == [(2, "bajo")]
    assert i["explicacion"].endswith("Confianza bajo: 2 evidencias, 0 verificadas.")

    assert client.delete(f"{EXP}/{a}", headers=h).status_code == 204  # se elimina la original
    i = _inferida(client, h, "Desarrollo_Web")
    assert i["id"] == ident and (i["estado_inferencia"], i["nuevas_evidencias"]) == ("rechazada", False)
    assert [e["titulo"] for e in i["evidencias"]] == ["Sitio B"]
    assert sql(db_path, "SELECT tipo_fuente, fuente_id, puntos FROM inferencia_evidencia WHERE competencia_estudiante_id = ?", (ident,)) == [("experiencia", b, 1)]
    assert sql(db_path, "SELECT score FROM competencia_estudiante WHERE id = ?", (ident,)) == [(1,)]
    assert i["explicacion"].endswith("Confianza bajo: 1 evidencia, 0 verificadas.") and "Sitio A" not in i["explicacion"]
    assert _acciones(db_path, ident) == ["rechazada"]  # ni reapertura ni eventos nuevos
    assert _fortalezas_mentor(client, auth, db_path, "Lucía") == []
    comprobar_invariantes(db_path, id_usuario(db_path, "Lucía"))


def test_retirar_un_certificado_actualiza_puntos_y_evidencias_persistidas_de_una_rechazada(client, auth, db_path):
    h = auth("Pablo")
    exp = client.get(EXP, headers=h).json()["items"][0]["id"]
    cert = _certificar(client, h, exp)  # 1 -> 2 puntos; sigue pendiente con evidencias nuevas
    ident = _inferida(client, h, "Desarrollo_Web")["id"]
    assert sql(db_path, "SELECT score, nuevas_evidencias FROM competencia_estudiante WHERE id = ?", (ident,)) == [(2, 1)]
    client.post(f"{INF}/{ident}/reject", headers=h)
    assert sql(db_path, "SELECT puntos FROM inferencia_evidencia WHERE competencia_estudiante_id = ?", (ident,)) == [(2,)]

    assert client.delete(f"{EXP}/{exp}/evidences/{cert}", headers=h).status_code == 200
    i = _inferida(client, h, "Desarrollo_Web")
    assert (i["estado_inferencia"], i["nuevas_evidencias"], i["grado_confianza"]) == ("rechazada", False, "bajo")
    assert sql(db_path, "SELECT puntos FROM inferencia_evidencia WHERE competencia_estudiante_id = ?", (ident,)) == [(1,)]
    assert sql(db_path, "SELECT score FROM competencia_estudiante WHERE id = ?", (ident,)) == [(1,)]
    assert "verificaste" not in i["explicacion"] and "0 verificadas" in i["explicacion"]
    assert _acciones(db_path, ident) == ["rechazada"]  # quitar evidencia no reabre
    comprobar_invariantes(db_path, id_usuario(db_path, "Pablo"))


def test_mejorar_una_evidencia_hasta_el_umbral_reabre_la_rechazada(client, auth, db_path):
    h = auth("Lucía")
    exp = _exp(client, h, "Sitio A")
    ident = _inferida(client, h, "Desarrollo_Web")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)
    _exp(client, h, "Sitio B")  # 1 punto: sigue rechazada
    assert _inferida(client, h, "Desarrollo_Web")["estado_inferencia"] == "rechazada"

    _certificar(client, h, exp)  # Sitio A pasa de 1 a 2 puntos: evidencia mejorada >= 2
    i = _inferida(client, h, "Desarrollo_Web")
    assert i["id"] == ident and (i["estado_inferencia"], i["nuevas_evidencias"]) == ("pendiente", True)
    assert _acciones(db_path, ident) == ["rechazada", "reabierta_por_evidencia"]
    comprobar_invariantes(db_path, id_usuario(db_path, "Lucía"))


def test_una_evidencia_nueva_verificada_reabre_la_rechazada(client, auth, db_path):
    h = auth("Daniel")
    ident = _inferida(client, h, "Gestión_de_proyectos")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)
    nueva = _exp(client, h, "Curso de gestión", "gestion_de_proyectos")
    assert _inferida(client, h, "Gestión_de_proyectos")["estado_inferencia"] == "rechazada"
    _certificar(client, h, nueva)
    assert _inferida(client, h, "Gestión_de_proyectos")["estado_inferencia"] == "pendiente"
    assert _acciones(db_path, ident) == ["rechazada", "reabierta_por_evidencia"]


def test_recalculos_repetidos_son_idempotentes_sobre_el_estado_persistido(client, auth, db_path):
    h = auth("Lucía")
    uid = id_usuario(db_path, "Lucía")
    a = _exp(client, h, "Sitio A")
    ident = _inferida(client, h, "Desarrollo_Web")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)
    _exp(client, h, "Sitio B")
    client.delete(f"{EXP}/{a}", headers=h)
    antes = instantanea(db_path, uid)
    conn = get_connection(db_path)
    try:
        for _ in range(3):
            inference_service.recalcular(conn, uid)
            conn.commit()
    finally:
        conn.close()
    assert instantanea(db_path, uid) == antes  # ni datos, ni fechas, ni eventos cambian
    comprobar_invariantes(db_path, uid)


# ============================================================ A + C: olvido y trazabilidad minima


def test_eliminar_toda_la_evidencia_de_una_rechazada_borra_la_inferencia_y_deja_solo_el_evento(client, auth, db_path):
    h = auth("Daniel")
    uid = id_usuario(db_path, "Daniel")
    ident = _inferida(client, h, "Gestión_de_proyectos")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)
    evento = sql(db_path, "SELECT id, accion, fecha, usuario_id FROM inferencia_evento WHERE competencia_estudiante_id = ?", (ident,))
    assert len(evento) == 1

    exp = client.get(EXP, headers=h).json()["items"][0]["id"]
    assert client.delete(f"{EXP}/{exp}", headers=h).status_code == 204

    assert _inferidas(client, h) == []
    assert sql(db_path, "SELECT COUNT(*) FROM competencia_estudiante WHERE estudiante_id = ?", (uid,))[0][0] == 0
    assert sql(db_path, "SELECT COUNT(*) FROM inferencia_evidencia WHERE competencia_estudiante_id = ?", (ident,))[0][0] == 0
    # El evento sigue, con el mismo id, accion, fecha y usuario, y SIN referencia a la competencia
    assert eventos_sin_vinculo(db_path) == [tuple(evento[0])]
    assert sql(db_path, "SELECT competencia_estudiante_id FROM inferencia_evento") == [(None,)]
    assert sql(db_path, "SELECT categoria FROM registro_eliminacion") == [("experiencias",)]
    assert sql(db_path, "PRAGMA foreign_key_check") == []


def test_eliminar_toda_la_evidencia_de_una_confirmada_borra_la_inferencia_y_deja_solo_el_evento(client, auth, db_path):
    h = auth("Pablo")
    ident = _inferida(client, h, "Desarrollo_Web")["id"]
    client.post(f"{INF}/{ident}/confirm", headers=h)
    assert [f["estado"] for f in _fortalezas_mentor(client, auth, db_path, "Pablo")] == ["inferida_confirmada"]
    evento = sql(db_path, "SELECT id, accion, fecha, usuario_id FROM inferencia_evento WHERE competencia_estudiante_id = ?", (ident,))

    exp = client.get(EXP, headers=h).json()["items"][0]["id"]
    assert client.delete(f"{EXP}/{exp}", headers=h).status_code == 204
    assert _inferidas(client, h) == []
    assert _fortalezas_mentor(client, auth, db_path, "Pablo") == []  # la confirmacion no sobrevive sin evidencia
    assert eventos_sin_vinculo(db_path) == [tuple(evento[0])]
    assert evento[0][1] == "confirmada"
    assert client.get(f"{ME}/competencies/accredited", headers=h).json()["items"] == []  # nunca fue acreditada


def test_los_eventos_desvinculados_no_conservan_contenido_derivado_ni_de_la_experiencia(client, auth, db_path):
    h = auth("Lucía")
    titulo = "ZzTituloUnicoParaElVolcado"
    exp = _exp(client, h, titulo)
    _certificar(client, h, exp, "ZzCertificadoUnico")
    ident = _inferida(client, h, "Desarrollo_Web")["id"]
    explicacion = _inferida(client, h, "Desarrollo_Web")["explicacion"].lower()
    assert titulo.lower() in _volcado(db_path)
    client.post(f"{INF}/{ident}/reject", headers=h)

    client.delete(f"{EXP}/{exp}", headers=h)
    volcado = _volcado(db_path)
    for rastro in (titulo.lower(), "zzcertificadounico", explicacion):
        assert rastro not in volcado, f"quedan restos: {rastro!r}"
    assert eventos_sin_vinculo(db_path)[0][1] == "rechazada"


def test_volver_a_declarar_una_experiencia_equivalente_genera_una_inferencia_nueva_sin_memoria(client, auth, db_path):
    h = auth("Daniel")
    uid = id_usuario(db_path, "Daniel")
    viejo = _inferida(client, h, "Gestión_de_proyectos")["id"]
    client.post(f"{INF}/{viejo}/reject", headers=h)
    exp = client.get(EXP, headers=h).json()["items"][0]
    client.delete(f"{EXP}/{exp['id']}", headers=h)
    huerfano = eventos_sin_vinculo(db_path)
    assert len(huerfano) == 1

    r = client.post(EXP, headers=h, json={"tipo": exp["tipo"], "titulo": exp["titulo"], "temas": exp["temas"]})
    assert r.status_code == 201
    nueva = _inferida(client, h, "Gestión_de_proyectos")
    assert nueva["id"] != viejo
    assert (nueva["estado_inferencia"], nueva["grado_confianza"], nueva["nuevas_evidencias"]) == ("pendiente", "bajo", False)
    assert _acciones(db_path, nueva["id"]) == []  # no hereda ni recupera el rechazo anterior
    assert eventos_sin_vinculo(db_path) == huerfano  # el evento antiguo sigue desvinculado, intacto
    assert _fortalezas_mentor(client, auth, db_path, "Daniel") == []
    # y el estudiante puede decidir de nuevo
    assert client.post(f"{INF}/{nueva['id']}/reject", headers=h).status_code == 200
    assert _acciones(db_path, nueva["id"]) == ["rechazada"]
    assert len(eventos_sin_vinculo(db_path)) == 1
    comprobar_invariantes(db_path, uid)


def test_olvido_tambien_para_una_pendiente_sin_eventos(client, auth, db_path):
    h = auth("Lucía")
    exp = _exp(client, h, "Sitio")
    assert len(_inferidas(client, h)) == 1
    client.delete(f"{EXP}/{exp}", headers=h)
    assert _inferidas(client, h) == []
    assert sql(db_path, "SELECT COUNT(*) FROM inferencia_evento")[0][0] == 0  # no habia decision que conservar


def test_se_conservan_los_eventos_de_varias_decisiones_de_una_misma_inferencia(client, auth, db_path):
    h = auth("Lucía")
    exp = _exp(client, h, "Sitio")
    ident = _inferida(client, h, "Desarrollo_Web")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)
    _certificar(client, h, exp)  # reabre
    assert _acciones(db_path, ident) == ["rechazada", "reabierta_por_evidencia"]
    client.delete(f"{EXP}/{exp}", headers=h)
    assert [e[1] for e in eventos_sin_vinculo(db_path)] == ["rechazada", "reabierta_por_evidencia"]


def test_ningun_endpoint_expone_los_eventos(client):
    rutas = {r.path for r in client.app.routes if hasattr(r, "path")}
    assert not [p for p in rutas if "event" in p.lower()]
    assert "inferencia_evento" not in client.get("/openapi.json").text.lower()


def test_el_mentor_no_ve_nunca_una_rechazada_en_ninguna_fase(client, auth, db_path):
    h = auth("Lucía")
    a = _exp(client, h, "Sitio A")
    ident = _inferida(client, h, "Desarrollo_Web")["id"]
    client.post(f"{INF}/{ident}/reject", headers=h)
    uid = id_usuario(db_path, "Lucía")
    for paso in (lambda: _exp(client, h, "Sitio B"), lambda: client.delete(f"{EXP}/{a}", headers=h)):
        paso()
        r = client.get(f"/api/v1/mentor/students/{uid}/summary", headers=auth("Mentor 1"))
        assert r.json()["fortalezas"] == [] and "Desarrollo_Web" not in r.text
