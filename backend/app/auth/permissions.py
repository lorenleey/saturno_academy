"""Autorizacion por rol y asignacion (tareas 3.3 y 3.5, design.md "Matriz de permisos").

- :func:`require_student_self`: solo el rol estudiante; las rutas ``/me/*``
  operan siempre sobre el propio usuario del token (nunca sobre un id de la
  peticion), de modo que un estudiante solo puede acceder a su propio perfil.
- :func:`require_mentor_for`: solo el rol mentor, y solo sobre estudiantes con
  asignacion ACTIVA en ese instante. La asignacion se consulta en la BD en
  cada peticion, sin cache, por lo que desactivarla revoca el acceso en la
  peticion siguiente (REQ-23 AC4).

Un rol incorrecto produce un 403 generico. Un mentor sin asignacion activa
sobre el estudiante recibe la MISMA respuesta que si el estudiante no
existiera (404 uniforme, REQ-20 AC3 y REQ-23 AC2): ambos casos pasan por
:func:`_denegar_acceso_mentor`, una unica ruta de codigo, y el intento se
registra en ``acceso_mentor_log`` sin contenido (REQ-23 AC3).
"""

from __future__ import annotations

import sqlite3

from fastapi import Depends, Request

from app.api.deps import get_db
from app.auth.deps import CurrentUser, get_current_user
from app.core.errors import AppError, no_encontrado, prohibido
from app.repositories import usuario_repo

ROL_ESTUDIANTE = "estudiante"
ROL_MENTOR = "mentor"

_ID_VALIDO_MIN = 1
_ID_VALIDO_MAX = 2**63 - 1


def require_student_self(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Exige rol estudiante. Un mentor recibe 403 generico."""
    if user.rol != ROL_ESTUDIANTE:
        raise prohibido()
    return user


def require_mentor(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Exige rol mentor (rutas de mentor sin estudiante concreto). Un estudiante recibe 403."""
    if user.rol != ROL_MENTOR:
        raise prohibido()
    return user


def _recurso(request: Request) -> str:
    """Plantilla de la ruta (p. ej. ``/api/v1/mentor/students/{student_id}/summary``).

    Es la plantilla, no la URL real: no contiene datos ni el id solicitado.
    """
    ruta = request.scope.get("route")
    return str(getattr(ruta, "path", request.url.path))


def _denegar_acceso_mentor(
    db: sqlite3.Connection, mentor_id: int, student_id: int, recurso: str
) -> AppError:
    """Registra el intento denegado y devuelve el 404 uniforme.

    Se usa tanto para "estudiante inexistente" como para "sin asignacion
    activa": la respuesta no depende de cual de los dos casos ocurrio.
    """
    # Un id fuera del rango de INTEGER de SQLite nunca puede existir; se
    # registra como 0 para no provocar un error distinto (y distinguible).
    id_registrable = student_id if _ID_VALIDO_MIN <= student_id <= _ID_VALIDO_MAX else 0
    usuario_repo.log_mentor_access(db, mentor_id, id_registrable, recurso, "denegado")
    db.commit()
    return no_encontrado()


def require_mentor_for(
    student_id: int,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
) -> int:
    """Autoriza a un mentor sobre ``student_id`` y devuelve ese id.

    Orden: 401 (token) -> 403 (rol) -> 404 uniforme (sin asignacion activa).
    Registra el acceso permitido o denegado.
    """
    if user.rol != ROL_MENTOR:
        raise prohibido()

    recurso = _recurso(request)
    if not _ID_VALIDO_MIN <= student_id <= _ID_VALIDO_MAX or not usuario_repo.has_active_assignment(
        db, user.id, student_id
    ):
        raise _denegar_acceso_mentor(db, user.id, student_id, recurso)

    usuario_repo.log_mentor_access(db, user.id, student_id, recurso, "permitido")
    db.commit()
    return student_id
