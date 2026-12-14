"""Fixtures compartidas de las pruebas de la API (Bloque 3).

- ``seeded_db_path`` (sesion): ejecuta UNA vez el seed completo sobre una base
  temporal. Las pruebas de solo lectura la usan directamente.
- ``db_path`` (funcion): copia de la base sembrada para pruebas que modifican
  datos.
- ``client``: ``TestClient`` apuntando a ``db_path`` con ``DEMO_MODE=true``.
"""

from __future__ import annotations

import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
for ruta in (BACKEND_DIR, REPO_ROOT):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

from app.db.seed import ejecutar_seed  # noqa: E402


@pytest.fixture(scope="session")
def seeded_db_path(tmp_path_factory) -> Path:
    ruta = tmp_path_factory.mktemp("api_seed") / "saturno_base.db"
    ejecutar_seed(ruta)
    return ruta


@pytest.fixture()
def db_path(seeded_db_path, tmp_path) -> Path:
    destino = tmp_path / "saturno.db"
    shutil.copyfile(seeded_db_path, destino)
    return destino


@pytest.fixture()
def client(db_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setenv("SATURNO_DB_PATH", str(db_path))
    monkeypatch.setenv("DEMO_MODE", "true")
    with TestClient(app) as c:
        yield c


def id_usuario(db_path: Path | str, nombre: str) -> int:
    """Id de un usuario sintetico por su nombre ficticio."""
    conn = sqlite3.connect(str(db_path))
    try:
        fila = conn.execute("SELECT id FROM usuario WHERE nombre_demo = ?", (nombre,)).fetchone()
    finally:
        conn.close()
    assert fila is not None, f"No existe el usuario sintetico {nombre!r}"
    return fila[0]


@pytest.fixture()
def auth(client, db_path):
    """``auth("Lucía")`` -> cabeceras Bearer de esa persona demo."""

    def _auth(nombre: str) -> dict[str, str]:
        r = client.post("/api/v1/auth/demo-login", json={"user_id": id_usuario(db_path, nombre)})
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _auth


def sql(db_path: Path | str, consulta: str, params: tuple = ()):
    """Ejecuta SQL directo sobre la base de pruebas (con commit) y devuelve las filas."""
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        filas = conn.execute(consulta, params).fetchall()
        conn.commit()
        return filas
    finally:
        conn.close()


class ContextoPBT:
    """Cliente y base compartidos por todos los ejemplos de una prueba de propiedades."""

    def __init__(self, client, db_path: Path):
        self.client = client
        self.db_path = db_path
        conn = sqlite3.connect(str(db_path))
        try:
            self.usuarios = {n: (i, r) for i, n, r in conn.execute("SELECT id, nombre_demo, rol FROM usuario")}
        finally:
            conn.close()

    def headers(self, nombre: str) -> dict[str, str]:
        from app.auth.security import crear_token

        usuario_id, rol = self.usuarios[nombre]
        return {"Authorization": f"Bearer {crear_token(usuario_id, rol)[0]}"}

    def id(self, nombre: str) -> int:
        return self.usuarios[nombre][0]

    def sql(self, consulta: str, params: tuple = ()):
        return sql(self.db_path, consulta, params)

    def restaurar(self) -> None:
        """Vuelve a la base sembrada (estado de partida identico para cada ejemplo)."""
        for sufijo in ("-wal", "-shm"):
            Path(str(self.db_path) + sufijo).unlink(missing_ok=True)
        shutil.copyfile(self.semilla, self.db_path)


@pytest.fixture(scope="module")
def pbt(seeded_db_path, tmp_path_factory):
    """Contexto de ambito modulo (Hypothesis no admite fixtures de funcion)."""
    from fastapi.testclient import TestClient

    from app.main import app

    destino = tmp_path_factory.mktemp("pbt") / "saturno.db"
    shutil.copyfile(seeded_db_path, destino)
    mp = pytest.MonkeyPatch()
    mp.setenv("SATURNO_DB_PATH", str(destino))
    mp.setenv("DEMO_MODE", "true")
    try:
        with TestClient(app) as c:
            ctx = ContextoPBT(c, destino)
            ctx.semilla = seeded_db_path
            yield ctx
    finally:
        mp.undo()
