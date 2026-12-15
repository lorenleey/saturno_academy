"""Migracion 008: eventos de inferencia desvinculables (trazabilidad minima, REQ-07 AC4).

Se comprueba sobre una instalacion limpia, sobre una base ya existente con
eventos (las migraciones 001-007 aplicadas antes) y la integridad referencial.
"""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.db.migrate import MIGRATIONS_DIR, run_migrations

MIGRACION_008 = "008_inferencia_evento_desvinculable"


def _tabla_evento(conn):
    return conn.execute("SELECT sql FROM sqlite_master WHERE name = 'inferencia_evento'").fetchone()[0]


def _columnas(conn):
    return {r["name"]: r for r in conn.execute("PRAGMA table_info(inferencia_evento)")}


def _fk(conn):
    return [dict(r) for r in conn.execute("PRAGMA foreign_key_list(inferencia_evento)")]


@pytest.fixture()
def antiguos(tmp_path) -> Path:
    """Directorio con SOLO las migraciones anteriores a la 008 (base ya existente)."""
    destino = tmp_path / "migraciones_antiguas"
    destino.mkdir()
    for fichero in MIGRATIONS_DIR.glob("*.sql"):
        if fichero.stem < MIGRACION_008:
            shutil.copy(fichero, destino / fichero.name)
    return destino


def _sembrar_eventos(conn):
    """Estudiante con dos competencias inferidas y tres eventos (base previa a la 008)."""
    est = conn.execute("INSERT INTO usuario (nombre_demo, rol) VALUES ('Est', 'estudiante')").lastrowid
    otro = conn.execute("INSERT INTO usuario (nombre_demo, rol) VALUES ('Otro', 'estudiante')").lastrowid
    comp = conn.execute("INSERT INTO competencia (codigo, nombre) VALUES ('C1', 'C1')").lastrowid
    comp2 = conn.execute("INSERT INTO competencia (codigo, nombre) VALUES ('C2', 'C2')").lastrowid
    ids = []
    for c in (comp, comp2):
        ids.append(
            conn.execute(
                "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen, estado_inferencia, "
                "grado_confianza, explicacion) VALUES (?, ?, 'inferida', 'pendiente', 'bajo', 'Inferida porque x.')",
                (est, c),
            ).lastrowid
        )
    eventos = [
        (ids[0], "rechazada", "2026-12-01T10:00:00.000Z", est),
        (ids[0], "reabierta_por_evidencia", "2026-12-02T10:00:00.000Z", est),
        (ids[1], "confirmada", "2026-12-03T10:00:00.000Z", otro),
    ]
    for e in eventos:
        conn.execute("INSERT INTO inferencia_evento (competencia_estudiante_id, accion, fecha, usuario_id) VALUES (?, ?, ?, ?)", e)
    conn.commit()
    return ids, est


# ------------------------------------------------------------------ instalacion limpia


def test_instalacion_limpia_aplica_la_008_y_deja_la_columna_nullable_con_set_null():
    conn = get_connection(":memory:")
    try:
        resultados = {r.version: r.applied for r in run_migrations(conn)}
        assert resultados[MIGRACION_008] is True
        col = _columnas(conn)["competencia_estudiante_id"]
        assert col["notnull"] == 0
        fk = next(f for f in _fk(conn) if f["from"] == "competencia_estudiante_id")
        assert (fk["table"], fk["on_delete"]) == ("competencia_estudiante", "SET NULL")
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()


def test_es_idempotente_la_segunda_ejecucion_no_reaplica():
    conn = get_connection(":memory:")
    try:
        run_migrations(conn)
        assert {r.version: r.applied for r in run_migrations(conn)}[MIGRACION_008] is False
    finally:
        conn.close()


def test_se_conservan_los_demas_checks_y_claves_foraneas():
    conn = get_connection(":memory:")
    try:
        run_migrations(conn)
        assert "CHECK" in _tabla_evento(conn) and "reabierta_por_evidencia" in _tabla_evento(conn)
        usuario = conn.execute("INSERT INTO usuario (nombre_demo, rol) VALUES ('E', 'estudiante')").lastrowid
        with pytest.raises(sqlite3.IntegrityError):  # accion invalida
            conn.execute("INSERT INTO inferencia_evento (competencia_estudiante_id, accion, usuario_id) VALUES (NULL, 'otra', ?)", (usuario,))
        with pytest.raises(sqlite3.IntegrityError):  # usuario inexistente
            conn.execute("INSERT INTO inferencia_evento (competencia_estudiante_id, accion, usuario_id) VALUES (NULL, 'rechazada', 99999)")
        with pytest.raises(sqlite3.IntegrityError):  # una competencia_estudiante inexistente sigue siendo invalida
            conn.execute("INSERT INTO inferencia_evento (competencia_estudiante_id, accion, usuario_id) VALUES (99999, 'rechazada', ?)", (usuario,))
        # NULL si es valido
        conn.execute("INSERT INTO inferencia_evento (competencia_estudiante_id, accion, usuario_id) VALUES (NULL, 'rechazada', ?)", (usuario,))
    finally:
        conn.close()


