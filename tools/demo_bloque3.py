"""Demo rapida del Bloque 3: genera ``docs/demo_bloque3.html`` (un solo fichero).

Siembra una base temporal, recorre la API real con ``TestClient`` y vuelca los
resultados en una pagina HTML estatica que se puede abrir con doble clic o
enviar por correo. No toca ``backend/data/saturno.db``.

Uso (desde la raiz del repositorio)::

    backend\\.venv\\Scripts\\python.exe tools\\demo_bloque3.py
"""

from __future__ import annotations

import html
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO)]

DB = Path(tempfile.gettempdir()) / "saturno_demo_bloque3.db"
for sufijo in ("", "-wal", "-shm"):
    Path(str(DB) + sufijo).unlink(missing_ok=True)
os.environ["SATURNO_DB_PATH"] = str(DB)
os.environ["DEMO_MODE"] = "true"

from fastapi.testclient import TestClient  # noqa: E402

from app.db.seed import ejecutar_seed  # noqa: E402
from app.main import app  # noqa: E402

ejecutar_seed(DB)
c = TestClient(app)
personas = {p["nombre_demo"]: p for p in c.get("/api/v1/auth/personas").json()["personas"]}


def token(nombre: str) -> dict:
    r = c.post("/api/v1/auth/demo-login", json={"user_id": personas[nombre]["id"]})
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def esc(x) -> str:
    return html.escape(str(x))


def tabla(cabeceras, filas) -> str:
    th = "".join(f"<th scope='col'>{esc(h)}</th>" for h in cabeceras)
    tr = "".join("<tr>" + "".join(f"<td>{esc(v)}</td>" for v in f) + "</tr>" for f in filas)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"


def lista(items) -> str:
    return "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>" if items else "<p><em>(vacío)</em></p>"


def seccion(titulo: str, descripcion: str, cuerpo: str) -> str:
    return f"<section><h2>{esc(titulo)}</h2><p class='desc'>{esc(descripcion)}</p>{cuerpo}</section>"


secciones: list[str] = []

# 1. Personas
secciones.append(seccion(
    "1. Personas demo (login sin contraseña)",
    "GET /api/v1/auth/personas. Todas son ficticias; el login demo solo funciona con DEMO_MODE=true.",
    tabla(["Id", "Persona", "Rol", "Escenario"], [(p["id"], p["nombre_demo"], p["rol"], p["escenario"]) for p in personas.values()]),
))

# 2. Expediente de Lucia
a = c.get("/api/v1/me/academic", headers=token("Lucía")).json()
secciones.append(seccion(
    "2. Expediente de Lucía (GET /me/academic)",
    f"{a['creditos_superados']} créditos superados, nota media {a['nota_media']}. Los créditos coinciden con los ECTS verificados del catálogo.",
    tabla(["Código", "Asignatura", "Curso", "Nota", "Créditos", "Estado de créditos"],
          [(m["asignatura"]["codigo"], m["asignatura"]["nombre"], m["asignatura"]["curso"], m["nota"], m["creditos"], m["creditos_estado"]) for m in a["matriculas"]]),
))

# 3. Perfil de Pablo: inferencia pendiente
p = c.get("/api/v1/me/profile", headers=token("Pablo")).json()
inf = p["competencias_inferidas"][0]
secciones.append(seccion(
    "3. Pablo ve su perfil (GET /me/profile), Escenario G",
    "Una inferencia pendiente con explicación y grado de confianza, sin nivel de dominio. Cada dato lleva origen y fecha.",
    lista([
        f"Competencia: {inf['competencia']['codigo']} (taxonomía del prototipo, no oficial)",
        f"Estado: {inf['estado_inferencia']} · Confianza: {inf['grado_confianza']}",
        f"Explicación: {inf['explicacion']}",
        f"Evidencias sustentantes: {', '.join(e['titulo'] for e in inf['evidencias'])}",
        f"Origen del dato: {inf['meta']['origen']} · creado en {inf['meta']['creado_en']}",
        f"Experiencia: {p['experiencias'][0]['titulo']} ({p['experiencias'][0]['estado_verificacion']})",
    ]),
))

# 4. Lo mismo, filtrado para el mentor
vm = c.get(f"/api/v1/mentor/students/{personas['Pablo']['id']}/summary", headers=token("Mentor 1"))
j = vm.json()
secciones.append(seccion(
    "4. Mentor 1 ve a Pablo (GET /mentor/students/{id}/summary)",
    "Misma persona, vista filtrada por el servidor: la inferencia pendiente NO aparece, ni la experiencia, ni categorías opcionales.",
    lista([
        f"HTTP {vm.status_code}",
        f"Fortalezas visibles: {len(j['fortalezas'])}",
        f"'Desarrollo_Web' aparece en la respuesta: {'Desarrollo_Web' in vm.text}",
        f"Categorías opcionales compartidas: {j['categorias_visibles'] or 'ninguna'}",
        *[f"Aviso: {x}" for x in j["ausencias"]],
    ]),
))

