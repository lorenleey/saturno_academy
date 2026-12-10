"""Runner de migraciones SQL para el Sistema 01 (Saturno Academy UFV).

Aplica, en orden numerico, los ficheros ``.sql`` encontrados en
``backend/app/db/migrations/`` sobre una conexion SQLite abierta con
:mod:`app.db.connection`. Es idempotente: una migracion ya aplicada
(registrada en la tabla ``schema_migrations``) no se vuelve a ejecutar.

Uso manual:
    python -m app.db.migrate
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from app.db.connection import get_connection

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


@dataclass(frozen=True)
class MigrationResult:
    """Resultado de aplicar una migracion."""

    version: str
    applied: bool


def _ensure_migrations_table(conn: sqlite3.Connection) -> None:
    """Crea la tabla de control de migraciones si no existe."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
        )
        """
    )
    conn.commit()


def _applied_versions(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {row["version"] for row in rows}


def _discover_migrations(migrations_dir: Path) -> list[Path]:
    """Lista los ficheros `.sql` de `migrations_dir` ordenados por nombre.

    El orden alfabetico de los nombres (p. ej. ``001_...sql``,
    ``002_...sql``) determina el orden de aplicacion.
    """
    if not migrations_dir.exists():
        return []
    return sorted(migrations_dir.glob("*.sql"), key=lambda p: p.name)


def run_migrations(
    conn: sqlite3.Connection, migrations_dir: Path | None = None
) -> list[MigrationResult]:
    """Aplica las migraciones pendientes sobre `conn`, en orden.

    Cada migracion se ejecuta dentro de su propia transaccion: si falla,
    se revierte y se detiene el proceso (no se intentan las siguientes).

    Args:
        conn: conexion SQLite abierta (ver :func:`app.db.connection.get_connection`).
        migrations_dir: directorio con los ficheros `.sql`. Por defecto,
            ``backend/app/db/migrations/``.

    Returns:
        Lista de :class:`MigrationResult`, una por migracion encontrada,
        indicando si se aplico en esta ejecucion o ya estaba aplicada.
    """
    directory = migrations_dir if migrations_dir is not None else MIGRATIONS_DIR

    _ensure_migrations_table(conn)
    already_applied = _applied_versions(conn)

    results: list[MigrationResult] = []
    for migration_file in _discover_migrations(directory):
        version = migration_file.stem

        if version in already_applied:
            results.append(MigrationResult(version=version, applied=False))
            continue

        sql_script = migration_file.read_text(encoding="utf-8")
        try:
            conn.executescript(sql_script)
            conn.execute(
                "INSERT INTO schema_migrations (version) VALUES (?)", (version,)
            )
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise

        results.append(MigrationResult(version=version, applied=True))

    return results


def main() -> None:
    """Punto de entrada manual: aplica migraciones sobre la BD configurada."""
    conn = get_connection()
    try:
        results = run_migrations(conn)
    finally:
        conn.close()

    if not results:
        print("No se encontraron migraciones en", MIGRATIONS_DIR)
        return

    for result in results:
        estado = "aplicada" if result.applied else "ya estaba aplicada"
        print(f"- {result.version}: {estado}")


if __name__ == "__main__":
    main()
