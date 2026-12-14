"""Property 20: conflictos solo entre afirmaciones comparables (tarea 4.16, RN-20)."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from test_api_conflictos import acreditar  # noqa: E402

CFG = settings(max_examples=100, deadline=None)
NIVELES = st.sampled_from([None, "basico", "intermedio", "avanzado"])
COMPETENCIAS = ["Desarrollo_Web", "Trabajo_en_Equipo", "Pensamiento_Critico"]
DECL = "/api/v1/me/competencies/declared"


def test_property_20_conflictos_solo_entre_afirmaciones_comparables(pbt):
    """**Property 20: Conflictos solo entre afirmaciones comparables**

    **Validates: Requirements 22.4**

    Hay conflicto si y solo si existe una afirmacion declarada y otra acreditada, ambas con
    nivel y con niveles incompatibles. Una inferida (sin nivel) nunca genera conflicto y
    ambas afirmaciones permanecen visibles.
    """

    @CFG
    @given(
        estudiante=st.sampled_from(["Lucía", "Pablo"]),  # Pablo ya tiene Desarrollo_Web inferida
        codigo=st.sampled_from(COMPETENCIAS),
        acreditada=st.one_of(st.just("ninguna"), NIVELES),
        declarada=NIVELES,
        cambios=st.lists(NIVELES, max_size=3),
        con_inferida=st.booleans(),
    )
    def propiedad(estudiante, codigo, acreditada, declarada, cambios, con_inferida):
        pbt.restaurar()
        h = pbt.headers(estudiante)
        cid = pbt.sql("SELECT id FROM competencia WHERE codigo = ?", (codigo,))[0][0]
        if acreditada != "ninguna":
            acreditar(pbt.db_path, estudiante, codigo, acreditada)
        if con_inferida and codigo == "Desarrollo_Web":
            pbt.client.post("/api/v1/me/experiences", headers=h, json={"tipo": "proyecto", "titulo": "Web", "temas": ["desarrollo_web"]})

        r = pbt.client.post(DECL, headers=h, json={"competencia_id": cid, "nivel": declarada})
        assert r.status_code == 201
        declarada_id, nivel_final = r.json()["id"], declarada
        for nuevo in cambios:
            assert pbt.client.put(f"{DECL}/{declarada_id}", headers=h, json={"nivel": nuevo}).status_code == 200
            nivel_final = nuevo

        nivel_acreditado = None if acreditada == "ninguna" else acreditada
        esperado = nivel_acreditado is not None and nivel_final is not None and nivel_acreditado != nivel_final
        filas = pbt.sql("SELECT competencia_id, declarada_id FROM conflicto_competencia")
        assert (len(filas) == 1) == esperado and len(filas) <= 1
        if esperado:
            assert filas[0][0] == cid and filas[0][1] == declarada_id
        # Una inferida nunca genera conflicto ni lleva nivel
        for i in pbt.client.get("/api/v1/me/competencies/inferred", headers=h).json()["items"]:
            assert "nivel" not in i and "conflicto" not in i
        # Ambos datos permanecen visibles, con o sin conflicto
        decl = next(d for d in pbt.client.get(DECL, headers=h).json()["items"] if d["id"] == declarada_id)
        assert decl["nivel"] == nivel_final and (decl["conflicto"] is not None) == esperado
        if acreditada != "ninguna":
            acred = next(a for a in pbt.client.get("/api/v1/me/competencies/accredited", headers=h).json()["items"] if a["competencia"]["codigo"] == codigo)
            assert acred["nivel"] == nivel_acreditado and (acred["conflicto"] is not None) == esperado
        # y el sistema nunca lo resuelve solo
        if esperado:
            assert filas and pbt.sql("SELECT estado FROM conflicto_competencia")[0][0] == "pendiente"

    try:
        propiedad()
    finally:
        pbt.restaurar()
