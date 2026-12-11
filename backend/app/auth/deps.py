"""Dependencias de autenticacion: ``CurrentUser`` (tarea 3.2).

El rol se identifica aqui, ANTES de cargar cualquier perfil (REQ-01 AC4). El
token solo identifica al usuario; el rol efectivo se confirma contra la base
de datos en cada peticion (si el usuario ya no existe o su rol no coincide, el
token se rechaza con 401).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.deps import get_db
from app.auth.security import decodificar_token
from app.core.errors import no_autenticado
from app.repositories import usuario_repo

# auto_error=False: el 401 lo genera nuestro manejador con el formato uniforme.
_esquema_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: int
    rol: str
    nombre_demo: str


def get_current_user(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_esquema_bearer),
    db: sqlite3.Connection = Depends(get_db),
) -> CurrentUser:
    """Usuario autenticado de la peticion; 401 si no hay token valido."""
    if credenciales is None or credenciales.scheme.lower() != "bearer":
        raise no_autenticado()

    claims = decodificar_token(credenciales.credentials)
    if claims is None:
        raise no_autenticado()

    try:
        usuario_id = int(claims["sub"])
    except (TypeError, ValueError):
        raise no_autenticado() from None

    fila = usuario_repo.get_by_id(db, usuario_id)
    if fila is None or fila["rol"] != claims["rol"]:
        raise no_autenticado()

    return CurrentUser(id=fila["id"], rol=fila["rol"], nombre_demo=fila["nombre_demo"])
