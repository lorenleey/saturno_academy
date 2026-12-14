"""Esquemas comunes: paginacion, metadatos de trazabilidad y mensajes de ausencia."""

from __future__ import annotations

from typing import Literal

from fastapi import Query
from pydantic import BaseModel

# Valores de `DataItemMeta.origen` (design.md, "Esquemas Pydantic principales").
OrigenDato = Literal[
    "catalogo_oficial", "expediente_sintetico", "declarado", "autoevaluado", "inferido"
]

LIMITE_POR_DEFECTO = 50
LIMITE_MAXIMO = 200


class Paginacion:
    """Parametros ``limit``/``offset`` (por defecto 50) como dependencia de FastAPI."""

    def __init__(
        self,
        limit: int = Query(LIMITE_POR_DEFECTO, ge=1, le=LIMITE_MAXIMO),
        offset: int = Query(0, ge=0),
    ) -> None:
        self.limit = limit
        self.offset = offset


class DataItemMeta(BaseModel):
    """Trazabilidad de un dato del perfil (REQ-17): origen, fechas y estado."""

    origen: OrigenDato
    creado_en: str | None
    modificado_en: str | None = None
    estado: str | None = None


class FuenteOut(BaseModel):
    """Fuente documental de un registro del catalogo (REQ-29 AC6)."""

    codigo_fuente: str
    tipo: str
    url: str
    version_academica: str | None = None
    fecha_documento: str | None = None
    fecha_consulta: str | None = None
    metodo_verificacion: str | None = None
