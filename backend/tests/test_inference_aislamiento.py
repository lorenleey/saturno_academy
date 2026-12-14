"""Aislamiento del motor respecto a datos personales sensibles (tarea 4.17).

El motor no recibe necesidades funcionales, disponibilidad, preferencias ni
intereses (REQ-25, RN-09, RN-10, RN-11, RN-15) y la taxonomia no contiene
reglas sobre salud, personalidad ni inteligencia.
"""

from __future__ import annotations

import ast
import dataclasses
import inspect
import json
import typing

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.db.connection import get_connection
from app.inference import engine
from app.repositories import inferencia_repo
from app.services import inference_service

PROHIBIDOS_EN_HECHOS = (
    "necesidad", "disponibilidad", "preferencia", "interes", "visibilidad", "salud", "personalidad",
    "inteligencia", "diagnostico", "horas", "franja", "modalidad", "carga_deseada", "objetivo",
)
TABLAS_PROHIBIDAS = (
    "necesidad_funcional", "catalogo_necesidad", "disponibilidad", "preferencia_aprendizaje", "interes",
    "visibilidad_categoria", "objetivo", "historial_version", "autoevaluacion_resultado",
)
TERMINOS_PROHIBIDOS_TAXONOMIA = (
    "salud", "personalidad", "inteligencia", "ansiedad", "depresion", "depresión", "diagnost", "psicolog",
    "medic", "médic", "autismo", "tdah", "discapacidad", "cociente", "iq", "neuro", "trastorno",
)


def _clases_de_hecho():
    return typing.get_args(engine.Hecho)


def test_la_firma_de_evaluate_solo_recibe_hechos_reglas_y_estado_existente():
    assert list(inspect.signature(engine.evaluate).parameters) == ["facts", "rules", "existing_state"]


def test_los_hechos_permitidos_son_solo_asignatura_experiencia_y_evidencia_de_experiencia():
    assert {c.__name__ for c in _clases_de_hecho()} == {
        "HechoAsignatura", "HechoExperiencia", "HechoEvidenciaExperiencia",
    }


def test_ningun_campo_de_ningun_hecho_alude_a_datos_sensibles_o_contextuales():
    for clase in _clases_de_hecho():
        for campo in dataclasses.fields(clase):
            for prohibido in PROHIBIDOS_EN_HECHOS:
                assert prohibido not in campo.name.lower(), f"{clase.__name__}.{campo.name}"


def test_el_motor_rechaza_cualquier_otro_tipo_de_hecho():
    @dataclasses.dataclass
    class Disponibilidad:
        id: int = 1
        horas_semanales: int = 40

    @dataclasses.dataclass
    class NecesidadFuncional:
        id: int = 1
        codigo: str = "recordatorios_frecuentes"

    for hecho in (Disponibilidad(), NecesidadFuncional()):
        with pytest.raises(TypeError):
            engine.evaluate([hecho], [])


def _sql_embebido(modulo) -> list[str]:
    """Cadenas SQL (no docstrings) de un modulo, para inspeccionar a que tablas accede."""
    arbol = ast.parse(inspect.getsource(modulo))
    cadenas = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
            texto = nodo.value.upper()
            if "SELECT " in texto and " FROM " in texto:
                cadenas.append(nodo.value.lower())
    return cadenas


def test_las_consultas_de_hechos_no_tocan_tablas_sensibles_ni_contextuales():
    consultas = [c for c in _sql_embebido(inferencia_repo) if "regla_inferencia" not in c and "competencia_estudiante" not in c
                 and "inferencia_evidencia" not in c]
    assert consultas, "deberia haber consultas de hechos"
    permitidas = {"matricula", "asignatura", "experiencia", "experiencia_tema", "evidencia"}
    for consulta in consultas:
        for tabla in TABLAS_PROHIBIDAS:
            assert f" {tabla} " not in f" {consulta.replace('(', ' ').replace(')', ' ')} ", f"{tabla} en: {consulta[:60]}"
    assert any("matricula" in c for c in consultas) and any("experiencia" in c for c in consultas)
    assert permitidas  # documenta el conjunto esperado


def test_el_servicio_construye_solo_hechos_permitidos(seeded_db_path):
    conn = get_connection(seeded_db_path)
    try:
        for uid in range(1, 10):
            for h in inference_service.construir_hechos(conn, uid):
                assert isinstance(h, _clases_de_hecho())
    finally:
        conn.close()


