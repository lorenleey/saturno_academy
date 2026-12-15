"""Comprobaciones de invariantes sobre el ESTADO PERSISTIDO de las inferencias.

Se usan en las pruebas de regresion y de propiedades del cierre correctivo del
Bloque 4. No es un modulo de pruebas (no empieza por ``test_``).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.db.connection import get_connection
from app.inference.engine import evaluate
from app.repositories import inferencia_repo
from app.services import inference_service

ESTADOS = {"pendiente", "confirmada", "rechazada"}


def instantanea(db_path: Path | str, estudiante_id: int) -> dict:
    """Todo lo persistido de las inferencias de un estudiante (para comparar antes/despues)."""
    conn = get_connection(db_path)
    try:
        inferidas = [
            tuple(r)
            for r in conn.execute(
                "SELECT id, competencia_id, estado_inferencia, grado_confianza, score, explicacion, regla_version, "
                "nuevas_evidencias, modificado_en FROM competencia_estudiante WHERE estudiante_id = ? AND origen = 'inferida' ORDER BY id",
                (estudiante_id,),
            )
        ]
        evidencias = [
            tuple(r)
            for r in conn.execute(
                "SELECT ie.competencia_estudiante_id, ie.tipo_fuente, ie.fuente_id, ie.regla_id, ie.puntos, ie.incorporada_en, ie.revisada "
                "FROM inferencia_evidencia ie JOIN competencia_estudiante ce ON ce.id = ie.competencia_estudiante_id "
                "WHERE ce.estudiante_id = ? ORDER BY 1, 2, 3",
                (estudiante_id,),
            )
        ]
        eventos = [tuple(r) for r in conn.execute("SELECT id, competencia_estudiante_id, accion, fecha, usuario_id FROM inferencia_evento ORDER BY id")]
        return {"inferidas": inferidas, "evidencias": evidencias, "eventos": eventos}
    finally:
        conn.close()


def eventos_sin_vinculo(db_path: Path | str) -> list[tuple]:
    conn = get_connection(db_path)
    try:
        return [tuple(r) for r in conn.execute(
            "SELECT id, accion, fecha, usuario_id FROM inferencia_evento WHERE competencia_estudiante_id IS NULL ORDER BY id")]
    finally:
        conn.close()


def _fuente_valida(conn: sqlite3.Connection, estudiante_id: int, tipo: str, fuente_id: int) -> bool:
    if tipo == "experiencia":
        sql = "SELECT 1 FROM experiencia WHERE id = ? AND estudiante_id = ?"
    elif tipo == "evidencia_experiencia":
        sql = "SELECT 1 FROM evidencia WHERE id = ? AND estudiante_id = ? AND tipo_evidencia = 'de_experiencia'"
    elif tipo == "asignatura":
        sql = ("SELECT 1 FROM matricula WHERE asignatura_id = ? AND estudiante_id = ? AND estado = 'aprobada'")
    else:
        return False
    return conn.execute(sql, (fuente_id, estudiante_id)).fetchone() is not None


def comprobar_invariantes(db_path: Path | str, estudiante_id: int) -> None:
    """Toda inferida persistida conserva al menos una evidencia valida y su contenido es
    coherente con las evidencias ACTUALES; el estado persistido es un punto fijo del motor."""
    conn = get_connection(db_path)
    try:
        filas = inferencia_repo.list_inferidas(conn, estudiante_id)
        estado = [inference_service._estado_existente(conn, f) for f in filas]
        candidatos = {
            c.competencia_id: c
            for c in evaluate(inference_service.construir_hechos(conn, estudiante_id), inference_service.cargar_reglas(conn), estado)
        }
        # Ni inferidas de mas (sin soporte) ni de menos (con soporte y no persistidas)
        assert {f["competencia_id"] for f in filas} == set(candidatos), "inferidas persistidas distintas de las que sustentan las evidencias"
        for f in filas:
            c = candidatos[f["competencia_id"]]
            evidencias = inferencia_repo.evidencias_sustentantes(conn, f["id"])
            assert evidencias, f"inferida {f['id']} sin evidencia sustentante"
            persistidas = {(e["tipo_fuente"], e["fuente_id"]): e["puntos"] for e in evidencias}
            assert len(persistidas) == len(evidencias), "evidencia duplicada"
            assert persistidas == {e.clave: e.puntos for e in c.evidencias}, "evidencias persistidas desfasadas"
            for (tipo, fuente_id) in persistidas:
                assert _fuente_valida(conn, estudiante_id, tipo, fuente_id), f"evidencia {tipo}:{fuente_id} inexistente o ajena"
            assert f["estado_inferencia"] in ESTADOS
            assert (f["score"], f["grado_confianza"], f["explicacion"], f["regla_version"]) == (
                c.score, c.grado_confianza, c.explicacion, c.regla_version), "contenido desfasado de las evidencias actuales"
            assert f["score"] == min(8, sum(persistidas.values()))
            # punto fijo: reevaluar no cambia la decision ni reabre nada
            assert c.estado_inferencia == f["estado_inferencia"] and not c.reabierta
            assert c.nuevas_evidencias == bool(f["nuevas_evidencias"])
            if f["estado_inferencia"] == "rechazada":
                assert not f["nuevas_evidencias"]
        # Sin filas huerfanas
        assert conn.execute(
            "SELECT COUNT(*) FROM inferencia_evidencia WHERE competencia_estudiante_id NOT IN (SELECT id FROM competencia_estudiante)"
        ).fetchone()[0] == 0
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()
