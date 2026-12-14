"""Property 4 (y visibilidad por categoria): coherencia de "Que ve mi mentor" (3.22)."""

from __future__ import annotations

import json

from hypothesis import given, settings
from hypothesis import strategies as st

CFG = settings(max_examples=100, deadline=None)

CATEGORIAS = ["contexto_disponibilidad", "preferencias_aprendizaje", "necesidades_funcionales", "intereses"]
# estudiante -> su mentor asignado
MENTOR_DE = {
    "Lucía": "Mentor 1", "Sofía": "Mentor 1", "Daniel": "Mentor 1", "Elena": "Mentor 1",
    "Pablo": "Mentor 1", "Irene": "Mentor 1", "Marcos": "Mentor 2",
}


def test_property_4_coherencia_de_la_vista_que_ve_mi_mentor(pbt):
    """**Property 4: Coherencia de la vista "Qué ve mi mentor"**

    **Validates: Requirements 19.1, 19.2, 19.3, 19.4**
    """
    # Datos en las cuatro categorias para varios estudiantes (para que la visibilidad importe)
    for nombre in ("Lucía", "Irene", "Sofía"):
        uid = pbt.id(nombre)
        pbt.sql("INSERT INTO interes (estudiante_id, texto) VALUES (?, ?)", (uid, f"interes de {nombre}"))
        pbt.sql(
            "INSERT OR REPLACE INTO preferencia_aprendizaje (estudiante_id, estrategias_json, formato_sesion) "
            "VALUES (?, '[\"proyectos_practicos\"]', 'sesiones_cortas')",
            (uid,),
        )
    pbt.sql("INSERT OR IGNORE INTO necesidad_funcional (estudiante_id, codigo) VALUES (?, 'mayor_flexibilidad')", (pbt.id("Lucía"),))

    @CFG
    @given(
        estudiante=st.sampled_from(sorted(MENTOR_DE)),
        visibilidad=st.fixed_dictionaries({c: st.booleans() for c in CATEGORIAS}),
    )
    def propiedad(estudiante, visibilidad):
        uid = pbt.id(estudiante)
        for categoria, visible in visibilidad.items():
            pbt.sql(
                "INSERT INTO visibilidad_categoria (estudiante_id, categoria, visible_mentor) VALUES (?, ?, ?) "
                "ON CONFLICT (estudiante_id, categoria) DO UPDATE SET visible_mentor = excluded.visible_mentor",
                (uid, categoria, int(visible)),
            )
        propia = pbt.client.get("/api/v1/me/mentor-view", headers=pbt.headers(estudiante))
        del_mentor = pbt.client.get(
            f"/api/v1/mentor/students/{uid}/summary", headers=pbt.headers(MENTOR_DE[estudiante])
        )
        assert propia.status_code == del_mentor.status_code == 200
        # La vista del estudiante es EXACTAMENTE la que recibe el mentor
        assert propia.json() == del_mentor.json()

        vista = del_mentor.json()
        assert vista["categorias_visibles"] == [c for c in CATEGORIAS if visibilidad[c]]
        for categoria in CATEGORIAS:
            if visibilidad[categoria]:
                assert vista[categoria] is not None or categoria in (
                    "contexto_disponibilidad", "preferencias_aprendizaje"
                )
            else:
                # una categoria no activada nunca aporta datos (REQ-27)
                assert vista[categoria] is None
        # El texto de una categoria desactivada no aparece en ninguna parte de la respuesta
        if not visibilidad["intereses"]:
            assert "interes de" not in json.dumps(vista)
        if not visibilidad["necesidades_funcionales"]:
            assert "mayor_flexibilidad" not in json.dumps(vista)
        # Nunca aparecen inferidas pendientes ni declaradas
        assert "experiencias" not in vista and "competencias_declaradas" not in vista

    propiedad()
