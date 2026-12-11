"""Rutas de autenticacion demo (tarea 3.2): login por persona, personas y /me."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends

from app.api.deps import get_db
from app.auth.deps import CurrentUser, get_current_user
from app.auth.security import crear_token
from app.core.config import demo_mode_enabled
from app.core.errors import no_encontrado
from app.repositories import usuario_repo
from app.schemas.auth import DemoLoginIn, DemoLoginOut, PersonaDemoOut, PersonasOut, UsuarioOut

router = APIRouter(tags=["auth"])

AVISO_DEMO = "Datos y personas ficticias"

# Escenario ilustrado por cada persona sembrada (texto de las tarjetas del
# selector de persona). Solo describe a las personas del seed sintetico.
_ESCENARIOS_ESTUDIANTES = {
    "Lucía": "Escenario A: primer curso completo",
    "Marcos": "Escenario A: primer curso y Estadística II",
    "Sofía": "Escenario B: disponibilidad que cambia con el tiempo",
    "Daniel": "Escenario C: inferencia pendiente de revisar",
    "Elena": "Escenario F: solo expediente, sin perfil",
    "Pablo": "Escenario G: inferencia con nuevas evidencias",
    "Irene": "Escenario D: necesidades funcionales del catálogo",
}


def _exigir_modo_demo() -> None:
    # 404 (no 403): con el modo demo desactivado la ruta no existe a efectos prácticos.
    if not demo_mode_enabled():
        raise no_encontrado()


def _escenario(db: sqlite3.Connection, usuario: sqlite3.Row) -> str:
    if usuario["rol"] == "mentor":
        n = usuario_repo.count_assigned_students(db, usuario["id"])
        return f"Escenario E: mentor con {n} estudiante{'s' if n != 1 else ''} asignado{'s' if n != 1 else ''}"
    return _ESCENARIOS_ESTUDIANTES.get(usuario["nombre_demo"], "Persona demo")


@router.post("/auth/demo-login", response_model=DemoLoginOut)
def demo_login(datos: DemoLoginIn, db: sqlite3.Connection = Depends(get_db)) -> DemoLoginOut:
    """Token firmado para una persona sembrada (requiere ``DEMO_MODE=true``)."""
    _exigir_modo_demo()
    usuario = usuario_repo.get_by_id(db, datos.user_id)
    if usuario is None:
        raise no_encontrado("Persona demo no encontrada")
    token, expira_en = crear_token(usuario["id"], usuario["rol"])
    return DemoLoginOut(
        access_token=token,
        expires_in=expira_en,
        usuario=UsuarioOut(id=usuario["id"], nombre_demo=usuario["nombre_demo"], rol=usuario["rol"]),
    )


@router.get("/auth/personas", response_model=PersonasOut)
def personas_demo(db: sqlite3.Connection = Depends(get_db)) -> PersonasOut:
    """Lista de personas demo para el selector de la pantalla de inicio."""
    _exigir_modo_demo()
    return PersonasOut(
        aviso=AVISO_DEMO,
        personas=[
            PersonaDemoOut(
                id=u["id"],
                nombre_demo=u["nombre_demo"],
                rol=u["rol"],
                escenario=_escenario(db, u),
            )
            for u in usuario_repo.list_all(db)
        ],
    )


@router.get("/me", response_model=UsuarioOut)
def usuario_actual(user: CurrentUser = Depends(get_current_user)) -> UsuarioOut:
    """Usuario y rol actuales (ambos roles)."""
    return UsuarioOut(id=user.id, nombre_demo=user.nombre_demo, rol=user.rol)
