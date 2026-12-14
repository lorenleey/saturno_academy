"""Properties 1 y 2: autorizacion por rol/asignacion y denegacion indistinguible (3.6, 3.24)."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

CFG = settings(max_examples=100, deadline=None)

MENTORES = ["Mentor 1", "Mentor 2"]
ESTUDIANTES = ["Lucía", "Marcos", "Sofía", "Daniel", "Elena", "Pablo", "Irene"]
INEXISTENTE = 987_654_321


def _huella(r):
    return (r.status_code, r.content, dict(r.headers))


def _asignada(pbt, mentor: str, estudiante_id: int) -> bool:
    return bool(
        pbt.sql(
            "SELECT COUNT(*) FROM asignacion WHERE mentor_id = ? AND estudiante_id = ? AND activa = 1",
            (pbt.id(mentor), estudiante_id),
        )[0][0]
    )


# --------------------------------------------------------------------------- Property 2


def test_property_2_denegacion_indistinguible(pbt):
    """**Property 2: Denegación indistinguible**

    **Validates: Requirements 20.3, 23.2, 23.3**
    """
    todos = [pbt.id(n) for n in [*MENTORES, *ESTUDIANTES]]

    @CFG
    @given(
        mentor=st.sampled_from(MENTORES),
        objetivo=st.one_of(st.sampled_from(todos), st.integers(min_value=1, max_value=10**9)),
    )
    def propiedad(mentor, objetivo):
        if _asignada(pbt, mentor, objetivo):
            return  # solo importan los estudiantes SIN asignacion activa
        cab = pbt.headers(mentor)
        antes = pbt.sql("SELECT COUNT(*) FROM acceso_mentor_log WHERE resultado = 'denegado'")[0][0]
        r = pbt.client.get(f"/api/v1/mentor/students/{objetivo}/summary", headers=cab)
        ref = pbt.client.get(f"/api/v1/mentor/students/{INEXISTENTE}/summary", headers=cab)
        assert r.status_code == 404
        assert _huella(r) == _huella(ref)
        # y se registra el intento denegado (los dos de arriba)
        despues = pbt.sql("SELECT COUNT(*) FROM acceso_mentor_log WHERE resultado = 'denegado'")[0][0]
        assert despues == antes + 2

    propiedad()


# --------------------------------------------------------------------------- Property 1


def test_property_1_autorizacion_por_rol_y_asignacion(pbt):
    """**Property 1: Autorización por rol y asignación**

    **Validates: Requirements 1.1, 1.2, 1.3, 1.5, 20.1, 20.2, 20.5, 23.1, 23.4**
    """
    pares = [
        (m, e, i)
        for (m, e, i) in pbt.sql(
            "SELECT m.nombre_demo, e.nombre_demo, a.id FROM asignacion a "
            "JOIN usuario m ON m.id = a.mentor_id JOIN usuario e ON e.id = a.estudiante_id"
        )
    ]
    con_fila = {(m, e): i for m, e, i in pares}
    inicial = {i: 1 for _, _, i in pares}

    paso = st.tuples(
        st.sampled_from(MENTORES),
        st.sampled_from(ESTUDIANTES),
        st.sampled_from(["activar", "desactivar", "nada"]),
    )

    @CFG
    @given(pasos=st.lists(paso, min_size=1, max_size=10))
    def propiedad(pasos):
        # estado de partida y modelo
        modelo = {}
        for i, valor in inicial.items():
            pbt.sql("UPDATE asignacion SET activa = ? WHERE id = ?", (valor, i))
        for (m, e), i in con_fila.items():
            modelo[(m, e)] = True
        for mentor, estudiante, accion in pasos:
            fila = con_fila.get((mentor, estudiante))
            if fila is not None and accion != "nada":
                activa = accion == "activar"
                pbt.sql("UPDATE asignacion SET activa = ? WHERE id = ?", (int(activa), fila))
                modelo[(mentor, estudiante)] = activa
            permitido = modelo.get((mentor, estudiante), False)  # sin fila: nunca
            # La peticion INMEDIATAMENTE posterior al cambio ya refleja el estado
            r = pbt.client.get(
                f"/api/v1/mentor/students/{pbt.id(estudiante)}/summary", headers=pbt.headers(mentor)
            )
            assert (r.status_code == 200) == permitido, (mentor, estudiante, accion)
            assert r.status_code in (200, 404)
            # el listado de estudiantes sigue la misma regla
            lista = pbt.client.get("/api/v1/mentor/students", headers=pbt.headers(mentor)).json()["items"]
            assert (pbt.id(estudiante) in {s["id"] for s in lista}) == permitido

            # Un estudiante solo accede a SU perfil y nunca a rutas de mentor
            cab_est = pbt.headers(estudiante)
            perfil = pbt.client.get("/api/v1/me/profile", headers=cab_est).json()
            assert perfil["estudiante"]["id"] == pbt.id(estudiante)
            assert pbt.client.get(
                f"/api/v1/mentor/students/{pbt.id(estudiante)}/summary", headers=cab_est
            ).status_code == 403
            # ...ni un mentor a rutas de estudiante
            assert pbt.client.get("/api/v1/me/profile", headers=pbt.headers(mentor)).status_code == 403

    try:
        propiedad()
    finally:
        for i, valor in inicial.items():
            pbt.sql("UPDATE asignacion SET activa = ? WHERE id = ?", (valor, i))
