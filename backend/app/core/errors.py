"""Formato de error uniforme de la API (tarea 3.4, design.md "API REST FastAPI").

Toda respuesta de error tiene la forma::

    {"error": {"code": "string", "message": "string", "details": [..]}}

Codigos HTTP: 400 (peticion mal formada), 401 (sin token o token invalido),
403 (rol no permitido), 404 (recurso inexistente o no autorizado para un
mentor; respuesta uniforme), 409 (conflicto de estado), 422 (validacion) y
500 (error interno, sin detalles internos).
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("saturno.api")

_CODIGOS_POR_ESTADO = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    422: "validation_error",
    500: "internal_error",
}

_MENSAJES_POR_ESTADO = {
    400: "Peticion mal formada",
    401: "Autenticacion requerida o token invalido",
    403: "Acceso no permitido",
    404: "Recurso no encontrado",
    405: "Metodo no permitido",
    409: "Conflicto con el estado actual del recurso",
    422: "Datos de entrada no validos",
    500: "Error interno del servidor",
}


class AppError(Exception):
    """Error de aplicacion con codigo HTTP, codigo estable y mensaje."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []
        self.headers = headers


def cuerpo_error(code: str, message: str, details: list[Any] | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or []}}


def respuesta_error(
    status_code: int,
    code: str,
    message: str,
    details: list[Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=cuerpo_error(code, message, details),
        headers=headers,
    )


def no_autenticado() -> AppError:
    return AppError(
        401, "unauthorized", _MENSAJES_POR_ESTADO[401], headers={"WWW-Authenticate": "Bearer"}
    )


def prohibido() -> AppError:
    return AppError(403, "forbidden", _MENSAJES_POR_ESTADO[403])


def no_encontrado(message: str | None = None) -> AppError:
    return AppError(404, "not_found", message or _MENSAJES_POR_ESTADO[404])


def conflicto(message: str, details: list[Any] | None = None) -> AppError:
    return AppError(409, "conflict", message, details)


async def _manejar_app_error(_: Request, exc: AppError) -> JSONResponse:
    return respuesta_error(exc.status_code, exc.code, exc.message, exc.details, exc.headers)


async def _manejar_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    estado = exc.status_code
    codigo = _CODIGOS_POR_ESTADO.get(estado, "http_error")
    mensaje = _MENSAJES_POR_ESTADO.get(estado, "Error HTTP")
    return respuesta_error(estado, codigo, mensaje, headers=getattr(exc, "headers", None))


async def _manejar_validacion(_: Request, exc: RequestValidationError) -> JSONResponse:
    detalles = [
        {
            "loc": [str(parte) for parte in error.get("loc", ())],
            "msg": str(error.get("msg", "")),
            "type": str(error.get("type", "")),
        }
        for error in exc.errors()
    ]
    return respuesta_error(
        422, "validation_error", _MENSAJES_POR_ESTADO[422], detalles
    )


async def _manejar_excepcion_no_controlada(_: Request, exc: Exception) -> JSONResponse:
    # El detalle va solo al log del servidor; el cliente nunca ve la traza.
    logger.exception("Error no controlado", exc_info=exc)
    return respuesta_error(500, "internal_error", _MENSAJES_POR_ESTADO[500])


def registrar_manejadores(app: FastAPI) -> None:
    """Registra los manejadores globales de excepciones en ``app``."""
    app.add_exception_handler(AppError, _manejar_app_error)
    app.add_exception_handler(StarletteHTTPException, _manejar_http_exception)
    app.add_exception_handler(RequestValidationError, _manejar_validacion)
    app.add_exception_handler(Exception, _manejar_excepcion_no_controlada)
