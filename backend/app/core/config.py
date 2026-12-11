"""Configuracion de la API leida del entorno (Sistema 01, Saturno Academy UFV).

Los valores se leen en cada llamada (no al importar el modulo) para que las
pruebas y el arranque local puedan cambiarlos con variables de entorno sin
reiniciar el proceso.

Variables:

- ``DEMO_MODE``: ``true`` habilita ``/auth/demo-login`` y ``/auth/personas``
  (design.md, "Autenticacion y roles del MVP"). Por defecto, deshabilitado.
- ``SATURNO_JWT_SECRET``: clave HS256 de los tokens demo. El valor por
  defecto solo sirve para el prototipo local con datos ficticios.
- ``SATURNO_JWT_EXPIRE_MINUTES``: vida del token demo (por defecto 60).
- ``SATURNO_CORS_ORIGINS``: origenes permitidos separados por comas (por
  defecto, el servidor de desarrollo de Vite).
"""

from __future__ import annotations

import os

API_PREFIX = "/api/v1"

_DEFAULT_JWT_SECRET = "saturno-demo-secret-solo-prototipo-local-0001"
_DEFAULT_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


def demo_mode_enabled() -> bool:
    """Indica si el modo demo (login sin contrasena) esta habilitado."""
    return os.environ.get("DEMO_MODE", "false").strip().lower() == "true"


def jwt_secret() -> str:
    return os.environ.get("SATURNO_JWT_SECRET") or _DEFAULT_JWT_SECRET


def jwt_expire_minutes() -> int:
    try:
        valor = int(os.environ.get("SATURNO_JWT_EXPIRE_MINUTES", "60"))
    except ValueError:
        return 60
    return valor if valor > 0 else 60


def cors_origins() -> list[str]:
    bruto = os.environ.get("SATURNO_CORS_ORIGINS", _DEFAULT_CORS_ORIGINS)
    return [origen.strip() for origen in bruto.split(",") if origen.strip()]