def test_el_modulo_del_motor_no_importa_nada_de_la_aplicacion_ni_de_io():
    arbol = ast.parse(inspect.getsource(engine))
    importados = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados |= {a.name.split(".")[0] for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.add(nodo.module.split(".")[0])
    assert importados <= {"__future__", "collections", "dataclasses", "typing"}, importados


def test_la_taxonomia_y_las_reglas_no_hablan_de_salud_personalidad_ni_inteligencia(seeded_db_path):
    conn = get_connection(seeded_db_path)
    try:
        textos = [f"{f['codigo']} {f['nombre']} {f['descripcion'] or ''}" for f in conn.execute("SELECT * FROM competencia")]
        textos += [f"{f['fuente_tipo']} {f['criterio_json']}" for f in conn.execute("SELECT * FROM regla_inferencia")]
    finally:
        conn.close()
    assert len(textos) > 15
    for texto in textos:
        bajo = texto.lower()
        for termino in TERMINOS_PROHIBIDOS_TAXONOMIA:
            assert termino not in bajo, f"{termino!r} en {texto!r}"


def test_los_criterios_de_las_reglas_solo_usan_temas_o_asignaturas(seeded_db_path):
    conn = get_connection(seeded_db_path)
    try:
        for f in conn.execute("SELECT fuente_tipo, criterio_json FROM regla_inferencia"):
            claves = set(json.loads(f["criterio_json"])) - {"regla_codigo"}
            assert claves <= {"tema", "asignatura_codigo"}, claves
    finally:
        conn.close()


# ------------------------------------------------------------------ comportamiento


def _instantanea(conn, estudiante_id):
    inferidas = conn.execute(
        "SELECT id, competencia_id, estado_inferencia, grado_confianza, score, explicacion, nuevas_evidencias "
        "FROM competencia_estudiante WHERE estudiante_id = ? AND origen = 'inferida' ORDER BY id",
        (estudiante_id,),
    ).fetchall()
    evidencias = conn.execute(
        "SELECT ie.competencia_estudiante_id, ie.tipo_fuente, ie.fuente_id, ie.puntos FROM inferencia_evidencia ie "
        "JOIN competencia_estudiante ce ON ce.id = ie.competencia_estudiante_id WHERE ce.estudiante_id = ? "
        "ORDER BY 1, 2, 3",
        (estudiante_id,),
    ).fetchall()
    return [tuple(r) for r in inferidas], [tuple(r) for r in evidencias]


def test_property_intereses_disponibilidad_preferencias_y_necesidades_no_alteran_las_inferencias(pbt):
    """Los datos contextuales y de apoyo nunca cambian lo que el motor infiere."""
    pablo = pbt.id("Pablo")
    conn = get_connection(pbt.db_path)
    try:
        inference_service.recalcular(conn, pablo)
        conn.commit()
        base = _instantanea(conn, pablo)
        assert base[0], "Pablo debe tener su inferencia"
    finally:
        conn.close()

    franjas = st.lists(st.sampled_from(["mañanas", "tardes", "noches", "fines_de_semana"]), min_size=1, max_size=4, unique=True)

    @settings(max_examples=100, deadline=None)
    @given(
        interes=st.text(alphabet=st.characters(whitelist_categories=("L", "N")), min_size=1, max_size=40),
        horas=st.integers(0, 60),
        franja=franjas,
        modalidad=st.sampled_from(["presencial", "online", "hibrido"]),
        carga=st.sampled_from(["baja", "moderada", "alta"]),
        formato=st.sampled_from(["sesiones_cortas", "sesiones_largas"]),
        necesidades=st.sets(st.sampled_from(["recordatorios_frecuentes", "objetivos_pequenos", "mayor_flexibilidad", "seguimiento_frecuente"])),
        visible=st.booleans(),
    )
    def propiedad(interes, horas, franja, modalidad, carga, formato, necesidades, visible):
        pbt.sql("DELETE FROM interes WHERE estudiante_id = ?", (pablo,))
        pbt.sql("INSERT INTO interes (estudiante_id, texto) VALUES (?, ?)", (pablo, interes))
        pbt.sql(
            "INSERT OR REPLACE INTO disponibilidad (estudiante_id, horas_semanales, franjas_json, modalidad, carga_deseada) "
            "VALUES (?, ?, ?, ?, ?)",
            (pablo, horas, json.dumps(franja, ensure_ascii=False), modalidad, carga),
        )
        pbt.sql(
            "INSERT OR REPLACE INTO preferencia_aprendizaje (estudiante_id, estrategias_json, formato_sesion) VALUES (?, '[\"proyectos_practicos\"]', ?)",
            (pablo, formato),
        )
        pbt.sql("DELETE FROM necesidad_funcional WHERE estudiante_id = ?", (pablo,))
        for codigo in necesidades:
            pbt.sql("INSERT INTO necesidad_funcional (estudiante_id, codigo) VALUES (?, ?)", (pablo, codigo))
        for categoria in ("contexto_disponibilidad", "preferencias_aprendizaje", "necesidades_funcionales", "intereses"):
            pbt.sql(
                "INSERT INTO visibilidad_categoria (estudiante_id, categoria, visible_mentor) VALUES (?, ?, ?) "
                "ON CONFLICT (estudiante_id, categoria) DO UPDATE SET visible_mentor = excluded.visible_mentor",
                (pablo, categoria, int(visible)),
            )
        c = get_connection(pbt.db_path)
        try:
            inference_service.recalcular(c, pablo)
            c.commit()
            assert _instantanea(c, pablo) == base
        finally:
            c.close()

    propiedad()
