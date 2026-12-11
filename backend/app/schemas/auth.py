"""Esquemas de autenticacion demo (tarea 3.2)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DemoLoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: int = Field(gt=0)


class UsuarioOut(BaseModel):
    id: int
    nombre_demo: str
    rol: str


class DemoLoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    usuario: UsuarioOut


class PersonaDemoOut(BaseModel):
    id: int
    nombre_demo: str
    rol: str
    escenario: str
    es_sintetico: bool = True


class PersonasOut(BaseModel):
    aviso: str
    personas: list[PersonaDemoOut]
