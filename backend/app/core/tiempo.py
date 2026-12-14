"""Marca de tiempo ISO-8601 en UTC con milisegundos (convencion de design.md)."""

from __future__ import annotations

from datetime import datetime, timezone


def ahora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
