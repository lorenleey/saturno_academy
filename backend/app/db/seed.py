"""Comando unico de seed del Sistema 01 (Saturno Academy UFV) (tarea 2.6).

Encadena, en este orden exacto:

1. Aplica las migraciones 001-007 (`app.db.migrate.run_migrations`).
2. Carga, dentro de una unica transaccion SQLite, los seeds de las tareas
   2.2-2.5, en este orden (2.3 y 2.4 dependen de que 2.2 ya haya insertado
   el grado y las asignaturas):
   - `seed_catalogo_real` (2.2): grado, 34 asignaturas 1o-3o, 26 resultados
     globales.
   - `seed_relaciones_documentadas` (2.3): 52 relaciones documentadas +
     resultados propios de asignatura.
   - `seed_asignaturas_solo_f4` (2.4): 20 asignaturas solo-F4.
   - `seed_taxonomia_prototipo` (2.5): competencias del prototipo + reglas
     de inferencia.
   - `seed_usuarios_sinteticos` (2.7): Mentor 1, Mentor 2 y los
     Estudiantes A-G, con las asignaciones del Escenario E. Se carga
     despues de los seeds de catalogo/taxonomia por mantener el orden
     simple (tasks.md, tarea 2.7), aunque no depende de ellos: solo usa
     las tablas `usuario`/`asignacion` de la migracion 001. No participa
     en la verificacion final del catalogo (paso 3).
   - `seed_escenario_a` (2.8): matriculas y disponibilidad de Lucia
     (Estudiante A, 60 creditos) y Marcos (Estudiante B, 66 creditos).
     Se carga DESPUES de `seed_usuarios_sinteticos` (necesita sus ids,
     via `ids_por_clave["estudiante_a"]`/`["estudiante_b"]`) y usa las
     asignaturas verificadas insertadas por `seed_catalogo_real`. No
     participa en la verificacion final del catalogo (paso 3).
   - `seed_escenario_f_elena` (2.9): matricula de Elena (Estudiante E,
     30 creditos, nota media 7.0), sin experiencias, competencias,
     objetivos ni contexto (Escenario F, REQ-24: ausencia de datos
     intencional). Se carga DESPUES de `seed_usuarios_sinteticos`
     (necesita `ids_por_clave["estudiante_e"]`), igual que
     `seed_escenario_a`. No participa en la verificacion final del
     catalogo (paso 3).
   - `seed_escenario_b_sofia` (2.10): perfil de Sofia (Estudiante C,
     Escenario B): disponibilidad con historial (10h/manianas_y_tardes/
     moderada desde 2024-01-15, sustituida el 2024-09-10 por 3h/
     fines_de_semana/baja), 3 experiencias y 5 competencias acreditadas.
     Se carga DESPUES de `seed_usuarios_sinteticos` (necesita
     `ids_por_clave["estudiante_c"]`) y de `seed_taxonomia_prototipo`
     (necesita las competencias de la taxonomia del prototipo ya
     insertadas). No participa en la verificacion final del catalogo
     (paso 3).
   - `seed_escenario_cg` (2.11): perfiles de Daniel (Estudiante D,
     Escenario C) y Pablo (Estudiante F, Escenario G): siembra el ESTADO
     resultante de una inferencia pendiente/bajo (como si el motor de
     inferencia del Bloque 4 ya hubiera actuado): una experiencia que
     sustenta, via `R-PROY-01`, una `competencia_estudiante` inferida
     "Gestión_de_proyectos" para Daniel, y una experiencia declarada
     "Proyecto web personal" que sustenta, via `R-WEB-01`, una
     "Desarrollo_Web" inferida para Pablo. Se carga DESPUES de
     `seed_usuarios_sinteticos` (necesita
     `ids_por_clave["estudiante_d"]`/`["estudiante_f"]`) y de
     `seed_taxonomia_prototipo` (necesita las competencias y reglas de la
     taxonomia del prototipo ya insertadas). No participa en la
     verificacion final del catalogo (paso 3).
   - `seed_escenario_d_irene` (2.12): necesidades funcionales de Irene
     (Estudiante G, Escenario D): exactamente `recordatorios_frecuentes` y
     `objetivos_pequenos` (catalogo cerrado, sin texto libre ni
     diagnostico) y `visibilidad_categoria` 'necesidades_funcionales' con
     `visible_mentor=0` explicito. Sin historial (REQ-13 AC6). Se carga
     DESPUES de `seed_usuarios_sinteticos` (necesita
     `ids_por_clave["estudiante_g"]`). No participa en la verificacion
     final del catalogo (paso 3).
3. Antes de hacer commit, ejecuta la verificacion final de
   `tools.verificar_catalogo.ejecutar_verificacion` (construida en la
   tarea 2.1) contra `seeds/catalogo_real/` y `docs/fuentes/texto/`.
4. Clasifica las discrepancias del informe (ver :func:`clasificar_discrepancias`)
   y decide si son bloqueantes o advertencias esperadas (el gap conocido
   del extractor de texto, documentado en
   `seeds/catalogo_real/NOTAS_VERIFICACION.md`).
5. Si hay alguna discrepancia bloqueante: `rollback` de la transaccion de
   seeds (no se deja ningun dato parcial) y se lanza
   :class:`ErrorVerificacionBloqueante` con el detalle. Si no hay ninguna:
   `commit`, e imprime un resumen con los totales cargados y las
   advertencias esperadas.

Clasificacion EXACTA de discrepancias (no se flexibiliza ni se endurece):

- Bloquean siempre: cualquier discrepancia en la seccion "asignaturas"
  (F1 vs `asignaturas.csv`): se esperan 0 discrepancias.
- En la seccion "resultados_globales" (F2 vs `resultados_aprendizaje.csv`):
  bloquea cualquier discrepancia, EXCEPTO la de campo `"texto"` cuyo
  codigo de resultado sea exactamente uno de `{"HAB1", "COMP2", "COMP4"}`
  (lista cerrada y explicita). Esa excepcion es el mismo gap conocido del
  extractor de texto ya documentado para las relaciones de F3 (palabras
  partidas entre lineas sin guion visible), detectado tambien en F2; ver
  el detalle de cada uno de los 3 casos en
  `seeds/catalogo_real/NOTAS_VERIFICACION.md`. Cualquier otra discrepancia
  en "resultados_globales" (otro codigo, estas mismas filas con un campo
  distinto de "texto", o una discrepancia de existencia) sigue
  bloqueando igual que antes.
- En la seccion "relaciones": bloquea cualquier discrepancia cuyo campo
  contenga `metodo_vinculo(` o `revision_manual(` (un atributo distinto
  en una relacion que existe en ambos lados: error real), y cualquier
  discrepancia `relacion(...)` cuyo `valor_encontrado` sea
  `"ausente en seed"` (el verificador reconstruyo automaticamente una
  relacion que no esta en el CSV del seed: inesperado).
- NO bloquea (gap conocido del extractor, ver NOTAS_VERIFICACION.md):
  cualquier discrepancia `relacion(...)` cuyo `valor_esperado` sea
  `"ausente en fuente"` (el seed tiene la relacion, verificada
  manualmente, pero el extractor automatico no la reconstruyo por el
  problema de palabras partidas entre lineas). Se registran como
  "advertencias esperadas", nunca en silencio.

Mecanismo de idempotencia elegido (tarea 2.6, punto 2 del criterio de
finalizacion): los loaders 2.2-2.5 hacen `INSERT` sin `ON CONFLICT`, por
lo que no son idempotentes frente a una base de datos con datos previos.
En vez de anadir logica de upsert a cada seed (que complicaria loaders ya
probados), el comando unico (`main`, uso por CLI) borra el fichero SQLite
de destino si ya existe antes de aplicar nada, de forma que cada
ejecucion parte siempre de una base de datos nueva. Ejecutar el comando
dos veces consecutivas sobre la misma ruta termina ambas en exito porque
la segunda ejecucion tambien arranca desde cero. `ejecutar_seed` (la
funcion, usada en pruebas) no borra nada por si misma: quien la llama
decide si la ruta de BD ya es nueva.

Requisitos: RN-22, RN-23.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

# backend/app/db/seed.py -> backend -> repo root. Necesario para poder
# importar `tools.verificar_catalogo` (paquete en la raiz del repo, fuera
# de `backend/`), siguiendo el mismo patron que
# `backend/tests/test_tools_verificador_catalogo.py`.
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BACKEND_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.db.connection import get_connection, get_db_path  # noqa: E402
from app.db.migrate import run_migrations  # noqa: E402
from app.db.seed_asignaturas_solo_f4 import (  # noqa: E402
    ResumenSeedAsignaturasSoloF4,
    seed_asignaturas_solo_f4,
)
from app.db.seed_catalogo_real import (  # noqa: E402
    DEFAULT_SEEDS_DIR as DEFAULT_SEEDS_CATALOGO_REAL_DIR,
    ResumenSeedCatalogoReal,
    seed_catalogo_real,
)
from app.db.seed_escenario_a import (  # noqa: E402
    ResumenSeedEscenarioA,
    seed_escenario_a,
)
from app.db.seed_escenario_b_sofia import (  # noqa: E402
    ResumenSeedEscenarioBSofia,
    seed_escenario_b_sofia,
)
from app.db.seed_escenario_cg import (  # noqa: E402
    ResumenSeedEscenarioCG,
    seed_escenario_cg,
)
from app.db.seed_escenario_d_irene import (  # noqa: E402
    ResumenSeedEscenarioDIrene,
    seed_escenario_d_irene,
)
from app.db.seed_escenario_f_elena import (  # noqa: E402
    ResumenSeedEscenarioFElena,
    seed_escenario_f_elena,
)
from app.db.seed_relaciones_documentadas import (  # noqa: E402
    ResumenSeedRelacionesDocumentadas,
    seed_relaciones_documentadas,
)
from app.db.seed_taxonomia_prototipo import (  # noqa: E402
    ResumenSeedTaxonomiaPrototipo,
    seed_taxonomia_prototipo,
)
from app.db.seed_usuarios_sinteticos import (  # noqa: E402
    DEFAULT_SEEDS_DIR as DEFAULT_SEEDS_SINTETICO_DIR,
    ResumenSeedUsuariosSinteticos,
    seed_usuarios_sinteticos,
)
from tools.verificar_catalogo import ejecutar_verificacion  # noqa: E402

DEFAULT_DOCS_TEXTO_DIR = REPO_ROOT / "docs" / "fuentes" / "texto"

# Lista cerrada y explicita de codigos de resultado global afectados por el
# gap conocido del extractor de texto en F2 (ver
# `seeds/catalogo_real/NOTAS_VERIFICACION.md`, seccion "Resultados de
# aprendizaje globales (Anexo A.2) - tarea 2.6"). No es un patron generico:
# solo estos 3 codigos, y solo para discrepancias de campo "texto".
CODIGOS_GAP_EXTRACTOR_RESULTADOS_GLOBALES: frozenset[str] = frozenset(
    {"HAB1", "COMP2", "COMP4"}
)


class ErrorVerificacionBloqueante(RuntimeError):
    """La verificacion final del catalogo encontro discrepancias bloqueantes.

    Se lanza DESPUES de hacer `rollback` de la transaccion de seeds: la
    base de datos no queda con datos parciales.
    """


@dataclass(frozen=True)
class DiscrepanciaClasificada:
    """Una discrepancia del informe de verificacion, ya clasificada."""

    seccion: str
    discrepancia: dict
    bloqueante: bool


@dataclass(frozen=True)
class ResumenSeed:
    """Resumen de una ejecucion exitosa de :func:`ejecutar_seed`."""

    catalogo_real: ResumenSeedCatalogoReal
    relaciones_documentadas: ResumenSeedRelacionesDocumentadas
    asignaturas_solo_f4: ResumenSeedAsignaturasSoloF4
    taxonomia_prototipo: ResumenSeedTaxonomiaPrototipo
    usuarios_sinteticos: ResumenSeedUsuariosSinteticos
    escenario_a: ResumenSeedEscenarioA
    escenario_f_elena: ResumenSeedEscenarioFElena
    escenario_b_sofia: ResumenSeedEscenarioBSofia
    escenario_cg: ResumenSeedEscenarioCG
    escenario_d_irene: ResumenSeedEscenarioDIrene
    advertencias_esperadas: tuple[DiscrepanciaClasificada, ...]


def _es_discrepancia_relacion_bloqueante(discrepancia: dict) -> bool:
    """Aplica la regla de clasificacion de la seccion "relaciones"."""
    campo = str(discrepancia.get("campo", ""))

    if "metodo_vinculo(" in campo or "revision_manual(" in campo:
        return True

    if campo.startswith("relacion("):
        if discrepancia.get("valor_encontrado") == "ausente en seed":
            return True
        if discrepancia.get("valor_esperado") == "ausente en fuente":
            return False
        # Forma de discrepancia relacion(...) no prevista por las reglas
        # documentadas (NOTAS_VERIFICACION.md): no se ignora en silencio,
        # se trata como bloqueante por seguridad.
        return True

    # Campo no reconocido dentro de "relaciones": tampoco se ignora.
    return True


def _es_discrepancia_resultado_global_bloqueante(discrepancia: dict) -> bool:
    """Aplica la regla de clasificacion de la seccion "resultados_globales".

    Unica excepcion NO bloqueante: discrepancia de campo "texto" cuyo
    codigo de resultado este en `CODIGOS_GAP_EXTRACTOR_RESULTADOS_GLOBALES`
    (HAB1, COMP2, COMP4). Cualquier otro caso (otro codigo, otro campo,
    p. ej. "(existencia)") sigue bloqueando.
    """
    if discrepancia.get("campo") != "texto":
        return True
    if discrepancia.get("asignatura") not in CODIGOS_GAP_EXTRACTOR_RESULTADOS_GLOBALES:
        return True
    return False


def clasificar_discrepancias(informe: dict) -> list[DiscrepanciaClasificada]:
    """Clasifica todas las discrepancias de un informe de `ejecutar_verificacion`.

    Args:
        informe: el `dict` devuelto por
            `tools.verificar_catalogo.ejecutar_verificacion` (o uno
            construido a mano con la misma forma, p. ej. en pruebas):
            `informe[seccion]["comparacion"]` debe ser un
            `ResultadoComparacion` (o cualquier objeto con un atributo
            `discrepancias`, una lista de `dict` con las claves
            `asignatura`, `campo`, `valor_esperado`, `valor_encontrado`).

    Returns:
        Una lista de :class:`DiscrepanciaClasificada`, en el mismo orden
        en que aparecen en el informe (primero "asignaturas", luego
        "resultados_globales", luego "relaciones").
    """
    clasificadas: list[DiscrepanciaClasificada] = []

    comparacion_asignaturas = informe["asignaturas"]["comparacion"]
    for discrepancia in comparacion_asignaturas.discrepancias:
        clasificadas.append(DiscrepanciaClasificada("asignaturas", discrepancia, True))

    comparacion_resultados = informe["resultados_globales"]["comparacion"]
    for discrepancia in comparacion_resultados.discrepancias:
        clasificadas.append(
            DiscrepanciaClasificada(
                "resultados_globales",
                discrepancia,
                _es_discrepancia_resultado_global_bloqueante(discrepancia),
            )
        )

    comparacion_relaciones = informe["relaciones"]["comparacion"]
    for discrepancia in comparacion_relaciones.discrepancias:
        clasificadas.append(
            DiscrepanciaClasificada(
                "relaciones", discrepancia, _es_discrepancia_relacion_bloqueante(discrepancia)
            )
        )

    return clasificadas


def _formatear_discrepancia(c: DiscrepanciaClasificada) -> str:
    d = c.discrepancia
    return (
        f"    - [{c.seccion}] asignatura={d.get('asignatura')} campo={d.get('campo')} "
        f"valor_esperado={d.get('valor_esperado')!r} valor_encontrado={d.get('valor_encontrado')!r}"
    )


def ejecutar_seed(
    db_path: str | Path,
    *,
    seeds_catalogo_real_dir: Path | None = None,
    seeds_prototipo_dir: Path | None = None,
    seeds_sintetico_dir: Path | None = None,
    docs_texto_dir: Path | None = None,
) -> ResumenSeed:
    """Ejecuta el comando unico de seed sobre `db_path`.

    No borra ni recrea `db_path`: eso lo decide el llamador (ver `main`,
    que recrea la BD en cada ejecucion para garantizar idempotencia a
    nivel de comando, segun se documenta en el modulo).

    Args:
        db_path: ruta al fichero SQLite (o `":memory:"`) donde cargar los
            datos. Se abre con `app.db.connection.get_connection`.
        seeds_catalogo_real_dir: directorio con los CSV de
            `seeds/catalogo_real/` (usado tanto por los loaders 2.2/2.3
            como por la verificacion final). Por defecto, el real del
            repositorio.
        seeds_prototipo_dir: directorio con `taxonomia.yaml`. Por
            defecto, el que usa `seed_taxonomia_prototipo` (`seeds/prototipo/`).
        seeds_sintetico_dir: directorio con `usuarios_asignaciones.yaml`.
            Por defecto, el que usa `seed_usuarios_sinteticos`
            (`seeds/sintetico/`).
        docs_texto_dir: directorio con el texto ya extraido de F1/F2/F3,
            usado por la verificacion final. Por defecto, el real del
            repositorio (`docs/fuentes/texto/`).

    Returns:
        Un :class:`ResumenSeed` si todo tuvo exito.

    Raises:
        ErrorVerificacionBloqueante: si la verificacion final encontro
            alguna discrepancia bloqueante. La transaccion de seeds ya
            esta revertida (`rollback`) cuando se lanza esta excepcion.
    """
    seeds_catalogo_real_dir = seeds_catalogo_real_dir or DEFAULT_SEEDS_CATALOGO_REAL_DIR
    docs_texto_dir = docs_texto_dir or DEFAULT_DOCS_TEXTO_DIR

    conn = get_connection(db_path)
    try:
        # 1. Migraciones (cada una hace su propio commit; no forman parte
        #    de la transaccion unica de seeds).
        run_migrations(conn)

        # 2. Seeds 2.2-2.5, en orden, dentro de una unica transaccion.
        resumen_catalogo_real = seed_catalogo_real(conn, seeds_dir=seeds_catalogo_real_dir)
        resumen_relaciones = seed_relaciones_documentadas(conn, seeds_dir=seeds_catalogo_real_dir)
        resumen_f4 = seed_asignaturas_solo_f4(conn)
        kwargs_taxonomia = {}
        if seeds_prototipo_dir is not None:
            kwargs_taxonomia["seeds_dir"] = seeds_prototipo_dir
        resumen_taxonomia = seed_taxonomia_prototipo(conn, **kwargs_taxonomia)
        kwargs_sintetico = {}
        if seeds_sintetico_dir is not None:
            kwargs_sintetico["seeds_dir"] = seeds_sintetico_dir
        resumen_usuarios_sinteticos = seed_usuarios_sinteticos(conn, **kwargs_sintetico)
        resumen_escenario_a = seed_escenario_a(
            conn,
            estudiante_a_id=resumen_usuarios_sinteticos.ids_por_clave["estudiante_a"],
            estudiante_b_id=resumen_usuarios_sinteticos.ids_por_clave["estudiante_b"],
        )
        resumen_escenario_f_elena = seed_escenario_f_elena(
            conn,
            estudiante_e_id=resumen_usuarios_sinteticos.ids_por_clave["estudiante_e"],
        )
        resumen_escenario_b_sofia = seed_escenario_b_sofia(
            conn,
            estudiante_c_id=resumen_usuarios_sinteticos.ids_por_clave["estudiante_c"],
        )
        resumen_escenario_cg = seed_escenario_cg(
            conn,
            estudiante_d_id=resumen_usuarios_sinteticos.ids_por_clave["estudiante_d"],
            estudiante_f_id=resumen_usuarios_sinteticos.ids_por_clave["estudiante_f"],
        )
        resumen_escenario_d_irene = seed_escenario_d_irene(
            conn,
            estudiante_g_id=resumen_usuarios_sinteticos.ids_por_clave["estudiante_g"],
        )

        # 3. Verificacion final (lee ficheros, no la conexion SQLite).
        informe = ejecutar_verificacion(docs_dir=docs_texto_dir, seeds_dir=seeds_catalogo_real_dir)

        # 4. Clasificacion de discrepancias.
        clasificadas = clasificar_discrepancias(informe)
        bloqueantes = [c for c in clasificadas if c.bloqueante]
        advertencias_esperadas = tuple(c for c in clasificadas if not c.bloqueante)

        # 5. Commit o rollback segun corresponda.
        if bloqueantes:
            conn.rollback()
            detalle = "\n".join(_formatear_discrepancia(c) for c in bloqueantes)
            raise ErrorVerificacionBloqueante(
                "La verificacion final del catalogo encontro "
                f"{len(bloqueantes)} discrepancia(s) bloqueante(s). Seed abortado, "
                "sin commit (no se dejan datos parciales):\n" + detalle
            )

        conn.commit()
    finally:
        conn.close()

    return ResumenSeed(
        catalogo_real=resumen_catalogo_real,
        relaciones_documentadas=resumen_relaciones,
        asignaturas_solo_f4=resumen_f4,
        taxonomia_prototipo=resumen_taxonomia,
        usuarios_sinteticos=resumen_usuarios_sinteticos,
        escenario_a=resumen_escenario_a,
        escenario_f_elena=resumen_escenario_f_elena,
        escenario_b_sofia=resumen_escenario_b_sofia,
        escenario_cg=resumen_escenario_cg,
        escenario_d_irene=resumen_escenario_d_irene,
        advertencias_esperadas=advertencias_esperadas,
    )


def _formatear_resumen(resumen: ResumenSeed) -> str:
    lineas = ["=== Comando unico de seed: OK (verificacion final pasada) ==="]
    lineas.append(
        "- seed_catalogo_real: "
        f"asignaturas={resumen.catalogo_real.total_asignaturas}, "
        f"resultados_aprendizaje={resumen.catalogo_real.total_resultados}"
    )
    lineas.append(
        "- seed_relaciones_documentadas: "
        f"fuentes_guia_docente={resumen.relaciones_documentadas.total_fuentes_guia_docente}, "
        f"relaciones={resumen.relaciones_documentadas.total_relaciones}, "
        f"resultados_propios={resumen.relaciones_documentadas.total_resultados_propios}"
    )
    lineas.append(
        "- seed_asignaturas_solo_f4: "
        f"total={resumen.asignaturas_solo_f4.total_asignaturas}, "
        f"con_idioma_verificado={resumen.asignaturas_solo_f4.total_con_idioma_verificado}"
    )
    lineas.append(
        "- seed_taxonomia_prototipo: "
        f"competencias={resumen.taxonomia_prototipo.total_competencias}, "
        f"competencia_relaciones={resumen.taxonomia_prototipo.total_competencia_relaciones}, "
        f"reglas_inferencia={resumen.taxonomia_prototipo.total_reglas_inferencia}"
    )
    lineas.append(
        "- seed_usuarios_sinteticos: "
        f"mentores={resumen.usuarios_sinteticos.total_mentores}, "
        f"estudiantes={resumen.usuarios_sinteticos.total_estudiantes}, "
        f"asignaciones={resumen.usuarios_sinteticos.total_asignaciones}"
    )
    lineas.append(
        "- seed_escenario_a: "
        f"Lucia creditos={resumen.escenario_a.total_creditos_estudiante_a} "
        f"nota_media={resumen.escenario_a.nota_media_estudiante_a}; "
        f"Marcos creditos={resumen.escenario_a.total_creditos_estudiante_b} "
        f"nota_media={resumen.escenario_a.nota_media_estudiante_b}"
    )
    lineas.append(
        "- seed_escenario_f_elena: "
        f"Elena creditos={resumen.escenario_f_elena.total_creditos_estudiante_e} "
        f"nota_media={resumen.escenario_f_elena.nota_media_estudiante_e}"
    )
    lineas.append(
        "- seed_escenario_b_sofia: "
        f"Sofia disponibilidad_anterior={resumen.escenario_b_sofia.horas_semanales_version_anterior}h "
        f"disponibilidad_actual={resumen.escenario_b_sofia.horas_semanales_actual}h "
        f"experiencias={resumen.escenario_b_sofia.total_experiencias} "
        f"competencias_acreditadas={resumen.escenario_b_sofia.total_competencias_acreditadas}"
    )
    lineas.append(
        "- seed_escenario_cg: "
        f"Daniel {resumen.escenario_cg.daniel_grado_confianza} "
        f"(competencia_estudiante_id={resumen.escenario_cg.daniel_competencia_estudiante_id}); "
        f"Pablo {resumen.escenario_cg.pablo_grado_confianza} "
        f"(competencia_estudiante_id={resumen.escenario_cg.pablo_competencia_estudiante_id})"
    )
    lineas.append(
        "- seed_escenario_d_irene: "
        f"Irene necesidades={','.join(resumen.escenario_d_irene.codigos_necesidades)} "
        f"visible_mentor={resumen.escenario_d_irene.visible_mentor}"
    )
    lineas.append(
        f"- advertencias esperadas (gap conocido del extractor, ver "
        f"seeds/catalogo_real/NOTAS_VERIFICACION.md): {len(resumen.advertencias_esperadas)}"
    )
    for c in resumen.advertencias_esperadas:
        lineas.append(_formatear_discrepancia(c))
    return "\n".join(lineas)


def _borrar_bd_si_existe(db_path: str) -> None:
    """Borra el fichero SQLite de `db_path` si existe (y no es `":memory:"`).

    Es el mecanismo de idempotencia elegido para el comando (ver
    docstring del modulo): cada ejecucion de `main` parte de una base de
    datos nueva.
    """
    if db_path == ":memory:":
        return
    ruta = Path(db_path)
    if ruta.exists():
        ruta.unlink()
    # Ficheros auxiliares del modo WAL, si quedaron de una ejecucion previa.
    for sufijo in ("-wal", "-shm"):
        auxiliar = ruta.with_name(ruta.name + sufijo)
        if auxiliar.exists():
            auxiliar.unlink()


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada CLI: `python -m app.db.seed`."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db-path",
        type=str,
        default=str(get_db_path()),
        help="Ruta del fichero SQLite de destino. Se borra si ya existe (ver "
        "mecanismo de idempotencia en el docstring del modulo).",
    )
    parser.add_argument(
        "--seeds-catalogo-real-dir", type=Path, default=DEFAULT_SEEDS_CATALOGO_REAL_DIR
    )
    parser.add_argument("--docs-dir", type=Path, default=DEFAULT_DOCS_TEXTO_DIR)
    parser.add_argument(
        "--keep-existing-db",
        action="store_true",
        help="No borrar el fichero de BD existente antes de ejecutar. Rompe la "
        "garantia de idempotencia documentada: solo para depuracion.",
    )
    args = parser.parse_args(argv)

    if not args.keep_existing_db:
        _borrar_bd_si_existe(args.db_path)

    try:
        resumen = ejecutar_seed(
            args.db_path,
            seeds_catalogo_real_dir=args.seeds_catalogo_real_dir,
            docs_texto_dir=args.docs_dir,
        )
    except ErrorVerificacionBloqueante as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(_formatear_resumen(resumen))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
