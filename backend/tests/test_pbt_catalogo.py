"""Properties 17 y 19: semestres/filtros del catalogo y relaciones documentadas (3.9, 3.11)."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

CFG = settings(max_examples=100, deadline=None)
BASE = "/api/v1/catalog"


def _todas_las_asignaturas(pbt):
    r = pbt.client.get(f"{BASE}/subjects", params={"limit": 200}, headers=pbt.headers("Lucía"))
    assert r.status_code == 200
    return r.json()["items"]


def test_property_17_semestres_derivados_y_filtros(pbt):
    """**Property 17: Semestres derivados y filtros del catálogo**

    **Validates: Requirements 29.2, 29.11**
    """
    todas = _todas_las_asignaturas(pbt)
    assert len(todas) == 54

    # Semestres derivados: (curso-1)*2 + cuatrimestre; las anuales abarcan los dos del curso
    for a in todas:
        if a["curso"] is None or a["cuatrimestre"] is None:
            assert a["semestre_inicio"] is None and a["semestre_fin"] is None
            continue
        base = (a["curso"] - 1) * 2
        if a["cuatrimestre"] == "anual":
            assert (a["semestre_inicio"], a["semestre_fin"]) == (base + 1, base + 2)
        else:
            esperado = base + int(a["cuatrimestre"])
            assert (a["semestre_inicio"], a["semestre_fin"]) == (esperado, esperado)

    def modelo(curso, cuatrimestre, semestre, tipologia):
        salida = []
        for a in todas:
            if curso is not None and a["curso"] != curso:
                continue
            if cuatrimestre is not None and a["cuatrimestre"] != cuatrimestre:
                continue
            if semestre is not None and not (
                a["semestre_inicio"] is not None and a["semestre_inicio"] <= semestre <= a["semestre_fin"]
            ):
                continue
            if tipologia is not None and a["tipologia"] != tipologia:
                continue
            salida.append(a["id"])
        return salida

    @CFG
    @given(
        curso=st.one_of(st.none(), st.integers(1, 4)),
        cuatrimestre=st.one_of(st.none(), st.sampled_from(["1", "2", "anual"])),
        semestre=st.one_of(st.none(), st.integers(1, 8)),
        tipologia=st.one_of(st.none(), st.sampled_from(["formacion_basica", "obligatoria"])),
    )
    def propiedad(curso, cuatrimestre, semestre, tipologia):
        params = {"limit": 200}
        for k, v in (("curso", curso), ("cuatrimestre", cuatrimestre), ("semestre", semestre), ("tipologia", tipologia)):
            if v is not None:
                params[k] = v
        r = pbt.client.get(f"{BASE}/subjects", params=params, headers=pbt.headers("Lucía"))
        assert r.status_code == 200
        j = r.json()
        esperado = modelo(curso, cuatrimestre, semestre, tipologia)
        assert sorted(a["id"] for a in j["items"]) == sorted(esperado)
        assert j["total"] == len(esperado)
        if semestre is not None:
            # una anual del curso correspondiente aparece en sus DOS semestres
            for a in j["items"]:
                assert a["semestre_inicio"] <= semestre <= a["semestre_fin"]
            anuales_del_curso = [
                a for a in todas
                if a["cuatrimestre"] == "anual" and a["semestre_inicio"] <= semestre <= a["semestre_fin"]
                and (curso is None or a["curso"] == curso)
                and (cuatrimestre in (None, "anual"))
                and (tipologia is None or a["tipologia"] == tipologia)
            ]
            assert {a["id"] for a in anuales_del_curso} <= {a["id"] for a in j["items"]}

    propiedad()


def test_property_19_relaciones_documentadas_con_fuente_especifica(pbt):
    """**Property 19: Relaciones documentadas con fuente específica**

    **Validates: Requirements 29.9, 30.2, 30.3, 30.4, 30.5**
    """
    todas = _todas_las_asignaturas(pbt)
    por_id = {a["id"]: a for a in todas}

    # Relaciones asignatura/competencia de la taxonomia: siempre inferidas (30.5)
    assert pbt.sql("SELECT COUNT(*) FROM asignatura_competencia WHERE origen <> 'inferida'")[0][0] == 0

    @CFG
    @given(asignatura_id=st.sampled_from(sorted(por_id)))
    def propiedad(asignatura_id):
        a = por_id[asignatura_id]
        r = pbt.client.get(
            f"{BASE}/learning-outcomes",
            params={"asignatura_id": asignatura_id, "limit": 200},
            headers=pbt.headers("Mentor 1"),
        )
        assert r.status_code == 200
        relaciones = r.json()["relaciones"]["items"]
        documentadas = [x for x in relaciones if x["origen"] == "documentada"]
        for x in relaciones:
            assert x["asignatura"]["id"] == asignatura_id
        for x in documentadas:
            # fuente especifica de ESA asignatura: su guia docente
            assert x["metodo_vinculo"] == "texto_identico"
            assert x["fuente"] is not None and x["fuente"]["tipo"] == "guia_docente"
            assert a["codigo"] is not None and x["fuente"]["url"].endswith(f"/{a['codigo']}_p.pdf")
        if a["curso"] in (3, 4) or a["curso"] is None:
            # 3o, 4o y optativas: no hay guia que respalde la relacion
            assert documentadas == []
        elif a["curso"] in (1, 2):
            assert documentadas, f"{a['codigo']} deberia tener al menos una relacion documentada"

    propiedad()