# 5. Mentor sin asignacion
den = c.get(f"/api/v1/mentor/students/{personas['Pablo']['id']}/summary", headers=token("Mentor 2"))
inex = c.get("/api/v1/mentor/students/999999/summary", headers=token("Mentor 2"))
secciones.append(seccion(
    "5. Mentor 2 intenta ver a Pablo (no asignado)",
    "Respuesta idéntica a la de un estudiante que no existe: no se revela si existe ni si está asignado. El intento queda registrado.",
    lista([
        f"Pablo (existe, no asignado): HTTP {den.status_code} {den.text}",
        f"Id inexistente: HTTP {inex.status_code} {inex.text}",
        f"Respuestas idénticas: {den.content == inex.content}",
    ]),
))

# 6. Sofia acreditadas
s = c.get("/api/v1/me/competencies/accredited", headers=token("Sofía")).json()
secciones.append(seccion(
    "6. Competencias acreditadas de Sofía (GET /me/competencies/accredited)",
    "Solo una evidencia de competencia acredita. Aprobar asignaturas o aportar certificados de participación no acredita.",
    tabla(["Competencia", "Evidencia", "Tipo de fuente"], [(x["competencia"]["codigo"], x["evidencia"]["titulo"], x["evidencia"]["subtipo"]) for x in s["items"]]),
))

# 7. Catalogo: asignatura anual en los dos semestres
sem = {n: {x["codigo"] for x in c.get("/api/v1/catalog/subjects", params={"semestre": n, "limit": 200}, headers=token("Lucía")).json()["items"]} for n in (1, 2)}
lo = c.get("/api/v1/catalog/learning-outcomes", params={"asignatura_codigo": "8826"}, headers=token("Lucía")).json()
comp1 = next(r for r in lo["resultados_globales"] if r["codigo"] == "COMP1")
secciones.append(seccion(
    "7. Catálogo UFV (GET /catalog/*)",
    "Datos reales de fuentes oficiales con estado de verificación por campo.",
    lista([
        f"8805 (anual) aparece en semestre 1: {'8805' in sem[1]} y en semestre 2: {'8805' in sem[2]}",
        f"Resultados globales: {len(lo['resultados_globales'])}; COMP1: {comp1['estado']}",
        f"8826 tiene {len(lo['resultados_propios'])} resultados propios de su guía docente",
        f"Relaciones de 8826: {', '.join(sorted({r['origen'] + ' (' + str(r['metodo_vinculo']) + ')' for r in lo['relaciones']['items']}))}",
    ]),
))

# 8. Log de accesos
import sqlite3  # noqa: E402

conn = sqlite3.connect(DB)
filas = conn.execute("SELECT mentor_id, estudiante_id_solicitado, recurso, resultado FROM acceso_mentor_log ORDER BY id").fetchall()
conn.close()
secciones.append(seccion(
    "8. Registro de accesos del mentor (acceso_mentor_log)",
    "Solo ids, ruta (plantilla) y resultado; nunca contenido.",
    tabla(["Mentor id", "Estudiante pedido", "Recurso", "Resultado"], filas),
))

pagina = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Demo Bloque 3 - Saturno Academy UFV</title>
<style>
 body{{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1e293b;line-height:1.5}}
 header{{border-bottom:3px solid #4f46e5;margin-bottom:1.5rem}}
 .aviso{{background:#fef9c3;border:1px solid #facc15;padding:.5rem .75rem;border-radius:.5rem}}
 section{{margin:1.5rem 0;padding:1rem;background:#f8fafc;border:1px solid #e2e8f0;border-radius:.5rem}}
 h2{{margin:.2rem 0;font-size:1.15rem;color:#3730a3}} .desc{{color:#475569;margin-top:0}}
 table{{border-collapse:collapse;width:100%;font-size:.9rem}} th,td{{border:1px solid #cbd5e1;padding:.3rem .5rem;text-align:left}}
 th{{background:#e0e7ff}} code{{background:#e2e8f0;padding:0 .25rem}}
</style></head><body>
<header><h1>Saturno Academy UFV · Sistema 01</h1><p>Demo del Bloque 3: backend FastAPI, autenticación demo y autorización.</p></header>
<p class="aviso"><strong>Datos y personas ficticias.</strong> Generado con la API real sobre una base temporal. Prototipo sin integración con sistemas de la UFV.</p>
{''.join(secciones)}
<footer><p>Para probar la API en vivo: <code>uvicorn app.main:app</code> con <code>DEMO_MODE=true</code> y abrir <code>/docs</code>.</p></footer>
</body></html>"""

salida = REPO / "docs" / "demo_bloque3.html"
salida.parent.mkdir(exist_ok=True)
salida.write_text(pagina, encoding="utf-8")
for sufijo in ("", "-wal", "-shm"):
    Path(str(DB) + sufijo).unlink(missing_ok=True)
print(f"Demo generada: {salida}")
