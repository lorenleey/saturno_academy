"""ConflictService: conflictos entre competencias declaradas y acreditadas (RN-20, REQ-22 AC4).

Hay conflicto SOLO si, para la misma competencia, existe una ``declarada`` con
nivel y una ``acreditada`` (con su evidencia de competencia) con nivel, y ambos
niveles son distintos (incompatibles). Una inferida muestra confianza y no
nivel, asi que nunca genera conflicto. Ambos datos permanecen visibles y el
sistema no resuelve el conflicto: solo registra si el estudiante lo ha revisado.
"""

from __future__ import annotations

import sqlite3

from app.core.errors import no_encontrado
from app.core.tiempo import ahora_iso
from app.repositories import conflicto_repo
from app.schemas.profile import CompetenciaRefOut, ConflictoOut, ConflictoRefOut


def hay_conflicto(nivel_declarado: str | None, nivel_acreditado: str | None) -> bool:
    """Afirmaciones comparables (ambas con nivel) e incompatibles (distintas)."""
    return nivel_declarado is not None and nivel_acreditado is not None and nivel_declarado != nivel_acreditado


def sincronizar(
    db: sqlite3.Connection,
    estudiante_id: int,
    competencia_id: int,
    ahora: str | None = None,
    nivel_declarado_cambiado: bool = False,
) -> None:
    """Crea, reabre o retira el conflicto de una competencia. No hace commit."""
    ahora = ahora or ahora_iso()
    declarada = conflicto_repo.declarada_de(db, estudiante_id, competencia_id)
    acreditada = conflicto_repo.acreditada_con_evidencia(db, estudiante_id, competencia_id)
    if declarada is None or acreditada is None or not hay_conflicto(declarada["nivel"], acreditada["nivel"]):
        conflicto_repo.delete_de_competencia(db, estudiante_id, competencia_id)
        return
    existente = conflicto_repo.conflicto_de(db, declarada["id"], acreditada["id"])
    if existente is None:
        conflicto_repo.delete_de_competencia(db, estudiante_id, competencia_id)
        conflicto_repo.insert_conflicto(db, estudiante_id, competencia_id, declarada["id"], acreditada["id"], ahora)
    elif nivel_declarado_cambiado and existente["estado"] != "pendiente":
        # El estudiante cambio su afirmacion y sigue siendo incompatible: vuelve a revision.
        conflicto_repo.reabrir(db, existente["id"], ahora)


def _ref(f: sqlite3.Row) -> ConflictoRefOut:
    return ConflictoRefOut(
        id=f["id"],
        estado=f["estado"],
        detectado_en=f["detectado_en"],
        revisado_en=f["revisado_en"],
        nivel_declarado=f["nivel_declarado"],
        nivel_acreditado=f["nivel_acreditado"],
    )


def conflictos_por_competencia(db: sqlite3.Connection, estudiante_id: int) -> dict[int, ConflictoRefOut]:
    return {f["competencia_id"]: _ref(f) for f in conflicto_repo.list_conflictos(db, estudiante_id)}


def list_conflicts(db: sqlite3.Connection, estudiante_id: int) -> list[ConflictoOut]:
    return [
        ConflictoOut(
            **_ref(f).model_dump(),
            competencia=CompetenciaRefOut(
                id=f["competencia_id"], codigo=f["competencia_codigo"], nombre=f["competencia_nombre"]
            ),
        )
        for f in conflicto_repo.list_conflictos(db, estudiante_id)
    ]


def mark_reviewed(db: sqlite3.Connection, estudiante_id: int, conflicto_id: int) -> ConflictoOut:
    """Marca el conflicto como revisado por el estudiante (idempotente). No resuelve nada."""
    fila = conflicto_repo.get_conflicto(db, estudiante_id, conflicto_id)
    if fila is None:
        raise no_encontrado()
    if fila["estado"] != "revisado_por_estudiante":
        conflicto_repo.marcar_revisado(db, conflicto_id, ahora_iso())
        db.commit()
    return next(c for c in list_conflicts(db, estudiante_id) if c.id == conflicto_id)
