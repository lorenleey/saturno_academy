"""Pruebas de autorizacion por rol y asignacion (tareas 3.3 y 3.5).

Usan una app minima con los manejadores reales de la API y las dependencias
reales, para probar la autorizacion con independencia de los routers finales.
"""

from __future__ import annotations

import sqlite3

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.auth.deps import CurrentUser
from app.auth.permissions import require_mentor_for, require_student_self
from app.core.errors import registrar_manejadores

from conftest import id_usuario

_mini = FastAPI()
registrar_manejadores(_mini)


@_mini.get("/m/{student_id}")
def _ruta_mentor(student_id: int = Depends(require_mentor_for)) -> dict:
    return {"estudiante": student_id}


@_mini.get("/e")
def _ruta_estudiante(user: CurrentUser = Depends(require_student_self)) -> dict:
    return {"usuario": user.id}


@pytest.fixture()
def c(db_path, monkeypatch):
    monkeypatch.setenv("SATURNO_DB_PATH", str(db_path))
    monkeypatch.setenv("DEMO_MODE", "true")
    from app.main import app

    with TestClient(app) as real, TestClient(_mini) as mini:
        # `real` solo se usa para obtener tokens con el login demo real
        c = type("C", (), {})()
        c.real, c.mini = real, mini
        yield c


def _token(c, user_id):
    return c.real.post("/api/v1/auth/demo-login", json={"user_id": user_id}).json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _filas_log(db_path):
    conn = sqlite3.connect(str(db_path))
    try:
        return conn.execute(
            "SELECT mentor_id, estudiante_id_solicitado, recurso, resultado FROM acceso_mentor_log ORDER BY id"
        ).fetchall()
    finally:
        conn.close()


# --------------------------------------------------------------------------- 3.3


def test_mentor_asignado_accede(c, db_path):
    m1, lucia = id_usuario(db_path, "Mentor 1"), id_usuario(db_path, "Lucía")
    r = c.mini.get(f"/m/{lucia}", headers=_auth(_token(c, m1)))
    assert r.status_code == 200
    assert r.json() == {"estudiante": lucia}


def test_desactivar_la_asignacion_cambia_200_por_denegacion_en_la_siguiente_llamada(c, db_path):
    m1, lucia = id_usuario(db_path, "Mentor 1"), id_usuario(db_path, "Lucía")
    cab = _auth(_token(c, m1))
    assert c.mini.get(f"/m/{lucia}", headers=cab).status_code == 200

    conn = sqlite3.connect(str(db_path))
    conn.execute("UPDATE asignacion SET activa = 0 WHERE mentor_id = ? AND estudiante_id = ?", (m1, lucia))
    conn.commit()
    conn.close()

    # Mismo token, misma peticion: ahora denegada (sin cache de permisos)
    assert c.mini.get(f"/m/{lucia}", headers=cab).status_code == 404

    conn = sqlite3.connect(str(db_path))
    conn.execute("UPDATE asignacion SET activa = 1 WHERE mentor_id = ? AND estudiante_id = ?", (m1, lucia))
    conn.commit()
    conn.close()
    assert c.mini.get(f"/m/{lucia}", headers=cab).status_code == 200


def test_estudiante_no_puede_usar_rutas_de_mentor(c, db_path):
    lucia = id_usuario(db_path, "Lucía")
    r = c.mini.get(f"/m/{lucia}", headers=_auth(_token(c, lucia)))
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


def test_mentor_no_puede_usar_rutas_de_estudiante(c, db_path):
    r = c.mini.get("/e", headers=_auth(_token(c, id_usuario(db_path, "Mentor 1"))))
    assert r.status_code == 403


def test_estudiante_accede_a_su_ruta(c, db_path):
    lucia = id_usuario(db_path, "Lucía")
    r = c.mini.get("/e", headers=_auth(_token(c, lucia)))
    assert r.status_code == 200
    assert r.json() == {"usuario": lucia}


