"""Punto de entrada de la API del Sistema 01 (Saturno Academy UFV).

Arranque local:
    uvicorn app.main:app --reload

El modo demo (login sin contrasena) requiere ``DEMO_MODE=true``.
"""

import sqlite3

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.deps import get_db
from app.core.config import API_PREFIX, cors_origins
from app.core.errors import registrar_manejadores

app = FastAPI(title="Saturno Academy UFV - Sistema 01")
registrar_manejadores(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/")
def read_root() -> dict:
    """Endpoint raiz usado para verificar que el servidor arranca correctamente."""
    return {"status": "ok", "service": "saturno-academy-sistema-01"}


def health(db: sqlite3.Connection = Depends(get_db)):
    """Estado de la API: comprueba que SQLite responde."""
    try:
        db.execute("SELECT 1").fetchone()
    except sqlite3.Error:
        return JSONResponse(status_code=503, content={"sqlite": "error"})
    return {"sqlite": "ok"}


# `/health` (sondeo de infraestructura) y `/api/v1/health` (mismo prefijo que
# el resto de la API) comparten la misma funcion.
app.add_api_route("/health", health, methods=["GET"], tags=["infraestructura"])
api_router = APIRouter(prefix=API_PREFIX)
api_router.add_api_route("/health", health, methods=["GET"], tags=["infraestructura"])
app.include_router(api_router)
