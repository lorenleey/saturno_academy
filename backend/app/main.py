"""Punto de entrada minimo de la API del Sistema 01 (Saturno Academy UFV).

Arranque local:
    uvicorn app.main:app --reload
"""

from fastapi import FastAPI

app = FastAPI(title="Saturno Academy UFV - Sistema 01")


@app.get("/")
def read_root() -> dict:
    """Endpoint raiz usado para verificar que el servidor arranca correctamente."""
    return {"status": "ok", "service": "saturno-academy-sistema-01"}
