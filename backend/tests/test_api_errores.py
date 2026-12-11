"""Pruebas del formato de error uniforme (tarea 3.4)."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.errors import (
    AppError,
    conflicto,
    no_autenticado,
    no_encontrado,
    prohibido,
    registrar_manejadores,
)


def _forma_valida(cuerpo: dict) -> None:
    assert set(cuerpo) == {"error"}
    assert set(cuerpo["error"]) == {"code", "message", "details"}
    assert isinstance(cuerpo["error"]["code"], str) and cuerpo["error"]["code"]
    assert isinstance(cuerpo["error"]["message"], str) and cuerpo["error"]["message"]
    assert isinstance(cuerpo["error"]["details"], list)


class _Entrada(BaseModel):
    nombre: str
    edad: int


# App minima con los mismos manejadores: no se anaden rutas de prueba a la app real.
_mini = FastAPI()
registrar_manejadores(_mini)


@_mini.post("/_pruebas_errores/validar")
def _validar(entrada: _Entrada) -> dict:
    return {"ok": True}


@_mini.get("/_pruebas_errores/app-error/{codigo}")
def _lanzar(codigo: int):
    fabricas = {
        400: lambda: AppError(400, "bad_request", "Peticion mal formada"),
        401: no_autenticado,
        403: prohibido,
        404: no_encontrado,
        409: lambda: conflicto("Estado ya resuelto"),
    }
    raise fabricas[codigo]()


@_mini.get("/_pruebas_errores/explota")
def _explota():
    raise RuntimeError("detalle interno que no debe filtrarse")


@pytest.fixture()
def cliente_errores():
    with TestClient(_mini) as c:
        yield c


def test_json_invalido_devuelve_422_con_formato_uniforme(cliente_errores):
    r = cliente_errores.post(
        "/_pruebas_errores/validar",
        content="{esto no es json",
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 422
    cuerpo = r.json()
    _forma_valida(cuerpo)
    assert cuerpo["error"]["code"] == "validation_error"


def test_campos_invalidos_devuelven_422_con_detalles(cliente_errores):
    r = cliente_errores.post("/_pruebas_errores/validar", json={"nombre": "x", "edad": "no"})
    assert r.status_code == 422
    cuerpo = r.json()
    _forma_valida(cuerpo)
    assert cuerpo["error"]["details"][0]["loc"][-1] == "edad"


@pytest.mark.parametrize(
    "estado, codigo",
    [
        (400, "bad_request"),
        (401, "unauthorized"),
        (403, "forbidden"),
        (404, "not_found"),
        (409, "conflict"),
    ],
)
def test_app_error_usa_el_formato_uniforme(cliente_errores, estado, codigo):
    r = cliente_errores.get(f"/_pruebas_errores/app-error/{estado}")
    assert r.status_code == estado
    cuerpo = r.json()
    _forma_valida(cuerpo)
    assert cuerpo["error"]["code"] == codigo


def test_401_incluye_cabecera_www_authenticate(cliente_errores):
    r = cliente_errores.get("/_pruebas_errores/app-error/401")
    assert r.headers["www-authenticate"] == "Bearer"


def test_ruta_inexistente_devuelve_404_uniforme(client):
    r = client.get("/api/v1/no-existe")
    assert r.status_code == 404
    _forma_valida(r.json())
    assert r.json()["error"]["code"] == "not_found"


def test_metodo_no_permitido_devuelve_formato_uniforme(client):
    r = client.delete("/health")
    assert r.status_code == 405
    _forma_valida(r.json())


def test_error_interno_no_filtra_detalles():
    with TestClient(_mini, raise_server_exceptions=False) as c:
        r = c.get("/_pruebas_errores/explota")
    assert r.status_code == 500
    cuerpo = r.json()
    _forma_valida(cuerpo)
    assert "detalle interno" not in r.text
