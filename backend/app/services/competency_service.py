"""CompetencyService: competencias declaradas (REQ-04, REQ-08)."""

from __future__ import annotations

import sqlite3

from app.core.errors import AppError, conflicto, no_encontrado
from app.repositories import experiencia_repo
from app.schemas.common import DataItemMeta
from app.schemas.profile import (
    CompetenciaDeclaradaOut,
    CompetenciaRefOut,
    DeclaredCompetenciesOut,
    DeclaredCompetencyIn,
    DeclaredCompetencyUpdateIn,
)
from app.services.experience_service import ahora_iso
from app.services.profile_service import build_declaradas

MSG_SIN_DECLARADAS = "Todavía no has declarado competencias."


def _salida(fila: sqlite3.Row) -> CompetenciaDeclaradaOut:
    return CompetenciaDeclaradaOut(
        id=fila["id"],
        competencia=CompetenciaRefOut(
            id=fila["competencia_id"], codigo=fila["competencia_codigo"], nombre=fila["competencia_nombre"]
        ),
        nivel=fila["nivel"],
        meta=DataItemMeta(origen="declarado", creado_en=fila["fecha_origen"], modificado_en=fila["modificado_en"]),
    )


def list_declared(db: sqlite3.Connection, estudiante_id: int) -> DeclaredCompetenciesOut:
    items = build_declaradas(db, estudiante_id)
    return DeclaredCompetenciesOut(items=items, mensaje=None if items else MSG_SIN_DECLARADAS)


def declare(db: sqlite3.Connection, estudiante_id: int, entrada: DeclaredCompetencyIn) -> CompetenciaDeclaradaOut:
    if experiencia_repo.get_competencia(db, entrada.competencia_id) is None:
        raise AppError(
            422,
            "validation_error",
            "Datos de entrada no validos",
            [{"loc": ["body", "competencia_id"], "msg": "La competencia no existe en la taxonomia", "type": "value_error"}],
        )
    if experiencia_repo.existe_declarada(db, estudiante_id, entrada.competencia_id):
        raise conflicto("Ya has declarado esta competencia")
    nuevo_id = experiencia_repo.insert_declarada(
        db, estudiante_id, entrada.competencia_id, entrada.nivel, ahora_iso()
    )
    db.commit()
    return _salida(experiencia_repo.get_declarada(db, estudiante_id, nuevo_id))


def update_declared(
    db: sqlite3.Connection, estudiante_id: int, declarada_id: int, entrada: DeclaredCompetencyUpdateIn
) -> CompetenciaDeclaradaOut:
    if experiencia_repo.get_declarada(db, estudiante_id, declarada_id) is None:
        raise no_encontrado()
    ahora = ahora_iso()
    experiencia_repo.update_declarada(db, declarada_id, entrada.nivel, ahora)
    experiencia_repo.registrar_modificacion(db, "competencias_declaradas", estudiante_id, ahora)
    db.commit()
    return _salida(experiencia_repo.get_declarada(db, estudiante_id, declarada_id))


def delete_declared(db: sqlite3.Connection, estudiante_id: int, declarada_id: int) -> None:
    if experiencia_repo.get_declarada(db, estudiante_id, declarada_id) is None:
        raise no_encontrado()
    experiencia_repo.delete_declarada(db, declarada_id)
    experiencia_repo.registrar_eliminacion(db, "competencias_declaradas", estudiante_id, ahora_iso())
    db.commit()