def test_el_indice_por_competencia_existe():
    conn = get_connection(":memory:")
    try:
        run_migrations(conn)
        indices = {r["name"] for r in conn.execute("PRAGMA index_list(inferencia_evento)")}
        assert "idx_inferencia_evento_competencia_estudiante" in indices
    finally:
        conn.close()


# ------------------------------------------------------------------ base existente


def test_sobre_una_base_existente_conserva_los_eventos_con_su_id_y_su_vinculo(antiguos, tmp_path):
    ruta = tmp_path / "existente.db"
    conn = get_connection(ruta)
    try:
        run_migrations(conn, migrations_dir=antiguos)
        assert _columnas(conn)["competencia_estudiante_id"]["notnull"] == 1  # esquema antiguo
        ids, est = _sembrar_eventos(conn)
        antes = [tuple(r) for r in conn.execute("SELECT id, competencia_estudiante_id, accion, fecha, usuario_id FROM inferencia_evento ORDER BY id")]
        assert len(antes) == 3

        resultados = {r.version: r.applied for r in run_migrations(conn)}  # ahora con la 008
        assert resultados[MIGRACION_008] is True
        assert _columnas(conn)["competencia_estudiante_id"]["notnull"] == 0
        despues = [tuple(r) for r in conn.execute("SELECT id, competencia_estudiante_id, accion, fecha, usuario_id FROM inferencia_evento ORDER BY id")]
        assert despues == antes
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()


def test_sobre_una_base_existente_los_eventos_posteriores_siguen_la_secuencia_de_ids(antiguos, tmp_path):
    conn = get_connection(tmp_path / "existente2.db")
    try:
        run_migrations(conn, migrations_dir=antiguos)
        ids, est = _sembrar_eventos(conn)
        run_migrations(conn)
        nuevo = conn.execute("INSERT INTO inferencia_evento (competencia_estudiante_id, accion, usuario_id) VALUES (?, 'confirmada', ?)", (ids[1], est)).lastrowid
        assert nuevo == 4
    finally:
        conn.close()


def test_una_base_existente_sin_eventos_tambien_migra(antiguos, tmp_path):
    conn = get_connection(tmp_path / "vacia.db")
    try:
        run_migrations(conn, migrations_dir=antiguos)
        run_migrations(conn)
        assert conn.execute("SELECT COUNT(*) FROM inferencia_evento").fetchone()[0] == 0
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def test_una_migracion_fallida_deja_la_tabla_original_intacta(antiguos, tmp_path):
    """Si la 008 falla a medias, el runner revierte y no queda ni tabla nueva ni datos perdidos."""
    conn = get_connection(tmp_path / "fallo.db")
    try:
        run_migrations(conn, migrations_dir=antiguos)
        ids, est = _sembrar_eventos(conn)
        rota = tmp_path / "con_error"
        shutil.copytree(antiguos, rota)
        sql = (MIGRATIONS_DIR / f"{MIGRACION_008}.sql").read_text(encoding="utf-8")
        # error provocado tras copiar y borrar: el rename apunta a una tabla inexistente
        (rota / f"{MIGRACION_008}.sql").write_text(sql.replace("RENAME TO inferencia_evento", "RENAME TO inferencia_evento; SELECT * FROM tabla_que_no_existe"), encoding="utf-8")
        with pytest.raises(sqlite3.Error):
            run_migrations(conn, migrations_dir=rota)
        assert conn.execute("SELECT COUNT(*) FROM inferencia_evento").fetchone()[0] == 3
        assert _columnas(conn)["competencia_estudiante_id"]["notnull"] == 1
        assert conn.execute("SELECT name FROM sqlite_master WHERE name = 'inferencia_evento_nueva'").fetchone() is None
        assert MIGRACION_008 not in {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}
    finally:
        conn.close()


# ------------------------------------------------------------------ comportamiento


def test_borrar_la_competencia_estudiante_conserva_el_evento_sin_referencia():
    conn = get_connection(":memory:")
    try:
        run_migrations(conn)
        ids, est = None, None
        est = conn.execute("INSERT INTO usuario (nombre_demo, rol) VALUES ('E', 'estudiante')").lastrowid
        comp = conn.execute("INSERT INTO competencia (codigo, nombre) VALUES ('C1', 'C1')").lastrowid
        ce = conn.execute(
            "INSERT INTO competencia_estudiante (estudiante_id, competencia_id, origen, estado_inferencia, grado_confianza, explicacion) "
            "VALUES (?, ?, 'inferida', 'pendiente', 'bajo', 'x')", (est, comp)).lastrowid
        ev = conn.execute("INSERT INTO inferencia_evento (competencia_estudiante_id, accion, fecha, usuario_id) VALUES (?, 'rechazada', '2026-01-01T00:00:00.000Z', ?)", (ce, est)).lastrowid
        conn.execute("DELETE FROM competencia_estudiante WHERE id = ?", (ce,))  # ON DELETE SET NULL
        fila = conn.execute("SELECT * FROM inferencia_evento WHERE id = ?", (ev,)).fetchone()
        assert (fila["competencia_estudiante_id"], fila["accion"], fila["fecha"], fila["usuario_id"]) == (
            None, "rechazada", "2026-01-01T00:00:00.000Z", est)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()
