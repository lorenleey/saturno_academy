"""Pruebas del PrivacyFilter y de los endpoints del mentor (tareas 3.20 y 3.21)."""

from __future__ import annotations

import json

from app.privacy.filter import to_mentor_view
from app.schemas.mentor import MentorProfileOut
from app.schemas.profile import StudentProfileOut
from app.services.profile_service import get_student_profile
from app.db.connection import get_connection

from conftest import id_usuario, sql

M = "/api/v1/mentor"


def _resumen(client, auth, mentor, estudiante, db_path):
    return client.get(f"{M}/students/{id_usuario(db_path, estudiante)}/summary", headers=auth(mentor))


def _visibilidad(db_path, estudiante, categoria, visible):
    sql(
        db_path,
        "INSERT INTO visibilidad_categoria (estudiante_id, categoria, visible_mentor) VALUES (?, ?, ?) "
        "ON CONFLICT (estudiante_id, categoria) DO UPDATE SET visible_mentor = excluded.visible_mentor",
        (id_usuario(db_path, estudiante), categoria, int(visible)),
    )


# ------------------------------------------------------------------ 3.20 (filtro puro)


def test_el_filtro_excluye_la_inferencia_pendiente_de_pablo(seeded_db_path):
    conn = get_connection(seeded_db_path)
    try:
        perfil = get_student_profile(conn, id_usuario(seeded_db_path, "Pablo"))
    finally:
        conn.close()
    assert [i.competencia.codigo for i in perfil.competencias_inferidas] == ["Desarrollo_Web"]
    vista = to_mentor_view(perfil, perfil.visibilidad)
    assert vista.fortalezas == []
    assert "Desarrollo_Web" not in vista.model_dump_json()


def test_mentorprofileout_es_un_tipo_distinto_de_studentprofileout():
    assert MentorProfileOut is not StudentProfileOut
    campos = set(MentorProfileOut.model_fields)
    for prohibido in (
        "experiencias", "competencias_declaradas", "competencias_inferidas",
        "competencias_acreditadas", "visibilidad", "disponibilidad",
    ):
        assert prohibido not in campos


def test_el_filtro_incluye_inferida_confirmada_y_excluye_rechazada(seeded_db_path):
    conn = get_connection(seeded_db_path)
    try:
        perfil = get_student_profile(conn, id_usuario(seeded_db_path, "Pablo"))
    finally:
        conn.close()
    inf = perfil.competencias_inferidas[0]

    confirmada = perfil.model_copy(deep=True)
    confirmada.competencias_inferidas[0].estado_inferencia = "confirmada"
    v = to_mentor_view(confirmada)
    assert [(f.competencia.codigo, f.estado, f.grado_confianza) for f in v.fortalezas] == [
        ("Desarrollo_Web", "inferida_confirmada", inf.grado_confianza)
    ]
    assert "reconocimiento personal" in v.fortalezas[0].nota

    rechazada = perfil.model_copy(deep=True)
    rechazada.competencias_inferidas[0].estado_inferencia = "rechazada"
    assert to_mentor_view(rechazada).fortalezas == []


# ------------------------------------------------------------------ 3.21 (endpoints)


def test_mentor_2_solo_ve_a_marcos(client, auth, db_path):
    r = client.get(f"{M}/students", headers=auth("Mentor 2"))
    assert r.status_code == 200
    assert [s["nombre_demo"] for s in r.json()["items"]] == ["Marcos"]
    assert r.json()["total"] == 1


def test_mentor_1_ve_a_sus_6_estudiantes_paginados(client, auth):
    r = client.get(f"{M}/students", headers=auth("Mentor 1")).json()
    assert r["total"] == 6
    assert {s["nombre_demo"] for s in r["items"]} == {"Lucía", "Sofía", "Daniel", "Elena", "Pablo", "Irene"}
    p2 = client.get(f"{M}/students", headers=auth("Mentor 1"), params={"limit": 4, "offset": 4}).json()
    assert len(p2["items"]) == 2


def test_una_asignacion_desactivada_desaparece_de_la_lista(client, auth, db_path):
    sql(db_path, "UPDATE asignacion SET activa = 0 WHERE estudiante_id = ?", (id_usuario(db_path, "Lucía"),))
    nombres = {s["nombre_demo"] for s in client.get(f"{M}/students", headers=auth("Mentor 1")).json()["items"]}
    assert "Lucía" not in nombres and len(nombres) == 5


def test_resumen_de_pablo_no_incluye_la_inferencia_pendiente(client, auth, db_path):
    r = _resumen(client, auth, "Mentor 1", "Pablo", db_path)
    assert r.status_code == 200
    j = r.json()
    assert j["fortalezas"] == []
    assert "Desarrollo_Web" not in r.text
    assert "Proyecto web personal" not in r.text
    assert j["ausencias"]
    assert j["categorias_visibles"] == []


def test_resumen_de_lucia_incluye_expediente_y_objetivos_pero_no_categorias_opcionales(client, auth, db_path):
    j = _resumen(client, auth, "Mentor 1", "Lucía", db_path).json()
    assert j["academico"]["creditos_superados"] == 60
    assert j["ultima_actualizacion"] == "2023-06-30"
    for c in ("contexto_disponibilidad", "preferencias_aprendizaje", "necesidades_funcionales", "intereses"):
        assert j[c] is None
    assert "tardes" not in json.dumps(j)  # la disponibilidad de Lucia no se comparte


