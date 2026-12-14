"""Matriz de permisos aplicada a TODAS las rutas de la API (tarea 3.23).

Recorre las rutas reales registradas en la app: si alguien anade una ruta sin
proteger, estas pruebas fallan.
"""

from __future__ import annotations

import re

import pytest
from fastapi.routing import APIRoute

from app.main import app

from conftest import id_usuario

PUBLICAS = {
    ("/health", "GET"),
    ("/", "GET"),
    ("/api/v1/health", "GET"),
    ("/api/v1/auth/demo-login", "POST"),
    ("/api/v1/auth/personas", "GET"),
}
OPENAPI = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}


def _rutas():
    for r in app.routes:
        if isinstance(r, APIRoute):
            for metodo in sorted(r.methods - {"HEAD", "OPTIONS"}):
                yield r, metodo


def _con_ids(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", path)


RUTAS = [(r, m) for r, m in _rutas() if (r.path, m) not in PUBLICAS]
RUTAS_ME = [(r, m) for r, m in RUTAS if r.path.startswith("/api/v1/me/")]
RUTAS_MENTOR = [(r, m) for r, m in RUTAS if r.path.startswith("/api/v1/mentor")]
RUTAS_CATALOGO = [(r, m) for r, m in RUTAS if r.path.startswith("/api/v1/catalog")]


def _ids(rutas):
    return [f"{m} {r.path}" for r, m in rutas]


def _llamar(client, metodo, path, headers=None):
    return client.request(metodo, _con_ids(path), headers=headers or {}, json={} if metodo in ("POST", "PUT") else None)


def test_hay_rutas_de_cada_grupo():
    assert len(RUTAS_ME) >= 12 and len(RUTAS_MENTOR) >= 2 and len(RUTAS_CATALOGO) == 3


def test_toda_ruta_no_publica_esta_en_un_grupo_conocido():
    desconocidas = [
        f"{m} {r.path}"
        for r, m in RUTAS
        if r.path not in {"/api/v1/me"}
        and not r.path.startswith(("/api/v1/me/", "/api/v1/mentor", "/api/v1/catalog"))
    ]
    assert desconocidas == [], f"Rutas sin clasificar en la matriz de permisos: {desconocidas}"


@pytest.mark.parametrize("ruta,metodo", RUTAS, ids=_ids(RUTAS))
def test_ninguna_ruta_no_publica_responde_sin_token(client, ruta, metodo):
    r = _llamar(client, metodo, ruta.path)
    assert r.status_code == 401, f"{metodo} {ruta.path} deberia exigir autenticacion"
    assert r.json()["error"]["code"] == "unauthorized"


@pytest.mark.parametrize("ruta,metodo", RUTAS, ids=_ids(RUTAS))
def test_un_token_invalido_es_rechazado_en_todas_las_rutas(client, ruta, metodo):
    r = _llamar(client, metodo, ruta.path, {"Authorization": "Bearer basura"})
    assert r.status_code == 401


@pytest.mark.parametrize("ruta,metodo", RUTAS_ME, ids=_ids(RUTAS_ME))
def test_un_mentor_recibe_403_generico_en_rutas_de_estudiante(client, auth, ruta, metodo):
    r = _llamar(client, metodo, ruta.path, auth("Mentor 1"))
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


@pytest.mark.parametrize("ruta,metodo", RUTAS_MENTOR, ids=_ids(RUTAS_MENTOR))
def test_un_estudiante_recibe_403_generico_en_rutas_de_mentor(client, auth, ruta, metodo):
    r = _llamar(client, metodo, ruta.path, auth("Lucía"))
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


@pytest.mark.parametrize("ruta,metodo", RUTAS_CATALOGO, ids=_ids(RUTAS_CATALOGO))
def test_el_catalogo_lo_leen_ambos_roles(client, auth, ruta, metodo):
    assert _llamar(client, metodo, ruta.path, auth("Lucía")).status_code == 200
    assert _llamar(client, metodo, ruta.path, auth("Mentor 2")).status_code == 200


@pytest.mark.parametrize("ruta,metodo", [x for x in RUTAS_MENTOR if "{student_id}" in x[0].path], ids=lambda x: str(x))
def test_rutas_de_mentor_con_estudiante_aplican_la_asignacion(client, auth, db_path, ruta, metodo):
    lucia = id_usuario(db_path, "Lucía")
    path = ruta.path.replace("{student_id}", str(lucia))
    assert client.request(metodo, path, headers=auth("Mentor 1")).status_code == 200
    assert client.request(metodo, path, headers=auth("Mentor 2")).status_code == 404


def test_me_lo_leen_ambos_roles(client, auth):
    assert client.get("/api/v1/me", headers=auth("Lucía")).json()["rol"] == "estudiante"
    assert client.get("/api/v1/me", headers=auth("Mentor 1")).json()["rol"] == "mentor"


def test_las_rutas_de_estudiante_ignoran_cualquier_id_de_otro_usuario(client, auth, db_path):
    """Un estudiante solo accede a su propio perfil: no hay forma de indicar otro id."""
    marcos = id_usuario(db_path, "Marcos")
    for path in ("/api/v1/me/profile", "/api/v1/me/academic", "/api/v1/me/experiences"):
        con_id = client.get(path, headers=auth("Lucía"), params={"estudiante_id": marcos, "student_id": marcos, "user_id": marcos})
        sin_id = client.get(path, headers=auth("Lucía"))
        assert con_id.content == sin_id.content


def test_documentacion_openapi_no_expone_rutas_sin_clasificar():
    publicas = {p for p, _ in PUBLICAS}
    rutas = {r.path for r in app.routes if isinstance(r, APIRoute)}
    assert rutas - publicas - {r.path for r, _ in RUTAS} == set()
