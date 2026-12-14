"""Router agregado de la API v1 (prefijo ``/api/v1``)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import auth, catalog, me, mentor
from app.core.config import API_PREFIX

api_v1_router = APIRouter(prefix=API_PREFIX)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(catalog.router)
api_v1_router.include_router(me.router)
api_v1_router.include_router(mentor.router)
