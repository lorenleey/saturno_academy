"""Pruebas de la autenticacion demo (tarea 3.2)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from app.auth.security import ALGORITMO
from app.core.config import jwt_secret

from conftest import id_usuario

LOGIN = "/api/v1/auth/demo-login"


def _login(client, user_id):
    return client.post(LOGIN, json={"user_id": user_id})


def test_login_de_lucia_devuelve_token_valido(client, db_path):
    lucia = id_usuario(db_path, "Lucía")
    r = _login(client, lucia)
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["token_type"] == "bearer"
    claims = jwt.decode(cuerpo["access_token"], jwt_secret(), algorithms=[ALGORITMO])
    assert claims["sub"] == str(lucia)
    assert claims["rol"] == "estudiante"
    assert "exp" in claims
    # exp corto
    assert claims["exp"] - claims["iat"] <= 60 * 60
    assert cuerpo["usuario"] == {"id": lucia, "nombre_demo": "Lucía", "rol": "estudiante"}


def test_el_token_sirve_para_get_me(client, db_path):
    lucia = id_usuario(db_path, "Lucía")
    token = _login(client, lucia).json()["access_token"]
    r = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["rol"] == "estudiante"
    assert r.json()["id"] == lucia


def test_login_de_mentor_devuelve_rol_mentor(client, db_path):
    mentor = id_usuario(db_path, "Mentor 1")
    token = _login(client, mentor).json()["access_token"]
    r = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert r.json()["rol"] == "mentor"


def test_login_con_demo_mode_false_devuelve_404(client, db_path, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    r = _login(client, id_usuario(db_path, "Lucía"))
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_sin_demo_mode_definido_esta_deshabilitado(client, db_path, monkeypatch):
    monkeypatch.delenv("DEMO_MODE", raising=False)
    assert _login(client, id_usuario(db_path, "Lucía")).status_code == 404
    assert client.get("/api/v1/auth/personas").status_code == 404


def test_login_con_usuario_inexistente_devuelve_404(client):
    r = _login(client, 99999)
    assert r.status_code == 404


def test_login_con_cuerpo_invalido_devuelve_422(client):
    assert client.post(LOGIN, json={"user_id": "abc"}).status_code == 422
    assert client.post(LOGIN, json={}).status_code == 422
    assert client.post(LOGIN, json={"user_id": 3, "extra": 1}).status_code == 422


def test_personas_lista_las_9_personas_demo(client):
    r = client.get("/api/v1/auth/personas")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["aviso"] == "Datos y personas ficticias"
    nombres = {p["nombre_demo"] for p in cuerpo["personas"]}
    assert nombres == {"Mentor 1", "Mentor 2", "Lucía", "Marcos", "Sofía", "Daniel", "Elena", "Pablo", "Irene"}
    assert all(p["es_sintetico"] for p in cuerpo["personas"])
    assert all(p["escenario"] for p in cuerpo["personas"])
    assert {p["rol"] for p in cuerpo["personas"]} == {"mentor", "estudiante"}


def test_me_sin_token_devuelve_401(client):
    r = client.get("/api/v1/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"


def test_me_con_token_invalido_devuelve_401(client):
    r = client.get("/api/v1/me", headers={"Authorization": "Bearer no.es.un.token"})
    assert r.status_code == 401


def test_me_con_token_firmado_con_otra_clave_devuelve_401(client, db_path):
    falso = jwt.encode(
        {"sub": str(id_usuario(db_path, "Lucía")), "rol": "estudiante",
         "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        "otra-clave-distinta-de-32-bytes-o-mas-0000",
        algorithm=ALGORITMO,
    )
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_me_con_token_caducado_devuelve_401(client, db_path):
    caducado = jwt.encode(
        {"sub": str(id_usuario(db_path, "Lucía")), "rol": "estudiante",
         "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        jwt_secret(),
        algorithm=ALGORITMO,
    )
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {caducado}"}).status_code == 401


def test_token_con_rol_manipulado_devuelve_401(client, db_path):
    # Token correctamente firmado pero con un rol que no coincide con la BD
    falso_rol = jwt.encode(
        {"sub": str(id_usuario(db_path, "Lucía")), "rol": "mentor",
         "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        jwt_secret(),
        algorithm=ALGORITMO,
    )
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {falso_rol}"}).status_code == 401


def test_token_sin_alg_none_es_rechazado(client, db_path):
    sin_firma = jwt.encode(
        {"sub": str(id_usuario(db_path, "Lucía")), "rol": "estudiante",
         "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        key=None,
        algorithm="none",
    )
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {sin_firma}"}).status_code == 401


def test_esquema_de_autorizacion_distinto_de_bearer_devuelve_401(client):
    assert client.get("/api/v1/me", headers={"Authorization": "Basic abc"}).status_code == 401