def test_sin_token_devuelve_401_en_ambas_rutas(c, db_path):
    assert c.mini.get("/e").status_code == 401
    assert c.mini.get(f"/m/{id_usuario(db_path, 'Lucía')}").status_code == 401


def test_mentor_sin_asignacion_recibe_404(c, db_path):
    m2, lucia = id_usuario(db_path, "Mentor 2"), id_usuario(db_path, "Lucía")
    assert c.mini.get(f"/m/{lucia}", headers=_auth(_token(c, m2))).status_code == 404


def test_un_mentor_no_es_un_estudiante_asignable(c, db_path):
    m1, m2 = id_usuario(db_path, "Mentor 1"), id_usuario(db_path, "Mentor 2")
    assert c.mini.get(f"/m/{m2}", headers=_auth(_token(c, m1))).status_code == 404


# --------------------------------------------------------------------------- 3.5


def _huella(r):
    return (r.status_code, r.content, dict(r.headers))


def test_denegacion_identica_byte_a_byte_a_estudiante_inexistente(c, db_path):
    """Mentor 2 pide a Lucia (no asignada) vs un student_id inexistente."""
    m2, lucia = id_usuario(db_path, "Mentor 2"), id_usuario(db_path, "Lucía")
    cab = _auth(_token(c, m2))
    no_asignada = c.mini.get(f"/m/{lucia}", headers=cab)
    inexistente = c.mini.get("/m/99999", headers=cab)
    assert no_asignada.status_code == inexistente.status_code == 404
    assert _huella(no_asignada) == _huella(inexistente)


def test_denegacion_identica_para_mentor_que_ya_no_esta_asignado(c, db_path):
    m1, lucia = id_usuario(db_path, "Mentor 1"), id_usuario(db_path, "Lucía")
    cab = _auth(_token(c, m1))
    conn = sqlite3.connect(str(db_path))
    conn.execute("UPDATE asignacion SET activa = 0 WHERE mentor_id = ? AND estudiante_id = ?", (m1, lucia))
    conn.commit()
    conn.close()
    desactivada = c.mini.get(f"/m/{lucia}", headers=cab)
    inexistente = c.mini.get("/m/88888", headers=cab)
    assert _huella(desactivada) == _huella(inexistente)


def test_id_fuera_de_rango_no_rompe_y_se_deniega_igual(c, db_path):
    cab = _auth(_token(c, id_usuario(db_path, "Mentor 2")))
    enorme = c.mini.get(f"/m/{2**70}", headers=cab)
    normal = c.mini.get("/m/99999", headers=cab)
    assert enorme.status_code == 404
    assert _huella(enorme) == _huella(normal)


def test_los_intentos_denegados_se_registran_sin_contenido(c, db_path):
    m2, lucia = id_usuario(db_path, "Mentor 2"), id_usuario(db_path, "Lucía")
    cab = _auth(_token(c, m2))
    c.mini.get(f"/m/{lucia}", headers=cab)
    c.mini.get("/m/99999", headers=cab)
    filas = _filas_log(db_path)
    assert [(f[0], f[1], f[3]) for f in filas] == [(m2, lucia, "denegado"), (m2, 99999, "denegado")]
    # Solo la plantilla de la ruta, nunca la URL real ni contenido
    assert all(f[2] == "/m/{student_id}" for f in filas)


def test_el_acceso_permitido_tambien_se_registra(c, db_path):
    m1, lucia = id_usuario(db_path, "Mentor 1"), id_usuario(db_path, "Lucía")
    c.mini.get(f"/m/{lucia}", headers=_auth(_token(c, m1)))
    assert [(f[0], f[1], f[3]) for f in _filas_log(db_path)] == [(m1, lucia, "permitido")]


def test_el_403_por_rol_no_registra_acceso_de_mentor(c, db_path):
    lucia = id_usuario(db_path, "Lucía")
    c.mini.get(f"/m/{lucia}", headers=_auth(_token(c, lucia)))
    assert _filas_log(db_path) == []
