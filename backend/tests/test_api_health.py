"""Pruebas de la app base y de /health (tarea 3.1)."""

from __future__ import annotations


def test_health_devuelve_sqlite_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"sqlite": "ok"}


def test_health_con_prefijo_api(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"sqlite": "ok"}


def test_raiz_sigue_respondiendo(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_cors_permite_el_frontend_local(client):
    r = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_no_permite_otros_origenes(client):
    r = client.get("/health", headers={"Origin": "http://sitio-externo.example"})
    assert "access-control-allow-origin" not in r.headers
