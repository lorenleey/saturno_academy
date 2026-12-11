"""Emision y validacion de tokens demo (tarea 3.2, design.md "Autenticacion").

JWT HS256 con ``sub`` (id de usuario como texto), ``rol``, ``iat`` y ``exp``
corto. Sin contrasenas ni proveedores externos: solo para personas ficticias.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import jwt_expire_minutes, jwt_secret

ALGORITMO = "HS256"


def crear_token(usuario_id: int, rol: str, ahora: datetime | None = None) -> tuple[str, int]:
    """Devuelve ``(token, segundos_de_validez)``."""
    ahora = ahora or datetime.now(timezone.utc)
    minutos = jwt_expire_minutes()
    claims = {
        "sub": str(usuario_id),
        "rol": rol,
        "iat": int(ahora.timestamp()),
        "exp": int((ahora + timedelta(minutes=minutos)).timestamp()),
    }
    return jwt.encode(claims, jwt_secret(), algorithm=ALGORITMO), minutos * 60


def decodificar_token(token: str) -> dict | None:
    """Claims del token o ``None`` si es invalido, esta caducado o esta mal formado."""
    try:
        claims = jwt.decode(
            token,
            jwt_secret(),
            algorithms=[ALGORITMO],
            options={"require": ["sub", "rol", "exp"]},
        )
    except jwt.PyJWTError:
        return None
    return claims
