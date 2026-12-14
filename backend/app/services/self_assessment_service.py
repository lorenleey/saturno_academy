"""Autoevaluacion de resultados de aprendizaje (REQ-30 AC8, RN-24).

Es una afirmacion del propio estudiante sobre un resultado de una de SUS
asignaturas. Se registra con origen ``autoevaluado`` y NO acredita, NO confirma
inferencias y NO alimenta el motor: este modulo no importa el motor ni crea
filas en ``acreditacion`` ni en ``competencia_estudiante``.
"""

from __future__ import annotations

import sqlite3
from typing import Literal

from app.core.errors import conflicto, no_encontrado
from app.core.tiempo import ahora_iso
from app.repositories import autoevaluacion_repo, experiencia_repo
from app.schemas.profile import AutoevaluacionOut
from app.services.profile_service import autoevaluacion_out

Ambito = Literal["global", "asignatura"]


def _validar_resultado(db: sqlite3.Connection, estudiante_id: int, matricula_id: int, resultado_id: int, ambito: Ambito):
    """404 si la matricula no es del estudiante o el resultado no pertenece a esa asignatura."""
    matricula = autoevaluacion_repo.get_matricula(db, estudiante_id, matricula_id)
    if matricula is None:
        raise no_encontrado()
    if ambito == "global":
        existe = autoevaluacion_repo.resultado_global_de_asignatura(db, matricula["asignatura_id"], resultado_id)
    else:
        existe = autoevaluacion_repo.resultado_propio_de_asignatura(db, matricula["asignatura_id"], resultado_id)
    if not existe:
        raise no_encontrado()


def self_assess(
    db: sqlite3.Connection, estudiante_id: int, matricula_id: int, resultado_id: int, ambito: Ambito
) -> AutoevaluacionOut:
    _validar_resultado(db, estudiante_id, matricula_id, resultado_id, ambito)
    if autoevaluacion_repo.get_autoevaluacion(db, estudiante_id, matricula_id, ambito, resultado_id) is not None:
        raise conflicto("Ya has autoevaluado este resultado de aprendizaje")
    autoevaluacion_repo.insert_autoevaluacion(db, estudiante_id, matricula_id, ambito, resultado_id, ahora_iso())
    db.commit()
    return autoevaluacion_out(autoevaluacion_repo.get_autoevaluacion(db, estudiante_id, matricula_id, ambito, resultado_id))


def remove(
    db: sqlite3.Connection, estudiante_id: int, matricula_id: int, resultado_id: int, ambito: Ambito
) -> None:
    fila = autoevaluacion_repo.get_autoevaluacion(db, estudiante_id, matricula_id, ambito, resultado_id)
    if fila is None:
        raise no_encontrado()
    autoevaluacion_repo.delete_autoevaluacion(db, fila["id"])
    experiencia_repo.registrar_eliminacion(db, "autoevaluaciones", estudiante_id, ahora_iso())
    db.commit()