def test_las_acreditadas_de_sofia_son_fortalezas_etiquetadas(client, auth, db_path):
    j = _resumen(client, auth, "Mentor 1", "Sofía", db_path).json()
    assert len(j["fortalezas"]) == 5
    assert {f["estado"] for f in j["fortalezas"]} == {"acreditada"}
    assert "experiencias" not in j and "Prácticas en soporte técnico" not in json.dumps(j)


def test_las_competencias_declaradas_no_son_fortalezas(client, auth, db_path):
    cid = sql(db_path, "SELECT id FROM competencia WHERE codigo='Desarrollo_Web'")[0][0]
    client.post("/api/v1/me/competencies/declared", headers=auth("Lucía"), json={"competencia_id": cid, "nivel": "avanzado"})
    j = _resumen(client, auth, "Mentor 1", "Lucía", db_path)
    assert j.json()["fortalezas"] == []
    assert "Desarrollo_Web" not in j.text


def test_visibilidad_activada_muestra_la_categoria_y_desactivada_la_oculta(client, auth, db_path):
    _visibilidad(db_path, "Irene", "necesidades_funcionales", True)
    j = _resumen(client, auth, "Mentor 1", "Irene", db_path).json()
    assert j["categorias_visibles"] == ["necesidades_funcionales"]
    assert [n["codigo"] for n in j["necesidades_funcionales"]] == ["objetivos_pequenos", "recordatorios_frecuentes"]
    _visibilidad(db_path, "Irene", "necesidades_funcionales", False)
    j = _resumen(client, auth, "Mentor 1", "Irene", db_path).json()
    assert j["necesidades_funcionales"] is None and j["categorias_visibles"] == []
    assert "recordatorios_frecuentes" not in json.dumps(j)


def test_categoria_visible_sin_datos_devuelve_vacio_no_null(client, auth, db_path):
    _visibilidad(db_path, "Lucía", "intereses", True)
    j = _resumen(client, auth, "Mentor 1", "Lucía", db_path).json()
    assert j["intereses"] == []


def test_fecha_de_ultima_actualizacion_no_revela_actividad_oculta(client, auth, db_path):
    antes = _resumen(client, auth, "Mentor 1", "Lucía", db_path).json()["ultima_actualizacion"]
    # Una modificacion en una categoria NO visible no cambia la fecha que ve el mentor
    client.post("/api/v1/me/experiences", headers=auth("Lucía"), json={"tipo": "proyecto", "titulo": "x"})
    sql(db_path, "UPDATE disponibilidad SET actualizado_en = '2030-01-01T00:00:00.000Z' WHERE estudiante_id = ?", (id_usuario(db_path, "Lucía"),))
    assert _resumen(client, auth, "Mentor 1", "Lucía", db_path).json()["ultima_actualizacion"] == antes


def test_mentor_sin_asignacion_recibe_404_uniforme(client, auth, db_path):
    ajeno = _resumen(client, auth, "Mentor 2", "Lucía", db_path)
    inexistente = client.get(f"{M}/students/99999/summary", headers=auth("Mentor 2"))
    assert ajeno.status_code == 404
    assert (ajeno.status_code, ajeno.content, dict(ajeno.headers)) == (
        inexistente.status_code, inexistente.content, dict(inexistente.headers)
    )
    assert sql(db_path, "SELECT resultado FROM acceso_mentor_log ORDER BY id") == [("denegado",), ("denegado",)]


def test_el_acceso_permitido_queda_registrado_sin_contenido(client, auth, db_path):
    _resumen(client, auth, "Mentor 1", "Pablo", db_path)
    filas = sql(db_path, "SELECT mentor_id, estudiante_id_solicitado, recurso, resultado FROM acceso_mentor_log")
    assert filas == [(id_usuario(db_path, "Mentor 1"), id_usuario(db_path, "Pablo"),
                      "/api/v1/mentor/students/{student_id}/summary", "permitido")]


def test_un_estudiante_no_puede_usar_rutas_de_mentor(client, auth, db_path):
    assert client.get(f"{M}/students", headers=auth("Lucía")).status_code == 403
    assert client.get(f"{M}/students/{id_usuario(db_path, 'Lucía')}/summary", headers=auth("Lucía")).status_code == 403


def test_mentor_view_del_estudiante_coincide_con_la_respuesta_del_mentor(client, auth, db_path):
    for estudiante in ("Lucía", "Sofía", "Pablo", "Irene"):
        propia = client.get("/api/v1/me/mentor-view", headers=auth(estudiante)).json()
        del_mentor = _resumen(client, auth, "Mentor 1", estudiante, db_path).json()
        assert propia == del_mentor


def test_mentor_view_no_se_registra_como_acceso_de_mentor(client, auth, db_path):
    client.get("/api/v1/me/mentor-view", headers=auth("Lucía"))
    assert sql(db_path, "SELECT COUNT(*) FROM acceso_mentor_log")[0][0] == 0


def test_mentor_no_puede_usar_me_mentor_view(client, auth):
    assert client.get("/api/v1/me/mentor-view", headers=auth("Mentor 1")).status_code == 403
