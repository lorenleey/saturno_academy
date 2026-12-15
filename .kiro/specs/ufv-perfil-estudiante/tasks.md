# Implementation Plan: Sistema 01 - Mapa Dinámico de Competencias y Perfil del Estudiante (UFV)

## Overview

Plan de implementación del Sistema 01 de Saturno Academy UFV a partir de `requirements.md` (REQ-01 a REQ-30, RN-01 a RN-26, Escenarios A-G) y `design.md` (arquitectura, modelo de datos, motor de inferencia, Correctness Properties 1-21). Prioridad: llegar cuanto antes a un recorrido funcional de extremo a extremo (login demo → perfil del estudiante → mapa con una inferencia explicable → misma información filtrada para el mentor), y completar después el resto de pantallas y reglas secundarias.

**Decisiones de lenguaje** (design.md usa lenguajes concretos, no pseudocódigo, por lo que no se pregunta al usuario): backend en Python 3 con FastAPI; frontend en React 18 + Vite + Tailwind, en **JavaScript** (design.md no exige TypeScript explícitamente; se elige JavaScript como opción razonable y más simple para el prototipo). Pruebas de ejemplo con `pytest`; pruebas de propiedades con `Hypothesis` (`settings(max_examples=100)`), tal como especifica la Testing Strategy de design.md.

**Neo4j queda fuera de los bloques 1-9** (es opcional y posterior al MVP, tal como indica design.md). El MVP debe funcionar completo con `GRAPH_BACKEND=sqlite`. Las tareas de Neo4j están en la sección "Mejoras opcionales / evolución futura" (bloque 11), marcadas `[OPCIONAL][POST-MVP]`.

Dentro de cada bloque, cuando se reordenan tareas para adelantar el recorrido end-to-end mínimo, se indica con la nota "Reordenado para e2e".

## Camino crítico al MVP

Recorrido mínimo: login demo → ver perfil del Estudiante F "Pablo" → ver el mapa con la inferencia pendiente "Desarrollo_Web" (Escenario G) → ver la misma información filtrada como Mentor 1. Orden de ejecución:

1.1 → 1.2 → 1.3 → 1.4 → 1.5 → 1.6 → 1.7 → 1.8 → 1.9 → 2.1 → 2.2 → 2.3 → 2.4 → 2.5 → 2.6 → 2.7 → 2.11 → 3.1 → 3.2 → 3.3 → 3.4 → 3.5 → 3.7 → 3.12 → 3.14 → 3.16 → 3.17 → 3.18 → 3.20 → 3.21 → 3.23 → 4.1 → 4.2 → 4.3 → 4.5 → 4.6 → 4.7 → 4.9 → 4.12 → 4.13 → 5.1 → 5.2 → 5.3 → 5.4 → 5.5 → 6.1 → 6.3 → 6.4 → 6.6 → 6.8 → 6.9 (checkpoint de cierre del recorrido e2e)

Nota: varias de estas tareas (p. ej. 3.17, 3.18, 3.20, 3.23) no son estrictamente necesarias para "ver" el recorrido, pero son dependencias estructurales de código (PrivacyFilter y la matriz de permisos las requieren) según quedaron definidas en el bloque 3; por eso se incluyen en el camino crítico aunque Pablo no tenga datos en esas categorías.

Todo lo demás (resto de pantallas, privacidad avanzada, historial, pruebas P0 exhaustivas, documentación, Neo4j) se construye después de este recorrido, en los bloques 7 a 11.

## Tasks

- [x] 1. Entorno, estructura del repositorio y base de datos SQLite

  - [x] 1.1 Crear estructura del repositorio
    - Crear `backend/app/{api/v1,core,auth,privacy,services,inference,repositories,db}`, `backend/tests/`, `frontend/src/{pages,components,api,styles}`, `frontend/tests/`, `frontend/e2e/`, `seeds/{catalogo_real,sintetico,prototipo}/`, `tools/`, `docs/`, según la estructura descrita en design.md.
    - Requisitos: infraestructura (sin REQ directo)
    - Dependencias: ninguna
    - Criterio de finalización: las carpetas existen; `backend/` y `frontend/` tienen un README breve cada una.
    - [MUST]

  - [x] 1.2 Configurar entorno backend Python
    - Crear entorno virtual, `requirements.txt` (fastapi, uvicorn, pydantic, pyjwt, pytest, hypothesis, pyyaml) y `backend/app/main.py` mínimo que arranca con `uvicorn`.
    - Requisitos: infraestructura
    - Dependencias: 1.1
    - Criterio de finalización: `uvicorn app.main:app` arranca sin error y responde en `/`.
    - [MUST]

  - [x] 1.3 Configurar entorno frontend
    - Inicializar proyecto con Vite + React (JavaScript) y Tailwind CSS en `frontend/`.
    - Requisitos: infraestructura
    - Dependencias: 1.1
    - Criterio de finalización: `npm install` y `npm run build` terminan sin error (no ejecutar `npm run dev` de forma automática; se indica al usuario que lo use manualmente).
    - [MUST]

  - [x] 1.4 Gestor de conexión SQLite, PRAGMAs y runner de migraciones
    - Implementar `backend/app/db/connection.py` (apertura de conexión, `PRAGMA foreign_keys=ON`, `PRAGMA secure_delete=ON`, modo WAL) y `backend/app/db/migrate.py` que aplica migraciones SQL numeradas en orden.
    - Requisitos: RN-22, RN-23, RN-26
    - Dependencias: 1.2
    - Criterio de finalización: ejecutar el runner sobre una BD vacía no falla y registra qué migraciones se aplicaron.
    - [MUST]

  - [x] 1.5 Migración 001: usuarios y asignaciones
    - Crear tablas `usuario`, `asignacion`, `perfil_estudiante` con las restricciones de design.md (`CHECK rol`, `UNIQUE(mentor_id, estudiante_id)`, índices).
    - Requisitos: REQ-01, REQ-20, REQ-23
    - Dependencias: 1.4
    - Criterio de finalización: la migración se aplica sin error; insertar un usuario con `rol` inválido falla por `CHECK`.
    - [MUST]

  - [x] 1.6 Migración 002: catálogo oficial UFV
    - Crear `fuente_catalogo`, `grado`, `asignatura`, `resultado_aprendizaje`, `resultado_asignatura`, `relacion_asignatura_resultado` con los estados de verificación por campo y los `CHECK`/triggers de design.md (incluido el trigger que exige `fuente_catalogo.tipo='guia_docente'` para relaciones `documentada`).
    - Requisitos: REQ-29, RN-22
    - Dependencias: 1.5
    - Criterio de finalización: insertar una asignatura con `ects_estado` fuera de (`verificado`,`pendiente_de_verificar`) falla; insertar una relación `documentada` sin fuente de tipo `guia_docente` de esa asignatura falla.
    - [MUST]

  - [x] 1.7 Migración 003: taxonomía del prototipo y reglas de inferencia
    - Crear `competencia` (`CHECK ambito='prototipo'`), `competencia_relacion`, `asignatura_competencia` (`CHECK origen='inferida'`), `regla_inferencia`, `experiencia_tema`.
    - Requisitos: REQ-30, RN-25
    - Dependencias: 1.6
    - Criterio de finalización: insertar `asignatura_competencia` con `origen != 'inferida'` falla por `CHECK`.
    - [MUST]

  - [x] 1.8 Migración 004: expediente sintético
    - Crear `matricula` (con `creditos_estado`) y `autoevaluacion_resultado` (sin FK a `acreditacion` ni `competencia_estudiante`).
    - Requisitos: REQ-02, REQ-30, RN-23, RN-24
    - Dependencias: 1.7
    - Criterio de finalización: insertar una matrícula referenciando una asignatura inexistente falla por FK.
    - [MUST]

  - [x] 1.9 Migración 005: experiencias, evidencias y competencias del estudiante
    - Crear `experiencia`, `evidencia`, `competencia_estudiante`, `conflicto_competencia`, `inferencia_evidencia`, `inferencia_evento`, `acreditacion` con los `CHECK` y triggers de design.md (p. ej. `acreditacion.evidencia_id` debe tener `tipo_evidencia='de_competencia'`).
    - Requisitos: REQ-03, REQ-04, REQ-05, REQ-06, REQ-07, RN-03, RN-04, RN-05, RN-24
    - Dependencias: 1.7, 1.8
    - Criterio de finalización: insertar una `acreditacion` apuntando a una evidencia `tipo_evidencia != 'de_competencia'` falla por el trigger.
    - [MUST]

  - [x] 1.10 Migración 006: información temporal y opcional
    - Crear `interes`, `objetivo`, `objetivo_competencia`, `disponibilidad`, `preferencia_aprendizaje`, `catalogo_necesidad`, `necesidad_funcional` (FK a `catalogo_necesidad`, sin texto libre), `visibilidad_categoria` (`DEFAULT 0`, `CHECK categoria IN (...)`), `catalogo_finalidad_dato`.
    - Requisitos: REQ-09, REQ-10, REQ-11, REQ-12, REQ-13, REQ-27, REQ-28, RN-09, RN-21
    - Dependencias: 1.5
    - Criterio de finalización: insertar una `necesidad_funcional` con código fuera de `catalogo_necesidad` falla por FK.
    - [MUST]

  - [x] 1.11 Migración 007: historial, trazabilidad y auditoría
    - Crear `historial_version`, `registro_modificacion`, `registro_eliminacion`, `acceso_mentor_log`, `grafo_proyeccion_estado`.
    - Requisitos: REQ-08, REQ-14, REQ-17, REQ-18, REQ-20, RN-12, RN-13, RN-16, RN-26
    - Dependencias: 1.5
    - Criterio de finalización: las cinco tablas existen y aceptan una fila mínima válida cada una.
    - [MUST]

  - [x]* 1.12 Pruebas de esquema
    - Escribir pruebas pytest que verifiquen los `CHECK` y triggers clave de las migraciones 001-006 (al menos uno por tabla con restricción relevante).
    - Requisitos: REQ-29, REQ-30, RN-22, RN-23
    - Dependencias: 1.5, 1.6, 1.7, 1.8, 1.9, 1.10, 1.11
    - Criterio de finalización: `pytest backend/tests/test_schema.py` pasa en verde.
    - [MUST]

  - [x] 1.13 Checkpoint - Ensure all tests pass
    - Ensure all tests pass, ask the user if questions arise.
    - [MUST]

- [x] 2. Catálogo oficial UFV y datos sintéticos

  - [x] 2.1 Verificador automático del catálogo (tools/)
    - Implementar script en `tools/` que reconstruye el inventario (asignaturas, resultados globales, relaciones) extrayendo texto de F1, F2 y F3, y lo compara contra los ficheros de `seeds/catalogo_real/`.
    - Requisitos: REQ-29, RN-22
    - Dependencias: 1.6
    - Criterio de finalización: el script implementado se ejecuta con éxito sobre un conjunto de datos de prueba (fixtures propias, no los seeds reales de 2.2-2.4) y produce un informe de diferencias con el formato esperado. No requiere que los seeds de catálogo (2.2-2.4) existan todavía.
    - **Riesgo de secuencia:** depende de poder descargar/leer los PDF F1-F3 desde las URLs del Anexo A; si no hay acceso de red en el entorno de ejecución, el script debe poder correr en modo "comparación contra copia local" de los PDF guardados en `docs/fuentes/` (ver bloque 10 y sección de riesgos). La comparación final contra los datos realmente cargados se traslada a la tarea 2.6 (no ocurre en 2.1), de forma que un fallo de red al construir/probar el verificador ya no bloquea de forma circular a 2.2-2.4.
    - [MUST]

  - [x] 2.2 Seed catálogo real: grado y asignaturas 1º-3º
    - Cargar en `seeds/catalogo_real/` el `grado`, las 34 asignaturas de 1º a 3º curso (Anexo A.1) con código, cuatrimestre, ECTS, tipología e idioma verificados, y los 26 resultados globales (Anexo A.2, COMP1 `pendiente_de_verificar`), con sus filas en `fuente_catalogo` (F1, F2).
    - Requisitos: REQ-29 (AC1-AC4, AC6-AC8), RN-22, RN-23
    - Dependencias: 1.6, 2.1
    - Criterio de finalización: consulta SQL cuenta 34 asignaturas verificadas y 180 ECTS en 1º-3º, y COMP1 con `estado='pendiente_de_verificar'`.
    - [MUST]

  - [x] 2.3 Seed relaciones documentadas y resultados propios de asignatura
    - Cargar las relaciones `documentada` de 1º y 2º curso (Anexo A.3, `metodo_vinculo='texto_identico'`, `fuente_catalogo.tipo='guia_docente'`) y los `resultado_asignatura` de ejemplo (8826, 8805, 8807).
    - Requisitos: REQ-29 (AC9), REQ-30 (AC3), RN-25
    - Dependencias: 2.2
    - Criterio de finalización: consulta SQL muestra que las 23 asignaturas de 1º y 2º curso tienen cada una al menos una relación `documentada` (52 filas en total en `relacion_asignatura_resultado`, con varias asignaturas aportando más de una relación cada una, según el Anexo A.3) y cero relaciones `documentada` para asignaturas de 3º/4º curso u optativas.
    - [MUST]

  - [x] 2.4 Seed asignaturas solo-F4
    - Cargar únicamente nombre e idioma de las asignaturas de 4º curso, optativas, PAE, PFG y AFC listadas en F4, con código/curso/ECTS/tipología `pendiente_de_verificar` y sin completar por analogía.
    - Requisitos: REQ-29 (AC5, AC6)
    - Dependencias: 2.2
    - Criterio de finalización: consulta SQL confirma que ninguna de estas filas tiene `ects_estado='verificado'`.
    - [MUST]

  - [x] 2.5 Seed taxonomía del prototipo y reglas de inferencia
    - Cargar en `seeds/prototipo/` entre 12 y 15 competencias (`ambito='prototipo'`) y las reglas `regla_inferencia` versionadas en YAML, incluida `R-WEB-01` (tema `desarrollo_web` → `Desarrollo_Web`, peso 1) y una regla para `Gestión_de_proyectos`.
    - Requisitos: REQ-30 (AC5), RN-05, RN-25
    - Dependencias: 1.7
    - Criterio de finalización: consulta SQL lista las competencias del prototipo y al menos 2 reglas activas.
    - [MUST]

  - [x] 2.6 Comando único de seed
    - Implementar `scripts/seed.py` (o `backend/app/db/seed.py`) que: (1) aplica migraciones (1.4-1.11); (2) carga los seeds 2.2-2.5 en orden; (3) una vez cargados los datos, ejecuta la comparación final del verificador (construido en 2.1) contra el contenido ya insertado en `seeds/catalogo_real/`; (4) aborta o revierte sin dejar datos parciales si el verificador reporta diferencias no esperadas (fuera de 8822/8825, marcadas `revision_manual=1`, que son diferencias esperadas).
    - Requisitos: RN-22, RN-23
    - Dependencias: 2.1, 2.2, 2.3, 2.4, 2.5
    - Criterio de finalización: ejecutar el comando dos veces consecutivas sobre una BD nueva termina ambas en éxito (idempotente o con recreación limpia de la BD), y la comparación final del verificador no reporta diferencias no esperadas.
    - [MUST]

  - [x] 2.7 Seed usuarios y asignaciones sintéticas
    - Cargar en `seeds/sintetico/` Mentor 1 (asignado a A, C, D, E, F, G), Mentor 2 (asignado solo a B) y los Estudiantes A-G, todos con `es_sintetico=1`.
    - Requisitos: REQ-01, REQ-20, REQ-23
    - Dependencias: 1.5, 2.6
    - Criterio de finalización: `GET` conceptual sobre `asignacion` muestra 6 asignaciones de Mentor 1 y 1 de Mentor 2, todas `activa=1`.
    - [MUST]

  - [x] 2.8 Seed expedientes Estudiante A "Lucía" y B "Marcos" (Escenario A)
    - Cargar matrículas coherentes con asignaturas de 1º curso (y Estadística II para B) con ECTS verificados; A con 60 créditos/nota media 7.5/12h-tardes-carga alta; B con 66 créditos/nota media 7.3/4h-fines de semana-carga baja.
    - Requisitos: REQ-02 (AC5, AC6), REQ-11, RN-23; Escenario A
    - Dependencias: 2.2, 2.7
    - Criterio de finalización: suma de `matricula.creditos` de A = 60 y de B = 66, ambos con `creditos_estado='coincide_catalogo'`.
    - [MUST]

  - [x] 2.9 Seed expediente Estudiante E "Elena" (Escenario F)
    - Cargar matrícula de 30 créditos (p. ej. 8800, 8801, 8802, 8803, 8804, 8820), nota media 7.0, sin experiencias, competencias, objetivos ni contexto.
    - Requisitos: REQ-02, REQ-24; Escenario F
    - Dependencias: 2.2, 2.7
    - Criterio de finalización: consulta SQL confirma 30 créditos para Elena y 0 filas en `experiencia`, `competencia_estudiante` (origen declarada/inferida) y `objetivo` para ella.
    - [MUST]

  - [x] 2.10 Seed perfil Estudiante C "Sofía" (Escenario B)
    - Cargar disponibilidad inicial (10h, mañanas_y_tardes, moderada) con fecha 2024-01-15 y una versión posterior (3h, fines_de_semana, baja) con fecha 2024-09-10 en `historial_version`; 3 experiencias y 5 competencias acreditadas.
    - Requisitos: REQ-11, REQ-14, REQ-16; Escenario B
    - Dependencias: 1.10, 1.11, 2.7
    - Criterio de finalización: consulta a `disponibilidad` devuelve el valor de 2024-09-10 y `historial_version` conserva el de 2024-01-15.
    - [MUST]

  - [x] 2.11 Seed perfiles Estudiante D "Daniel" y F "Pablo" (Escenarios C y G)
    - Daniel: experiencia que sustenta una `competencia_estudiante` inferida "Gestión_de_proyectos" en estado `pendiente`. Pablo: experiencia declarada "Proyecto web personal" (tema `desarrollo_web`) que sustenta "Desarrollo_Web" inferida pendiente con Grado_Confianza bajo (1 evidencia).
    - Requisitos: REQ-06, REQ-07; Escenarios C, G
    - Dependencias: 1.9, 2.5, 2.7
    - Criterio de finalización: consulta SQL muestra para Pablo una fila en `competencia_estudiante` (origen inferida, estado pendiente, grado_confianza bajo) con una fila asociada en `inferencia_evidencia`.
    - [MUST]

  - [x] 2.12 Seed necesidades funcionales Estudiante G "Irene" (Escenario D)
    - Cargar `necesidad_funcional` con códigos `recordatorios_frecuentes` y `objetivos_pequenos` del catálogo cerrado, visibilidad desactivada por defecto.
    - Requisitos: REQ-13; Escenario D
    - Dependencias: 1.10, 2.7
    - Criterio de finalización: consulta SQL muestra exactamente esos dos códigos para Irene y ninguna fila de texto libre asociada.
    - [MUST]

  - [x]* 2.13 Pruebas de humo del seed
    - Verificar: (1) ninguna tabla de catálogo tiene filas sintéticas y viceversa; (2) ningún `asignatura.ects_estado` fuera de `verificado` tiene créditos `coincide_catalogo`; (3) toda relación `documentada` tiene `fuente_catalogo.tipo='guia_docente'` de esa misma asignatura; (4) créditos superados de cada expediente son múltiplos de 3; (5) COMP1 permanece `pendiente_de_verificar`.
    - Requisitos: REQ-02, REQ-29, REQ-30, RN-22, RN-23
    - Dependencias: 2.2, 2.3, 2.4, 2.8, 2.9, 2.10, 2.11, 2.12
    - Criterio de finalización: `pytest backend/tests/test_seed_smoke.py` pasa en verde con las 5 comprobaciones.
    - [MUST]

  - [x] 2.14 Checkpoint - Ensure all tests pass
    - Ensure all tests pass, ask the user if questions arise.
    - [MUST]

- [x] 3. Backend FastAPI: capas, autenticación, autorización y errores

  - [x] 3.1 App FastAPI base y /health
    - Crear `backend/app/main.py` con prefijo `/api/v1`, CORS para el frontend local y endpoint `/health` (estado de SQLite).
    - Requisitos: infraestructura
    - Dependencias: 1.13
    - Criterio de finalización: `GET /health` devuelve `200` con `{"sqlite": "ok"}`.
    - [MUST]

  - [x] 3.2 Autenticación demo
    - Implementar `POST /api/v1/auth/demo-login` (recibe `user_id`, devuelve JWT HS256 con `sub`, `rol`, `exp` corto), `GET /api/v1/auth/personas` (lista de personas demo) y dependencia `CurrentUser`. Habilitado solo si `DEMO_MODE=true`.
    - Requisitos: REQ-01 (AC4), RN-01
    - Dependencias: 3.1, 2.14
    - Criterio de finalización: `POST /auth/demo-login` con el `user_id` de Lucía devuelve `200` y un token válido; con `DEMO_MODE=false` devuelve `404` o `403`.
    - [MUST]

  - [x] 3.3 Dependencias de autorización por rol y asignación
    - Implementar `require_student_self` y `require_mentor_for(student_id)` que consultan `asignacion` (activa) en cada petición, sin caché.
    - Requisitos: REQ-01 (AC1-AC5), REQ-20 (AC1, AC2, AC5), REQ-23 (AC4), RN-01, RN-02
    - Dependencias: 3.2
    - Criterio de finalización: desactivar una asignación en la BD y repetir la misma petición de Mentor 1 sobre ese estudiante cambia la respuesta de `200` a la respuesta de denegación en la siguiente llamada.
    - [MUST]

  - [x] 3.4 Formato de error uniforme
    - Implementar manejador de excepciones global que devuelve `{"error": {"code", "message", "details"}}` para 400/401/403/404/409/422/500.
    - Requisitos: infraestructura (soporta REQ-20, REQ-23)
    - Dependencias: 3.1
    - Criterio de finalización: una petición con JSON inválido devuelve `422` con ese formato exacto.
    - [MUST]

  - [x] 3.5 Respuesta 404 uniforme mentor/inexistente
    - Implementar que `require_mentor_for` devuelva una respuesta (código, cuerpo y cabeceras) idéntica tanto si el estudiante no existe como si no hay asignación activa, y registre el intento en `acceso_mentor_log` con `resultado='denegado'`.
    - Requisitos: REQ-20 (AC3), REQ-23 (AC2, AC3)
    - Dependencias: 3.3, 3.4
    - Criterio de finalización: comparar byte a byte la respuesta de Mentor 2 pidiendo el perfil de Lucía (no asignada) contra la de pedir un `student_id` inexistente: son idénticas.
    - [MUST]

  - [x]* 3.6 Property test Property 2: Denegación indistinguible
    - **Property 2: Denegación indistinguible**
    - **Validates: Requirements 20.3, 23.2, 23.3**
    - Dependencias: 3.5
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 3.7 Repositorios base
    - Implementar `backend/app/repositories/base.py` con helpers de acceso SQL parametrizado (sin concatenación de strings) reutilizables por los servicios.
    - Requisitos: infraestructura (soporta RN-23)
    - Dependencias: 1.13
    - Criterio de finalización: un repositorio de ejemplo (`usuario_repo.get_by_id`) devuelve una fila usando parámetros `?`.
    - [MUST]

  - [x] 3.8 Endpoints de catálogo
    - Implementar `GET /catalog/degree` y `GET /catalog/subjects` con filtros `curso`, `cuatrimestre`, `semestre`, `tipologia` y paginación (`limit`/`offset`, por defecto 50).
    - Requisitos: REQ-29 (AC1-AC3, AC11)
    - Dependencias: 3.7, 2.14
    - Criterio de finalización: `GET /catalog/subjects?semestre=1` incluye 8805 (Anual, curso 1, semestre_inicio=1, semestre_fin=2); la misma asignatura también aparece al consultar `semestre=2`.
    - [MUST]

  - [x]* 3.9 Property test Property 17: Semestres derivados y filtros del catálogo
    - **Property 17: Semestres derivados y filtros del catálogo**
    - **Validates: Requirements 29.2, 29.11**
    - Dependencias: 3.8
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 3.10 Endpoint de resultados de aprendizaje
    - Implementar `GET /catalog/learning-outcomes` (resultados globales con COMP1 pendiente, y relaciones por asignatura distinguiendo `documentada`/`inferida`).
    - Requisitos: REQ-29 (AC7, AC8), REQ-30 (AC1-AC5)
    - Dependencias: 3.8
    - Criterio de finalización: para la asignatura 8826 la respuesta incluye una relación `documentada` con `metodo_vinculo='texto_identico'`; para una asignatura de 3º curso no hay ninguna relación `documentada`.
    - [MUST]

  - [x]* 3.11 Property test Property 19: Relaciones documentadas con fuente específica
    - **Property 19: Relaciones documentadas con fuente específica**
    - **Validates: Requirements 29.9, 30.2, 30.3, 30.4, 30.5**
    - Dependencias: 3.10
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 3.12 Endpoint de información académica
    - Implementar `GET /me/academic` (expediente, notas, créditos, `creditos_estado`, fecha de última actualización).
    - Requisitos: REQ-02 (AC1-AC6)
    - Dependencias: 3.7, 2.14
    - Criterio de finalización: `GET /me/academic` para Lucía devuelve 60 créditos y `creditos_estado='coincide_catalogo'` en cada matrícula.
    - [MUST]

  - [x]* 3.13 Property test Property 18: Coherencia de créditos del expediente sintético
    - **Property 18: Coherencia de créditos del expediente sintético**
    - **Validates: Requirements 2.5, 2.6**
    - Dependencias: 3.12
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 3.14 ProfileService y endpoint de perfil
    - Implementar `ProfileService` y `GET /me/profile` devolviendo cada dato con `DataItemMeta` (`origen`, `creado_en`, `modificado_en?`, `estado?`).
    - Requisitos: REQ-17 (AC1-AC4), REQ-24 (AC1)
    - Dependencias: 3.7, 3.12
    - Criterio de finalización: cada campo de `GET /me/profile` para Lucía incluye `origen` y `creado_en`.
    - [MUST]

  - [x]* 3.15 Property test Property 15: Trazabilidad en todo dato
    - **Property 15: Trazabilidad en todo dato**
    - **Validates: Requirements 17.1, 17.2, 17.4, 2.2**
    - Dependencias: 3.14
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 3.16 ExperienceService y endpoints de experiencias
    - Implementar `GET/POST /me/experiences`, `PUT/DELETE /me/experiences/{id}`, `POST/DELETE /me/experiences/{id}/evidences[/{eid}]`, con clasificación `declarada`/`verificada` derivada en servicio y registro en `registro_modificacion` al editar.
    - Requisitos: REQ-03 (AC1-AC7), REQ-08 (AC1, AC3)
    - Dependencias: 3.7, 3.14
    - Criterio de finalización: crear una experiencia sin evidencias devuelve `estado_verificacion='declarada'`; añadir una evidencia de experiencia la cambia a `verificada`.
    - [MUST]

  - [x] 3.17 CompetencyService (declaradas) y endpoints
    - Implementar `GET/POST /me/competencies/declared`, `PUT/DELETE /me/competencies/declared/{id}`.
    - Requisitos: REQ-04 (AC1-AC5)
    - Dependencias: 3.7, 3.14
    - Criterio de finalización: declarar una competencia con `nivel` la persiste con `origen='declarada'` y el nivel indicado.
    - [MUST]

  - [x] 3.18 AcreditationService y endpoint de acreditadas
    - Implementar `GET /me/competencies/accredited`, que solo devuelve `competencia_estudiante` con `origen='acreditada'` y su evidencia `de_competencia` asociada.
    - Requisitos: REQ-05 (AC1-AC7)
    - Dependencias: 3.7, 3.14
    - Criterio de finalización: para un estudiante sin acreditadas, el endpoint devuelve lista vacía con mensaje de ausencia, no error.
    - [MUST]

  - [x]* 3.19 Property test Property 9: Solo la evidencia de competencia acredita
    - **Property 9: Solo la evidencia de competencia acredita**
    - **Validates: Requirements 5.1, 5.3, 5.6, 5.7, 30.6, 30.7, 30.8, 3.7**
    - Dependencias: 3.16, 3.18
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 3.20 PrivacyFilter (versión base) y MentorProfileOut
    - Implementar `PrivacyFilter.to_mentor_view(profile, visibility)` con el contenido siempre visible (académico, acreditadas, inferidas confirmadas, objetivos) y exclusión de inferidas no confirmadas/rechazadas y de competencias declaradas como fortaleza; definir el esquema `MentorProfileOut` como tipo distinto de `StudentProfileOut`.
    - Requisitos: REQ-19 (AC1, AC2), REQ-21 (AC1, AC2), REQ-22 (AC1, AC5)
    - Dependencias: 3.14, 3.16, 3.17, 3.18
    - Criterio de finalización: `to_mentor_view` sobre el perfil de Pablo no incluye la inferencia "Desarrollo_Web" (pendiente).
    - [MUST]

  - [x] 3.21 Endpoints de mentor (base) y vista "qué ve mi mentor"
    - Implementar `GET /mentor/students` (solo asignados), `GET /mentor/students/{id}/summary`, `GET /me/mentor-view`, ambos usando `PrivacyFilter.to_mentor_view`.
    - Requisitos: REQ-19 (AC1-AC4), REQ-20 (AC1, AC2), REQ-21 (AC1-AC4), REQ-23 (AC1)
    - Dependencias: 3.20, 3.5
    - Criterio de finalización: `GET /mentor/students` con el token de Mentor 2 devuelve solo a Marcos.
    - [MUST]

  - [x]* 3.22 Property test Property 4: Coherencia de la vista "Qué ve mi mentor"
    - **Property 4: Coherencia de la vista "Qué ve mi mentor"**
    - **Validates: Requirements 19.1, 19.2, 19.3, 19.4**
    - Dependencias: 3.21
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 3.23 Matriz de permisos aplicada a todas las rutas
    - Aplicar `require_student_self`/`require_mentor_for` a todos los routers existentes (3.8-3.21) y bloquear que un estudiante invoque rutas de mentor y viceversa (403 genérico).
    - Requisitos: REQ-01 (AC2, AC3), tabla de matriz de permisos de design.md
    - Dependencias: 3.8, 3.10, 3.12, 3.14, 3.16, 3.17, 3.18, 3.21
    - Criterio de finalización: el token de Lucía (estudiante) usado contra `GET /mentor/students` devuelve `403`.
    - [MUST]

  - [x]* 3.24 Property test Property 1: Autorización por rol y asignación
    - **Property 1: Autorización por rol y asignación**
    - **Validates: Requirements 1.1, 1.2, 1.3, 1.5, 20.1, 20.2, 20.5, 23.1, 23.4**
    - Dependencias: 3.23
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 3.25 Checkpoint - Ensure all tests pass
    - Ensure all tests pass, ask the user if questions arise. Recorrido manual: demo-login como Pablo → `GET /me/profile` → demo-login como Mentor 1 → `GET /mentor/students/{pablo_id}/summary`.
    - [MUST]

- [x] 4. Motor de inferencias explicables

  - [x] 4.1 Módulo puro del motor de inferencia
    - Implementar `backend/app/inference/engine.py` con `evaluate(facts, rules, existing_state) -> InferenceResult`, sin I/O, según la interfaz de design.md.
    - Requisitos: REQ-06 (AC1)
    - Dependencias: 3.25
    - Criterio de finalización: `evaluate([], [], [])` devuelve una lista vacía (sin evidencias, sin propuestas).
    - [MUST]

  - [x] 4.2 Carga de reglas declarativas
    - Implementar el emparejamiento de `criterio` (asignatura aprobada, experiencia con tema, evidencia de experiencia) contra los hechos, usando las reglas cargadas en 2.5.
    - Requisitos: REQ-06 (AC1, AC2), RN-05
    - Dependencias: 4.1
    - Criterio de finalización: con el hecho "experiencia declarada, tema desarrollo_web" y la regla `R-WEB-01`, `evaluate` genera un candidato para "Desarrollo_Web".
    - [MUST]

  - [x] 4.3 Puntuación por evidencia sustentante
    - Implementar la tabla de puntos de design.md (asignatura ≥7→2, <7→1; experiencia verificada→2, declarada→1) y la acotación del total a máximo 8.
    - Requisitos: REQ-06 (AC3, AC4), RN-05
    - Dependencias: 4.2
    - Criterio de finalización: para Pablo (1 experiencia declarada relacionada), el score calculado es 1.
    - [MUST]

  - [x]* 4.4 Property test Property 6: Completitud de toda inferencia y vacío sin evidencias
    - **Property 6: Completitud de toda inferencia y vacío sin evidencias**
    - **Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.7, 6.8, 15.5, 24.2**
    - Dependencias: 4.3
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 4.5 Grado_Confianza y umbral de evidencia única
    - Implementar los umbrales (≥5 alto, 3-4 medio, 1-2 bajo, 0 sin inferencia) y la regla "una competencia con una única evidencia nunca supera medio".
    - Requisitos: REQ-06 (AC3, AC8), RN-05, RN-20
    - Dependencias: 4.3
    - Criterio de finalización: con score 1, Pablo obtiene `grado_confianza='bajo'`.
    - [MUST]

  - [x] 4.6 Generación de explicación por plantilla
    - Implementar la plantilla "Inferida porque {evidencias}. Confianza {grado}: {n} evidencias, de ellas {k} verificadas.", con evidencias en orden estable (tipo y fecha).
    - Requisitos: REQ-06 (AC2, AC6), REQ-07 (AC1)
    - Dependencias: 4.5
    - Criterio de finalización: la explicación generada para Pablo coincide textualmente con el ejemplo de design.md (Escenario G, paso inicial).
    - [MUST]

  - [x] 4.7 Upsert sin duplicado, determinismo e idempotencia
    - Implementar la clave `(estudiante, competencia, origen='inferida')` y garantizar que reaplicar `evaluate` sobre su propio resultado no cambia nada.
    - Requisitos: REQ-06 (AC1, AC3)
    - Dependencias: 4.6
    - Criterio de finalización: ejecutar `evaluate` dos veces con los mismos hechos produce el mismo resultado (comparación estructural).
    - [MUST]

  - [x]* 4.8 Property test Property 7: Determinismo e idempotencia del motor
    - **Property 7: Determinismo e idempotencia del motor**
    - **Validates: Requirements 6.1, 6.3**
    - Dependencias: 4.7
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 4.9 Recálculo con nuevas evidencias (Escenario G)
    - Al añadir una evidencia de experiencia que verifica una experiencia relacionada, recalcular score/grado/explicación, marcar `nuevas_evidencias=1`, y si el estado era `confirmada` mantenerlo pero exigir revisión (el flag se limpia al revisar).
    - Requisitos: REQ-06 (AC9); Escenario G
    - Dependencias: 4.7
    - Criterio de finalización: tras añadir el certificado de bootcamp de Pablo, su inferencia pasa a score 3, `grado_confianza='medio'` y `nuevas_evidencias=1`.
    - [MUST]

  - [x]* 4.10 Property test Property 10: Clasificación de la experiencia y efecto de la verificación
    - **Property 10: Clasificación de la experiencia y efecto de la verificación**
    - **Validates: Requirements 3.4, 3.5, 6.9**
    - Dependencias: 4.9, 3.16
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 4.11 No reproponer rechazadas salvo evidencia nueva relevante
    - Implementar que una inferencia `rechazada` no reaparezca salvo que se añada evidencia nueva posterior al rechazo con ≥2 puntos; en ese caso pasa a `pendiente` con `nuevas_evidencias=1` y se registra `inferencia_evento(accion='reabierta_por_evidencia')`, conservando el evento de rechazo original.
    - Requisitos: REQ-07 (AC3), RN-06
    - Dependencias: 4.9
    - Criterio de finalización: prueba de ejemplo (pytest) reproduce exactamente este flujo con Daniel (Escenario C) y verifica que, sin evidencia nueva relevante, la inferencia rechazada no vuelve a aparecer.
    - [MUST]

  - [x] 4.12 InferenceService: persistencia de candidatos
    - Implementar el servicio que invoca `evaluate` tras cambios en experiencias/evidencias/matrículas (conectado a 3.16) y hace upsert en `competencia_estudiante`/`inferencia_evidencia`.
    - Requisitos: REQ-06 (AC1)
    - Dependencias: 4.11, 3.16
    - Criterio de finalización: crear una experiencia con tema `desarrollo_web` para un estudiante sin inferencias genera automáticamente una fila `competencia_estudiante` (origen inferida, pendiente).
    - [MUST]

  - [x] 4.13 Endpoints de inferencias: listar, confirmar, rechazar, marcar revisada
    - Implementar `GET /me/competencies/inferred`, `POST .../confirm`, `POST .../reject`, `POST .../mark-reviewed`, con registro en `inferencia_evento` (REQ-07 AC4) y `409` si el estado ya está resuelto.
    - Requisitos: REQ-06 (AC4-AC9), REQ-07 (AC1-AC4)
    - Dependencias: 4.12
    - Criterio de finalización: `POST /me/competencies/inferred/{id}/reject` sobre la inferencia de Daniel cambia su estado a `rechazada` y una segunda llamada devuelve `409`.
    - [MUST]

  - [x]* 4.14 Property test Property 8: Rechazadas fuera del mapa y de las fortalezas
    - **Property 8: Rechazadas fuera del mapa y de las fortalezas**
    - **Validates: Requirements 7.3, 15.3, 22.5**
    - Dependencias: 4.13
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 4.15 Detección de conflicto_competencia
    - Implementar la detección de conflicto solo entre una competencia `declarada` y otra `acreditada` con `nivel` incompatible, y `POST /me/conflicts/{id}/mark-reviewed`.
    - Requisitos: REQ-22 (AC4), RN-20
    - Dependencias: 4.13, 3.17, 3.18
    - Criterio de finalización: declarar un nivel incompatible con una acreditación existente crea una fila en `conflicto_competencia` con `estado='pendiente'`.
    - [MUST]

  - [x]* 4.16 Property test Property 20: Conflictos solo entre afirmaciones comparables
    - **Property 20: Conflictos solo entre afirmaciones comparables**
    - **Validates: Requirements 22.4**
    - Dependencias: 4.15
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [x] 4.17 Aislamiento del motor respecto a datos personales sensibles
    - Garantizar en código y pruebas que `evaluate` nunca recibe necesidades funcionales, disponibilidad, preferencias ni intereses como hechos, y que no existen reglas sobre salud/personalidad/inteligencia.
    - Requisitos: REQ-25 (AC... aislamiento del motor), RN-09, RN-10, RN-11
    - Dependencias: 4.12
    - Criterio de finalización: inspección de la firma de `facts` en `engine.py` no incluye ninguno de esos campos; prueba de ejemplo lo confirma.
    - [MUST]

  - [x] 4.18 Endpoint de autoevaluación de resultados de aprendizaje
    - Implementar `POST/DELETE /me/subjects/{matricula_id}/learning-outcomes/{ra_id}/self-assess`, que registra `autoevaluacion_resultado` sin generar acreditación ni inferencia confirmada.
    - Requisitos: REQ-30 (AC8)
    - Dependencias: 3.10, 4.17
    - Criterio de finalización: tras autoevaluar un resultado, `GET /me/competencies/accredited` no cambia.
    - [SHOULD]

  - [x] 4.19 Checkpoint - Ensure all tests pass
    - Ensure all tests pass, ask the user if questions arise. Verificar manualmente el Escenario G completo (Pablo: bajo → medio) con pytest.
    - [MUST]

- [ ] 5. Frontend React + Vite + Tailwind (estructura base)

  - [ ] 5.1 Rutas de la aplicación
    - Configurar React Router con las rutas de design.md (`/`, `/app/mapa`, `/app/trayectoria`, `/app/experiencias`, `/app/intereses-objetivos`, `/app/contexto`, `/app/privacidad`, `/app/evolucion`, `/app/origen/:kind/:id`, `/mentor`, `/mentor/estudiantes/:id`, `/mentor/estudiantes/:id/mapa`, `/mentor/estudiantes/:id/desarrollo`) como páginas placeholder.
    - Requisitos: infraestructura (soporta todas las pantallas)
    - Dependencias: 1.3
    - Criterio de finalización: navegar manualmente a cada ruta muestra un componente placeholder sin error 404 de routing.
    - [MUST]

  - [ ] 5.2 Cliente API y gestión de sesión
    - Implementar `frontend/src/api/client.js` (fetch con base URL de `VITE_API_URL`, inyección de token) y TanStack Query; guardar el token en `sessionStorage`.
    - Requisitos: infraestructura
    - Dependencias: 5.1
    - Criterio de finalización: una llamada de prueba a `/health` desde el cliente devuelve `200` en consola.
    - [MUST]

  - [ ] 5.3 Pantalla de inicio / selector de persona demo
    - Implementar `/` con tarjetas de personas demo (`GET /auth/personas`), botón que llama a `POST /auth/demo-login` y guarda el token, y banner "Prototipo con datos ficticios...".
    - Requisitos: REQ-01 (AC4, soporte UI)
    - Dependencias: 5.2, 3.2
    - Criterio de finalización: seleccionar "Pablo" navega a `/app/mapa` con el token guardado en `sessionStorage`.
    - [MUST]

  - [ ] 5.4 Layouts base y guard de rutas por rol
    - Implementar layout con rail lateral para estudiante y layout de mentor, cada uno con guard que redirige a `/` si el rol del token no corresponde a la sección.
    - Requisitos: REQ-01 (AC1-AC3)
    - Dependencias: 5.3
    - Criterio de finalización: con el token de Pablo (estudiante), navegar a `/mentor` redirige a `/`.
    - [MUST]

  - [ ] 5.5 Componentes base y paleta "Saturno"
    - Configurar en Tailwind la paleta de colores, tipografía (Inter + display serif para títulos) y componentes reutilizables: tarjeta, chip, toast, skeleton de carga, estado vacío.
    - Requisitos: directrices visuales de design.md (soporta REQ-24, RN-17)
    - Dependencias: 5.1
    - Criterio de finalización: existe un componente `<EmptyState />` y uno `<Skeleton />` usados al menos una vez en una página placeholder.
    - [MUST]

  - [ ] 5.6 Checkpoint - Ensure all tests pass
    - Ensure all tests pass, ask the user if questions arise. Recorrido manual: abrir `/`, elegir una persona demo, llegar al layout correcto según su rol.
    - [MUST]

- [ ] 6. Visualización interactiva del mapa de competencias (Cytoscape.js)

  - [ ] 6.1 GraphProvider y endpoints del mapa
    - Implementar `SqliteGraphProvider` (backend) que construye `GraphOut` (`nodes[]`, `edges[]`, `meta`) desde SQLite, y `GET /me/map`, `GET /mentor/students/{id}/map` (este último sobre el `MentorView` ya filtrado por `PrivacyFilter`).
    - Requisitos: REQ-15 (AC1), REQ-30 (AC1, AC2)
    - Dependencias: 3.25, 4.19
    - Criterio de finalización: `GET /me/map` para Pablo incluye un nodo de competencia "Desarrollo_Web" con borde discontinuo (estado pendiente) y una arista punteada hacia su experiencia.
    - [MUST]
    - Nota: reordenado para e2e; el GraphProvider se implementa antes de la UI del mapa (6.2+) porque el frontend depende de este endpoint.

  - [ ]* 6.2 Property test Property 21: Contrato del grafo entre backends
    - **Property 21: Contrato del grafo entre backends**
    - **Validates: Requirements 15.1, 15.3, 30.1, 30.2**
    - Alcance reducido al MVP: se verifica el contrato de salida (`GraphOut`) y las invariantes (sin rechazadas, documentada≠inferida) sobre `SqliteGraphProvider` únicamente; la comparación con `Neo4jGraphProvider` se traslada a 11.4 (bloque opcional).
    - Dependencias: 6.1
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [ ] 6.3 Componente GraphCanvas con Cytoscape.js
    - Implementar `<GraphCanvas readOnly={...} />` con layout `dagre`, que consume `GET /me/map` y renderiza nodos/aristas básicos.
    - Requisitos: REQ-15 (AC1)
    - Dependencias: 6.1, 5.4
    - Criterio de finalización: `/app/mapa` con el token de Pablo muestra al menos un nodo en el lienzo.
    - [MUST]

  - [ ] 6.4 Leyenda y estilos por forma/borde/relleno
    - Implementar los estilos de los 4 estados de competencia (acreditada, declarada, inferida pendiente, inferida confirmada) y de los nodos asignatura/resultado/experiencia/evidencia/objetivo, con leyenda visible.
    - Requisitos: REQ-15 (AC2), RN-04
    - Dependencias: 6.3
    - Criterio de finalización: el nodo "Desarrollo_Web" de Pablo se renderiza con borde discontinuo e icono de interrogación, según la leyenda.
    - [MUST]

  - [ ] 6.5 Aristas documentada/inferida y exclusión de rechazadas
    - Implementar línea sólida para relaciones `documentada` y punteada para `inferida`; no dibujar nodos de competencias inferidas rechazadas.
    - Requisitos: REQ-15 (AC3), REQ-30 (AC2)
    - Dependencias: 6.4
    - Criterio de finalización: tras rechazar la inferencia de Daniel, su nodo "Gestión_de_proyectos" desaparece del mapa sin recargar manualmente la página (tras refetch).
    - [MUST]

  - [ ] 6.6 Panel de detalle y confirmar/rechazar
    - Implementar el panel lateral/flotante con origen, fechas, explicación, grado de confianza, evidencias, estado y conflicto si lo hay; botones "Confirmar"/"Rechazar" visibles solo en inferidas pendientes del estudiante.
    - Requisitos: REQ-06 (AC1-AC8), REQ-07 (AC1, AC2)
    - Dependencias: 6.4
    - Criterio de finalización: hacer clic en el nodo de Pablo muestra la explicación exacta generada en 4.6 y los botones Confirmar/Rechazar.
    - [MUST]

  - [ ] 6.7 Estado vacío e insignia de nuevas evidencias
    - Implementar el lienzo vacío con mensaje no directivo cuando no hay datos (Elena) y la insignia "Hay evidencias nuevas pendientes de revisión" cuando `nuevas_evidencias=1` (Pablo tras el bootcamp).
    - Requisitos: REQ-15 (AC5), REQ-24 (AC1, AC3); Escenario F, G
    - Dependencias: 6.4
    - Criterio de finalización: `/app/mapa` para Elena muestra el mensaje de estado vacío sin generar nodos de competencia.
    - [MUST]

  - [ ] 6.8 Modo mentor del mapa
    - Reutilizar `<GraphCanvas readOnly />` en `/mentor/estudiantes/:id/mapa`, consumiendo `GET /mentor/students/{id}/map`, sin botones de acción.
    - Requisitos: REQ-15 (AC1-AC4), REQ-21 (AC2)
    - Dependencias: 6.1, 5.4
    - Criterio de finalización: Mentor 1 ve el mapa de Pablo sin el nodo "Desarrollo_Web" (pendiente, no confirmada) y sin botones Confirmar/Rechazar.
    - [MUST]

  - [ ] 6.9 Checkpoint - Ensure all tests pass (cierre del recorrido e2e mínimo)
    - Ensure all tests pass, ask the user if questions arise. Confirmar manualmente el recorrido completo: login demo (Pablo) → `/app/mapa` (perfil cargado; inferencia "Desarrollo_Web" pendiente visible en el panel de detalle) → login demo (Mentor 1) → `/mentor/estudiantes/{pablo_id}/mapa` (misma información filtrada, sin la inferencia pendiente).
    - [MUST]

- [ ] 7. Experiencia completa de estudiante y mentor (resto de pantallas)

  - [ ] 7.1 Finalidad de datos opcionales y componente DataPurposeCard
    - Implementar `GET /me/data-purposes` (desde `catalogo_finalidad_dato`, seed de las 4 categorías) y el componente `<DataPurposeCard />` (finalidad, obligatoriedad, uso, quién puede verlo, modificable, eliminable).
    - Requisitos: REQ-28 (AC1-AC5)
    - Dependencias: 1.10, 5.5
    - Criterio de finalización: `<DataPurposeCard categoria="intereses" />` renderiza los 5 campos de finalidad antes de cualquier formulario que lo use.
    - [MUST]

  - [ ] 7.2 Pantalla Trayectoria académica
    - Implementar `/app/trayectoria`: línea por curso, tarjetas de asignaturas aprobadas, etiquetas "Catálogo UFV (fuente pública)" vs "Expediente sintético", "Pendiente de verificar" para 4º/optativas, fecha de última actualización.
    - Requisitos: REQ-02 (AC1-AC4), REQ-29 (AC10)
    - Dependencias: 6.9, 3.12
    - Criterio de finalización: `/app/trayectoria` para Lucía muestra sus asignaturas de 1º curso con ECTS verificados y sin ninguna marcada "pendiente de verificar".
    - [MUST]

  - [ ] 7.3 Acción de autoevaluación en Trayectoria
    - Añadir en `/app/trayectoria` la acción "Autoevaluar resultado de aprendizaje" rotulada como autoevaluación personal, distinguiendo relación documentada de inferida.
    - Requisitos: REQ-30 (AC8)
    - Dependencias: 7.2, 4.18
    - Criterio de finalización: autoevaluar un resultado de una asignatura de Lucía no cambia su lista de competencias acreditadas.
    - [SHOULD]

  - [ ] 7.4 Backend de intereses y objetivos
    - Implementar `GET/PUT/DELETE /me/interests` y `GET/POST/PUT/DELETE /me/goals[/{id}]` (con `objetivo_competencia`).
    - Requisitos: REQ-09 (AC1-AC5), REQ-10 (AC1-AC5)
    - Dependencias: 1.10, 3.7
    - Criterio de finalización: `POST /me/goals` con una competencia vinculada crea la fila en `objetivo_competencia`.
    - [MUST]

  - [ ] 7.5 Pantalla Experiencias y evidencias
    - Implementar `/app/experiencias`: lista con distintivo Declarada/Verificada, formulario tipo/descripción/fechas/evidencias (subida simulada: solo nombre y metadatos), distinción evidencia de experiencia vs de competencia. Acepta texto libre en títulos sin filtrar por palabras clave médicas.
    - Requisitos: REQ-03 (AC1-AC7), REQ-13 (AC7)
    - Dependencias: 3.16, 6.9
    - Criterio de finalización: crear una experiencia con el título "IA aplicada a la salud mental" se guarda sin bloqueo ni advertencia de filtrado.
    - [MUST]

  - [ ] 7.6 Pantalla Intereses y objetivos
    - Implementar `/app/intereses-objetivos`: chips editables de intereses precedidos por `<DataPurposeCard categoria="intereses" />` con interruptor de visibilidad (desactivado por defecto); tarjetas de objetivos vinculadas a competencias. Listas vacías son estado válido.
    - Requisitos: REQ-09 (AC1-AC5), REQ-10 (AC1-AC5), REQ-13 (AC7, aplicado a intereses/objetivos como texto libre)
    - Dependencias: 7.1, 7.4
    - Criterio de finalización: para un estudiante sin intereses ni objetivos, la pantalla muestra listas vacías sin mensaje de error.
    - [MUST]

  - [ ] 7.7 Backend de contexto y preferencias
    - Implementar `GET/PUT/DELETE /me/availability`, `GET/PUT/DELETE /me/learning-preferences`, `GET/PUT/DELETE /me/functional-needs` (solo códigos de `catalogo_necesidad`, sin texto libre), devolviendo `meta.estado` (`sin_datos`/`omitido_por_estudiante`) cuando corresponda.
    - Requisitos: REQ-11 (AC1-AC5), REQ-12 (AC1-AC5), REQ-13 (AC1-AC6), REQ-24 (AC4)
    - Dependencias: 1.10, 3.7
    - Criterio de finalización: `PUT /me/functional-needs` con un código fuera del catálogo devuelve `422`; con `recordatorios_frecuentes` devuelve `200` y lo persiste.
    - [MUST]

  - [ ]* 7.8 Property test Property 14: Necesidades funcionales solo del catálogo y sin influencia
    - **Property 14: Necesidades funcionales solo del catálogo y sin influencia**
    - **Validates: Requirements 13.1, 13.2, 25.1, 25.2, 25.3**
    - Dependencias: 7.7, 4.17
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [ ] 7.9 Pantalla Contexto y preferencias
    - Implementar `/app/contexto`: secciones plegables (Disponibilidad, Preferencias de aprendizaje, Necesidades de organización y apoyo), cada una precedida por `<DataPurposeCard />` y botón "Omitir"; necesidades como lista de opciones sin campo libre.
    - Requisitos: REQ-11, REQ-12, REQ-13, REQ-18 (AC1-AC3)
    - Dependencias: 7.1, 7.7
    - Criterio de finalización: pulsar "Omitir" en Disponibilidad persiste `meta.estado='omitido_por_estudiante'` y `omitido_en`.
    - [MUST]

  - [ ] 7.10 Serialización neutra de disponibilidad
    - Garantizar que `/me/availability` y las pantallas que la muestran usan solo pares neutros (`horas_semanales`, `franjas`, `modalidad`, `carga_deseada`), sin etiquetas como "limitada" o "restringida".
    - Requisitos: REQ-26 (AC1-AC4)
    - Dependencias: 7.7, 7.9
    - Criterio de finalización: inspección manual confirma que ninguna etiqueta de la UI o la API usa esos términos.
    - [MUST]

  - [ ]* 7.11 Test de contrato: etiquetas neutras de disponibilidad
    - Prueba de contrato (pytest) que recorre todas las respuestas de `/me/availability` y `/mentor/students/{id}/context` buscando una lista cerrada de términos prohibidos ("limitada", "restringida", "insuficiente", etc.) y falla si aparece alguno.
    - Requisitos: REQ-26 (AC2)
    - Dependencias: 7.10
    - Criterio de finalización: `pytest backend/tests/test_contract_neutral_labels.py` pasa en verde.
    - [MUST]

  - [ ] 7.12 Backend de historial y trazabilidad de consulta
    - Implementar `GET /me/timeline`, `GET /me/history`, `GET /me/provenance/{kind}/{id}`.
    - Requisitos: REQ-14 (AC5), REQ-16 (AC1-AC4), REQ-17 (AC1-AC4)
    - Dependencias: 3.7, 3.14
    - Criterio de finalización: `GET /me/history` para Sofía (Escenario B) incluye la versión de disponibilidad de 2024-01-15.
    - [SHOULD]

  - [ ] 7.13 Pantalla Evolución temporal y panel Origen de cada dato
    - Implementar `/app/evolucion` (línea temporal vertical, iconos distintos para información estable/temporal, "antes → ahora" en disponibilidad) y `/app/origen/:kind/:id` (origen, creación, modificación, explicación/estado si es inferido).
    - Requisitos: REQ-16 (AC1-AC4), REQ-17 (AC1-AC4)
    - Dependencias: 7.12
    - Criterio de finalización: `/app/evolucion` para Sofía muestra el cambio de disponibilidad del 2024-01-15 al 2024-09-10 con ambas fechas.
    - [SHOULD]

  - [ ] 7.14 Pantalla Mentor: estudiantes asignados
    - Implementar `/mentor`: tarjetas con nombre ficticio y fecha de última actualización, búsqueda solo entre asignados.
    - Requisitos: REQ-20 (AC1), REQ-23 (AC1)
    - Dependencias: 3.21, 5.4
    - Criterio de finalización: Mentor 1 ve 6 tarjetas; Mentor 2 ve 1.
    - [MUST]

  - [ ] 7.15 Pantalla Mentor: Resumen
    - Implementar `/mentor/estudiantes/:id`: información académica, competencias acreditadas, objetivos, categorías opcionales visibles, fecha de actualización, mensaje de "información insuficiente" si corresponde.
    - Requisitos: REQ-21 (AC1-AC5)
    - Dependencias: 3.21, 7.14
    - Criterio de finalización: el resumen de Elena (Escenario F) muestra el mensaje "Este perfil aún no tiene suficiente información para mostrar conclusiones".
    - [MUST]

  - [ ] 7.16 Backend y pantalla Mentor: Fortalezas y áreas de desarrollo
    - Implementar `GET /mentor/students/{id}/strengths` y `/mentor/estudiantes/:id/desarrollo`: fortalezas = acreditadas + inferidas confirmadas etiquetadas, áreas de desarrollo = competencias vinculadas a objetivos no consolidadas, conflictos con indicación "pendiente de revisión humana".
    - Requisitos: REQ-22 (AC1-AC6)
    - Dependencias: 3.20, 4.15, 7.14
    - Criterio de finalización: las fortalezas de Pablo no incluyen "Desarrollo_Web" (pendiente) hasta que se confirme.
    - [MUST]

  - [ ]* 7.17 Property test Property 5: Fortalezas del mentor
    - **Property 5: Fortalezas del mentor**
    - **Validates: Requirements 21.2, 22.1, 22.5**
    - Dependencias: 7.16
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [ ] 7.18 Pantalla de acceso denegado del mentor
    - Implementar pantalla genérica "No se encontró el recurso" para cuando el backend devuelve el 404 uniforme de 3.5.
    - Requisitos: REQ-20 (AC3), REQ-23 (AC2)
    - Dependencias: 3.5, 5.4
    - Criterio de finalización: Mentor 2 navegando a `/mentor/estudiantes/{lucia_id}` ve esa pantalla genérica.
    - [MUST]

  - [ ] 7.19 Checkpoint - Ensure all tests pass
    - Ensure all tests pass, ask the user if questions arise.
    - [MUST]

- [ ] 8. Privacidad, historial y trazabilidad

  - [ ] 8.1 Backend de visibilidad por categoría
    - Implementar `GET/PUT /me/visibility` sobre `visibilidad_categoria` (4 categorías, `DEFAULT 0`, aplicación inmediata) y `GET /mentor/students/{id}/context`.
    - Requisitos: REQ-27 (AC1-AC6)
    - Dependencias: 1.10, 3.20
    - Criterio de finalización: `PUT /me/visibility` activando `intereses` hace que `GET /mentor/students/{id}/context` de Mentor 1 incluya los intereses de ese estudiante en la siguiente petición.
    - [MUST]

  - [ ]* 8.2 Property test Property 3: Visibilidad por categoría opcional
    - **Property 3: Visibilidad por categoría opcional**
    - **Validates: Requirements 21.2, 21.5, 22.6, 27.2, 27.3, 27.4, 27.5, 27.6**
    - Dependencias: 8.1
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [ ] 8.3 Ampliar PrivacyFilter con las 4 categorías opcionales
    - Extender `to_mentor_view` para incluir `contexto_disponibilidad`, `preferencias_aprendizaje`, `necesidades_funcionales` e `intereses` solo si `visible_mentor=1`, reutilizada por `/mentor/students/{id}/summary`, `/mentor/students/{id}/strengths` y `/mentor/students/{id}/context`.
    - Requisitos: REQ-19 (AC1-AC4), REQ-21 (AC5), REQ-22 (AC6), REQ-26 (AC4), REQ-27 (AC6)
    - Dependencias: 8.1, 3.20
    - Criterio de finalización: desactivar la visibilidad de `intereses` de un estudiante hace que `/mentor/students/{id}/summary` deje de incluirlos en la siguiente petición.
    - [MUST]

  - [ ] 8.4 Pantalla Privacidad y visibilidad
    - Implementar `/app/privacidad`: interruptores de las 4 categorías y panel "Esto es lo que ve tu mentor ahora" (bloques "Siempre visible"/"Visible porque lo activaste"/"No visible") renderizado desde `/me/mentor-view`.
    - Requisitos: REQ-19 (AC1-AC4), REQ-27 (AC1-AC5)
    - Dependencias: 8.3, 7.19
    - Criterio de finalización: activar el interruptor de "intereses" actualiza el panel sin recargar la página.
    - [MUST]

  - [ ] 8.5 Registro de accesos del mentor (transparencia)
    - Implementar `GET /me/mentor-access-log` y mostrarlo en `/app/privacidad`.
    - Requisitos: REQ-19 (soporte transparencia), REQ-20 (AC4)
    - Dependencias: 3.5, 8.4
    - Criterio de finalización: tras una consulta de Mentor 1 al resumen de Pablo, `GET /me/mentor-access-log` de Pablo muestra esa entrada con fecha y resultado `permitido`.
    - [MUST]

  - [ ] 8.6 Historial acotado de Información_Temporal
    - Implementar el guardado en `historial_version` (hasta 24 versiones anteriores por dato, purga de la más antigua al superar) para intereses, objetivos, disponibilidad y preferencias.
    - Requisitos: REQ-14 (AC1-AC5)
    - Dependencias: 1.11, 7.6, 7.9
    - Criterio de finalización: actualizar la disponibilidad de un estudiante 25 veces deja exactamente 24 versiones en `historial_version`.
    - [MUST]

  - [ ]* 8.7 Property test Property 11: Historial temporal acotado
    - **Property 11: Historial temporal acotado**
    - **Validates: Requirements 14.1, 14.2, 14.3, 14.4, 8.2**
    - Dependencias: 8.6
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [ ] 8.8 Registro de modificación sin valor anterior
    - Implementar que editar una experiencia, una competencia declarada o una necesidad funcional inserte solo `registro_modificacion(fecha, categoria, usuario)`, sin conservar el valor anterior.
    - Requisitos: REQ-08 (AC1), REQ-13 (AC6)
    - Dependencias: 1.11, 3.16, 3.17, 7.7
    - Criterio de finalización: tras editar una experiencia, no existe ninguna tabla activa con su valor anterior; `registro_modificacion` tiene una fila nueva.
    - [MUST]

  - [ ]* 8.9 Property test Property 12: Sin valor anterior en datos estables y necesidades funcionales
    - **Property 12: Sin valor anterior en datos estables y necesidades funcionales**
    - **Validates: Requirements 8.1, 13.6, 14.7**
    - Dependencias: 8.8
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [ ] 8.10 Eliminación transaccional de dato opcional
    - Implementar, en una única transacción: borrar la fila actual, purgar todas sus versiones en `historial_version`, insertar `registro_eliminacion(fecha, categoria, usuario)`, incrementar `graph_version`, y aplicar `PRAGMA secure_delete`, `wal_checkpoint(TRUNCATE)` y `VACUUM` de mejor esfuerzo.
    - Requisitos: REQ-08 (AC5), REQ-14 (AC6), REQ-18 (AC4, AC5)
    - Dependencias: 8.6, 8.8
    - Criterio de finalización: eliminar los intereses de un estudiante con 5 versiones previas deja 0 filas de contenido en `interes` e `historial_version` para esa entidad, y 1 fila en `registro_eliminacion`.
    - [MUST]

  - [ ]* 8.11 Property test Property 13: Sin contenido tras eliminar
    - **Property 13: Sin contenido tras eliminar**
    - **Validates: Requirements 8.5, 14.6, 18.4, 18.5**
    - Dependencias: 8.10
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [ ] 8.12 Bloqueo de modificación del catálogo y del expediente sintético
    - Implementar el rechazo explícito (sin ruta de escritura expuesta) de cualquier intento del estudiante de modificar `asignatura`, `resultado_aprendizaje`, `grado` o `matricula`.
    - Requisitos: REQ-08 (AC4)
    - Dependencias: 3.8, 3.10, 3.12
    - Criterio de finalización: no existe ningún endpoint `PUT/POST/DELETE` sobre `/catalog/*` ni sobre `/me/academic`; un intento directo contra la BD sin pasar por la API queda fuera del alcance de la API (verificado por revisión de rutas).
    - [MUST]

  - [ ]* 8.13 Property test Property 16: Datos académicos oficiales inmutables
    - **Property 16: Datos académicos oficiales inmutables**
    - **Validates: Requirements 8.4**
    - Dependencias: 8.12
    - Criterio de finalización: la prueba Hypothesis (100 iteraciones) pasa en verde.
    - [MUST]

  - [ ] 8.14 Aviso de limitación RN-26 en la UI
    - Añadir en los botones "Eliminar esta información" (Contexto, Intereses) un texto de confirmación que explica que la eliminación aplica a la aplicación y no cubre copias de seguridad ni exportaciones externas.
    - Requisitos: REQ-18 (AC5), RN-26
    - Dependencias: 8.10, 7.9, 7.6
    - Criterio de finalización: el modal de confirmación de eliminación de intereses muestra ese texto antes de ejecutar la acción.
    - [MUST]

  - [ ] 8.15 Checkpoint - Ensure all tests pass
    - Ensure all tests pass, ask the user if questions arise. Recorrido manual del Escenario B (cambio de disponibilidad conservando historial).
    - [MUST]

- [ ] 9. Pruebas esenciales P0

  - [ ] 9.1 Configuración global de Hypothesis y fixtures compartidas
    - Configurar un perfil de Hypothesis con `max_examples=100` para todo el proyecto y fixtures reutilizables de SQLite en memoria con estudiantes/mentores/asignaciones generados.
    - Requisitos: infraestructura de pruebas (Testing Strategy de design.md)
    - Dependencias: 8.15
    - Criterio de finalización: `pytest.ini`/`conftest.py` define el perfil y al menos dos pruebas de propiedad existentes lo usan sin configurarlo de nuevo.
    - [MUST]

  - [ ] 9.2 Consolidación de la suite de propiedades P0
    - Ejecutar en conjunto las pruebas de las Properties 1, 2, 3, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19 y 20 (ya escritas en los bloques 3, 4, 7 y 8) y corregir cualquier fallo cruzado.
    - Requisitos: todos los Must relacionados con privacidad, roles, inferencia, historial y catálogo
    - Dependencias: 3.6, 3.9, 3.11, 3.13, 3.15, 3.19, 3.22, 3.24, 4.4, 4.8, 4.10, 4.14, 4.16, 7.8, 8.2, 8.7, 8.9, 8.11, 8.13
    - Criterio de finalización: `pytest backend/tests -k "property"` pasa en verde para las 18 propiedades.
    - [MUST]

  - [ ] 9.3 Pruebas de ejemplo de los Escenarios de oro C, E y G
    - Escribir pruebas pytest a nivel de servicio y API que reproduzcan exactamente los Escenarios C (rechazo de inferencia), E (acceso denegado uniforme) y G (recálculo de confianza), usando los datos sembrados de Daniel, Mentor 2/Lucía y Pablo.
    - Requisitos: REQ-06, REQ-07, REQ-20, REQ-23; Escenarios C, E, G
    - Dependencias: 4.19, 3.25, 2.14
    - Criterio de finalización: `pytest backend/tests/test_scenarios.py` pasa en verde con los 3 escenarios.
    - [MUST]

  - [ ] 9.4 Consolidación de pruebas de humo del seed en un único comando
    - Agrupar las 5 comprobaciones de 2.13 en un único script/target (`make test-seed` o `pytest -m seed_smoke`) ejecutable de forma aislada.
    - Requisitos: REQ-29, RN-22, RN-23
    - Dependencias: 2.13
    - Criterio de finalización: ejecutar ese único comando corre las 5 comprobaciones y pasa en verde.
    - [MUST]

  - [ ] 9.5 Checkpoint final P0
    - Ensure all tests pass, ask the user if questions arise. Ejecutar `pytest` completo del backend y confirmar 0 fallos.
    - [MUST]

- [ ] 10. Documentación y demo

  - [ ] 10.1 README de arranque y variables de entorno
    - Escribir README raíz con instrucciones de arranque backend (entorno virtual, `uvicorn`) y frontend (`npm`, Vite — indicando que `npm run dev` debe ejecutarse manualmente), y `.env.example` con `DATABASE_URL`, `JWT_SECRET`, `DEMO_MODE`, `GRAPH_BACKEND=sqlite`, `VITE_API_URL`.
    - Requisitos: documentación de soporte
    - Dependencias: 9.5
    - Criterio de finalización: seguir el README desde cero (BD nueva) permite llegar al recorrido del checkpoint 6.9.
    - [MUST]

  - [ ] 10.2 Guion de demo de los Escenarios A-G
    - Escribir en `docs/` un guion paso a paso que recorre los Escenarios A-G con las personas sintéticas correspondientes (rutas a visitar, acciones a realizar, resultado esperado en cada pantalla).
    - Requisitos: documentación de soporte; Escenarios A-G
    - Dependencias: 7.19, 8.15
    - Criterio de finalización: el documento cubre los 7 escenarios, cada uno con persona(s), pasos y resultado esperado.
    - [MUST]

  - [ ] 10.3 Documentación del modo sin Neo4j
    - Documentar en el README/docs que `GRAPH_BACKEND=sqlite` es el modo por defecto y suficiente para todo el MVP, y cómo (en el futuro) activar `GRAPH_BACKEND=neo4j` con el `docker-compose` opcional del bloque 11.
    - Requisitos: documentación de soporte
    - Dependencias: 6.1
    - Criterio de finalización: el README indica explícitamente "no es necesario instalar Neo4j para esta demo".
    - [MUST]

  - [ ] 10.4 Documentación de fuentes, Anexo A y riesgos heredados
    - Documentar en `docs/` las fuentes F1-F4, un resumen del Anexo A, y los riesgos/preguntas abiertas de design.md relevantes (COMP1 pendiente, atribución de 3º curso por maquetación, 8822/8825 con revisión manual, guías docentes de 3º/4º/optativas no disponibles).
    - Requisitos: REQ-29, RN-22; preguntas abiertas de design.md
    - Dependencias: 2.14
    - Criterio de finalización: el documento enlaza las 4 fuentes y lista explícitamente los 4 riesgos mencionados.
    - [MUST]

  - [ ] 10.5 Checkpoint final - Ensure all tests pass
    - Ensure all tests pass, ask the user if questions arise. Seguir manualmente el guion de 10.2 completo (los 7 escenarios) y confirmar que cada resultado esperado se cumple.
    - [MUST]

## Mejoras opcionales / evolución futura

Ninguna de estas tareas es necesaria para el MVP. El MVP (bloques 1-10) debe funcionar completo con `GRAPH_BACKEND=sqlite` sin ninguna tarea de esta sección.

- [ ] 11. Mejoras opcionales y evolución futura

  - [ ] 11.1 Implementar Neo4jGraphProvider y GraphProjector
    - Implementar `Neo4jGraphProvider` y `GraphProjector.project(student_id)` (borra y recrea el subgrafo del estudiante en una transacción, sube `version_proyectada`), según el modelo de nodos/relaciones de design.md.
    - Requisitos: REQ-15, REQ-30 (evolución, fuera del MVP)
    - Dependencias: 6.1
    - Criterio de finalización: con `GRAPH_BACKEND=neo4j` y Neo4j disponible, `GET /me/map` de un estudiante de prueba devuelve el mismo conjunto de nodos/aristas que `SqliteGraphProvider`.
    - [OPCIONAL][POST-MVP]

  - [ ] 11.2 docker-compose.neo4j.yml y comando rebuild-graph
    - Crear `docker-compose.neo4j.yml` opcional y un comando de administración `rebuild-graph` que reconstruye todo el grafo (nodos globales con `MERGE`, subgrafos por estudiante).
    - Requisitos: evolución futura
    - Dependencias: 11.1
    - Criterio de finalización: `docker compose -f docker-compose.neo4j.yml up` levanta Neo4j y `rebuild-graph` termina sin error.
    - [OPCIONAL][POST-MVP]

  - [ ] 11.3 Fallback automático a SqliteGraphProvider
    - Implementar que `GraphProvider.get_map` degrade a `SqliteGraphProvider` si Neo4j no responde o `version_proyectada != graph_version`, con indicador `meta.backend` solo en modo desarrollo.
    - Requisitos: evolución futura
    - Dependencias: 11.1
    - Criterio de finalización: apagar Neo4j y repetir `GET /me/map` sigue devolviendo `200` con `meta.backend='sqlite'`.
    - [OPCIONAL][POST-MVP]

  - [ ] 11.4 Pruebas de contrato del grafo entre backends (completar Property 21)
    - Completar la Property 21 ejecutando el mismo conjunto de casos contra `SqliteGraphProvider` y `Neo4jGraphProvider` (`pytest.mark.skipif` si Neo4j no está disponible), incluido el escenario de caída simulada.
    - Requisitos: REQ-15, REQ-30 (P1 de la Testing Strategy)
    - Dependencias: 11.1, 11.3, 6.2
    - Criterio de finalización: con Neo4j disponible, la prueba de contrato pasa comparando ambos backends.
    - [OPCIONAL][POST-MVP]

  - [ ] 11.5 Ampliar el catálogo de necesidades funcionales
    - Añadir más códigos a `catalogo_necesidad` más allá de los 4 iniciales, manteniendo el catálogo cerrado y sin texto libre.
    - Requisitos: REQ-13 (ampliación, no exigida por el MVP)
    - Dependencias: 1.10
    - Criterio de finalización: el catálogo tiene más de 4 códigos y todos siguen validándose por el mismo `CHECK`/FK.
    - [OPCIONAL]

  - [ ] 11.6 Pruebas P1 adicionales
    - Añadir pruebas de contrato de API más exhaustivas, casos límite adicionales de historial de 24 versiones, y más combinaciones de filtros de catálogo, según la prioridad P1 de la Testing Strategy.
    - Requisitos: P1 de la Testing Strategy de design.md
    - Dependencias: 9.5
    - Criterio de finalización: la nueva suite P1 pasa en verde y queda documentada como opcional en el README.
    - [OPCIONAL]

  - [ ] 11.7 Pruebas P2: Vitest/RTL y Playwright
    - Escribir pruebas de frontend (Vitest + React Testing Library) para `DataPurposeCard`, estados vacíos, leyenda y panel de detalle, y pruebas e2e (Playwright) por cada Escenario A-G.
    - Requisitos: P2 de la Testing Strategy de design.md
    - Dependencias: 10.5
    - Criterio de finalización: `npm run test` (Vitest) y la suite Playwright pasan en verde.
    - [OPCIONAL]

  - [ ] 11.8 Localizar guías docentes de 3º/4º curso y optativas
    - Investigar y, si se encuentran, cargar guías docentes adicionales para documentar relaciones asignatura-resultado de 3º curso, 4º curso y optativas (ver preguntas abiertas 2 y 4 de design.md).
    - Requisitos: REQ-29, REQ-30, RN-25 (ampliación)
    - Dependencias: 2.3
    - Criterio de finalización: cada nueva relación cargada tiene `fuente_catalogo.tipo='guia_docente'` de esa asignatura y `metodo_vinculo` registrado.
    - [OPCIONAL]

  - [ ] 11.9 Verificación manual de COMP1 y de 8822/8825
    - Revisar manualmente el PDF F2 para localizar COMP1 y las frases de 8822/8825 marcadas `revision_manual=1` (ver preguntas abiertas 1 y 5 de design.md).
    - Requisitos: RN-22 (verificación, no bloqueante para el MVP)
    - Dependencias: 2.2, 2.3
    - Criterio de finalización: COMP1 pasa a `verificado` con texto, o se documenta formalmente que sigue sin localizarse; 8822/8825 quedan con `revision_manual=0` tras la revisión.
    - [OPCIONAL]

  - [ ] 11.10 Refinamientos visuales no esenciales
    - Implementar modo oscuro del mapa, animaciones adicionales en transiciones de confirmación/rechazo, e iconografía extendida.
    - Requisitos: directrices visuales de design.md (no esenciales)
    - Dependencias: 6.9
    - Criterio de finalización: el modo oscuro se activa con un interruptor y no rompe la leyenda ni el contraste AA.
    - [OPCIONAL]

  - [ ] 11.11 Evolución: almacenamiento externo de evidencias
    - Sustituir `archivo_ref` local por almacenamiento de evidencias en un servicio de objetos externo (a decidir; AWS queda explícitamente fuera de alcance según requirements.md).
    - Requisitos: evolución futura (Out of Scope de requirements.md)
    - Dependencias: 3.16
    - Criterio de finalización: diseño documentado en `docs/` de la migración, sin implementación obligatoria en este MVP.
    - [OPCIONAL]

  - [ ] 11.12 Otros grados UFV y Sistemas 02-04
    - Documentar cómo extender el catálogo a otros grados y cómo los Sistemas 02 (recomendador), 03 (itinerarios) y 04 (chatbot) consumirían los datos estructurados de disponibilidad/preferencias/necesidades sin que el Sistema 01 genere recomendaciones.
    - Requisitos: evolución futura (Out of Scope de requirements.md)
    - Dependencias: ninguna
    - Criterio de finalización: nota de diseño en `docs/` describiendo la extensión, sin implementación en este MVP.
    - [OPCIONAL]

## Notes

- Las tareas marcadas con `*` (principalmente pruebas de propiedades) pueden posponerse durante una primera pasada de implementación para avanzar más rápido hacia el recorrido end-to-end, pero deben completarse antes de dar el MVP por finalizado: el bloque 9 (Pruebas esenciales P0, tareas 9.1-9.5) es el punto de cierre obligatorio que exige que todas las propiedades P0 marcadas `*` en los bloques 1, 3, 4, 7 y 8 estén en verde antes del checkpoint final 9.5. Las tareas sin `*` dentro de los bloques 1-10 son necesarias para el MVP independientemente del orden en que se ejecuten.
- Cada tarea referencia requisitos concretos (REQ-xx con AC cuando aplica, RN-xx) para trazabilidad.
- Los checkpoints marcan puntos de validación; ante cualquier duda al llegar a uno, preguntar al usuario antes de continuar.
- El bloque 5 (frontend base) depende en la práctica solo de 1.3 y de la autenticación demo (3.2), por lo que en el grafo de dependencias sus tareas (5.1-5.5) aparecen entrelazadas con las olas de los bloques 2 y 3, no después del bloque 4; esto no cambia el orden narrativo de los bloques, solo el paralelismo real disponible. Esto permite desarrollar la base del frontend (JavaScript, React + Vite + Tailwind) en paralelo con el backend desde las primeras oleadas, sin esperar a que termine el bloque 4 (motor de inferencia).
- Neo4j, sus pruebas de contrato completas (comparando ambos backends) y los refinamientos visuales/ampliaciones de catálogo quedan en el bloque 11, explícitamente fuera del MVP.
- Las propiedades de corrección 1-21 de design.md están todas cubiertas por tareas `*` salvo la Property 21, cuyo alcance se reduce en el MVP a `SqliteGraphProvider` (tarea 6.2*) y se completa con ambos backends en la tarea opcional 11.4.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3"] },
    { "id": 2, "tasks": ["1.4"] },
    { "id": 3, "tasks": ["1.5"] },
    { "id": 4, "tasks": ["1.6", "1.10", "1.11"] },
    { "id": 5, "tasks": ["1.7"] },
    { "id": 6, "tasks": ["1.8"] },
    { "id": 7, "tasks": ["1.9"] },
    { "id": 8, "tasks": ["1.12"] },
    { "id": 9, "tasks": ["2.1", "5.1"] },
    { "id": 10, "tasks": ["2.2", "5.2", "5.5"] },
    { "id": 11, "tasks": ["2.3", "2.4", "2.5"] },
    { "id": 12, "tasks": ["2.6"] },
    { "id": 13, "tasks": ["2.7"] },
    { "id": 14, "tasks": ["2.8", "2.9"] },
    { "id": 15, "tasks": ["2.10", "2.11", "2.12"] },
    { "id": 16, "tasks": ["2.13"] },
    { "id": 17, "tasks": ["3.1", "3.7"] },
    { "id": 18, "tasks": ["3.2", "3.4"] },
    { "id": 19, "tasks": ["3.3", "3.8", "3.12", "5.3"] },
    { "id": 20, "tasks": ["3.5", "3.9", "3.13"] },
    { "id": 21, "tasks": ["3.6", "3.10", "3.14", "5.4"] },
    { "id": 22, "tasks": ["3.11", "3.15"] },
    { "id": 23, "tasks": ["3.16", "3.17", "3.18"] },
    { "id": 24, "tasks": ["3.19", "3.20"] },
    { "id": 25, "tasks": ["3.21"] },
    { "id": 26, "tasks": ["3.22", "3.23"] },
    { "id": 27, "tasks": ["3.24"] },
    { "id": 28, "tasks": ["4.1"] },
    { "id": 29, "tasks": ["4.2"] },
    { "id": 30, "tasks": ["4.3"] },
    { "id": 31, "tasks": ["4.4", "4.5"] },
    { "id": 32, "tasks": ["4.6"] },
    { "id": 33, "tasks": ["4.7"] },
    { "id": 34, "tasks": ["4.8", "4.9"] },
    { "id": 35, "tasks": ["4.10", "4.11"] },
    { "id": 36, "tasks": ["4.12"] },
    { "id": 37, "tasks": ["4.13", "4.17"] },
    { "id": 38, "tasks": ["4.14", "4.15", "4.18"] },
    { "id": 39, "tasks": ["4.16"] },
    { "id": 40, "tasks": ["6.1"] },
    { "id": 41, "tasks": ["6.2"] },
    { "id": 42, "tasks": ["6.3"] },
    { "id": 43, "tasks": ["6.4"] },
    { "id": 44, "tasks": ["6.5"] },
    { "id": 45, "tasks": ["6.6"] },
    { "id": 46, "tasks": ["6.7"] },
    { "id": 47, "tasks": ["6.8"] },
    { "id": 48, "tasks": ["7.1", "7.4", "7.12", "7.14", "7.18"] },
    { "id": 49, "tasks": ["7.2", "7.5", "7.6", "7.7", "7.15", "7.16"] },
    { "id": 50, "tasks": ["7.3", "7.8", "7.9", "7.13", "7.17"] },
    { "id": 51, "tasks": ["7.10"] },
    { "id": 52, "tasks": ["7.11"] },
    { "id": 53, "tasks": ["8.1", "8.12"] },
    { "id": 54, "tasks": ["8.2", "8.13", "8.6"] },
    { "id": 55, "tasks": ["8.3", "8.7", "8.8"] },
    { "id": 56, "tasks": ["8.4", "8.9", "8.10"] },
    { "id": 57, "tasks": ["8.5", "8.11", "8.14"] },
    { "id": 58, "tasks": ["9.1", "9.3", "9.4"] },
    { "id": 59, "tasks": ["9.2"] },
    { "id": 60, "tasks": ["10.1", "10.2", "10.3", "10.4"] },
    { "id": 61, "tasks": ["11.1", "11.5", "11.6", "11.7", "11.8", "11.9", "11.10", "11.11", "11.12"] },
    { "id": 62, "tasks": ["11.2", "11.3"] },
    { "id": 63, "tasks": ["11.4"] }
  ]
}
```

## Trazabilidad de requisitos Must → tareas

Todos los REQ-xx con `Priority: Must` en requirements.md tienen al menos una tarea asociada. REQ-16 y REQ-30 son `Priority: Should` y se marcan `[SHOULD]` en sus tareas (7.3, 7.12, 7.13, 4.18); se incluyen igualmente en la tabla por completitud.

| REQ | Prioridad | Tareas |
|---|---|---|
| REQ-01 | Must | 3.2, 3.3, 3.23, 3.24*, 5.3, 5.4 |
| REQ-02 | Must | 2.8, 2.9, 3.12, 3.13*, 7.2 |
| REQ-03 | Must | 3.16, 7.5 |
| REQ-04 | Must | 3.17 |
| REQ-05 | Must | 3.18, 3.19* |
| REQ-06 | Must | 4.1-4.9, 4.12, 4.13, 4.14*, 6.6 |
| REQ-07 | Must | 4.9, 4.11, 4.13, 4.14*, 6.6 |
| REQ-08 | Must | 3.16, 7.5, 8.8, 8.9*, 8.10, 8.11*, 8.12, 8.13* |
| REQ-09 | Must | 7.4, 7.6 |
| REQ-10 | Must | 7.4, 7.6 |
| REQ-11 | Must | 2.8, 7.7, 7.9, 7.10 |
| REQ-12 | Must | 7.7, 7.9 |
| REQ-13 | Must | 2.12, 7.5, 7.6, 7.7, 7.9, 7.8* |
| REQ-14 | Must | 2.10, 8.6, 8.7*, 8.10, 8.11*, 7.12 |
| REQ-15 | Must | 6.1-6.8 |
| REQ-16 | Should | 7.12, 7.13 |
| REQ-17 | Must | 3.14, 3.15*, 7.12, 7.13 |
| REQ-18 | Must | 7.9, 8.10, 8.11*, 8.14 |
| REQ-19 | Must | 3.20, 3.21, 3.22*, 8.3, 8.4, 8.5 |
| REQ-20 | Must | 3.3, 3.5, 3.6*, 3.21, 7.14, 7.18, 8.5 |
| REQ-21 | Must | 3.20, 3.21, 3.22*, 7.15, 8.3 |
| REQ-22 | Must | 4.15, 4.16*, 7.16, 7.17* |
| REQ-23 | Must | 3.3, 3.5, 3.6*, 3.23, 3.24*, 7.14, 7.18 |
| REQ-24 | Must | 4.4*, 6.7, 7.7 |
| REQ-25 | Must | 4.17, 7.8* |
| REQ-26 | Must | 7.10, 7.11* |
| REQ-27 | Must | 8.1, 8.2*, 8.3, 8.4 |
| REQ-28 | Must | 7.1 |
| REQ-29 | Must | 2.1-2.4, 3.8, 3.9*, 3.10, 3.11* |
| REQ-30 | Should | 2.3, 3.10, 3.11*, 4.18, 6.1, 6.5, 7.3 |

**Cobertura:** no se ha detectado ningún REQ-xx con `Priority: Must` sin tarea asociada.

## Riesgos y supuestos heredados de design.md que afectan a la secuencia

- **Acceso a los PDF F1-F3 para el verificador automático (tarea 2.1):** el verificador reconstruye el inventario extrayendo texto de las URLs oficiales de la UFV. Si el entorno de ejecución no tiene acceso de red en el momento de correr el seed, la tarea 2.1 no podrá completarse en modo "descarga en vivo"; su criterio de finalización contempla un modo alternativo de comparación contra copias locales de los PDF en `docs/fuentes/`. Esto puede retrasar 2.1 y, por dependencia directa, 2.2-2.6 y todo el bloque 2. La construcción del verificador (2.1) se valida contra fixtures propias y ya no depende de que los seeds 2.2-2.4 existan; la comparación final contra los datos realmente cargados ocurre en la tarea 2.6, por lo que no existe dependencia circular entre 2.1 y 2.2-2.4.
- **Relaciones documentadas limitadas a 1º y 2º curso (tarea 2.3, 3.10, Property 19):** no existen guías docentes verificadas para 3º, 4º curso y optativas; cualquier intento de ampliar la cobertura de `Relación_Documentada` más allá del Anexo A.3 depende de localizar esas guías (tarea opcional 11.8) y no debe bloquear el MVP.
- **Atribución del 3º curso por maquetación del plan (`curso_atribucion='maquetacion_plan'`):** afecta a la tarea 2.2; no hay guía docente que lo confirme, por lo que el dato queda correcto pero con esa marca, tal como especifica design.md.
- **COMP1 no localizado y revisión manual de 8822/8825:** la tarea 2.2 debe cargar COMP1 como `pendiente_de_verificar`, y la tarea 2.3 debe marcar `revision_manual=1` en las relaciones de 8822 y 8825. La verificación manual definitiva es la tarea opcional 11.9 y no bloquea el MVP.
- **Borrado no absoluto (RN-26):** las tareas 8.10 y 8.14 implementan solo mitigaciones de mejor esfuerzo (secure_delete, wal_checkpoint, VACUUM); ninguna tarea del plan puede garantizar la ausencia de restos en copias de seguridad o ficheros exportados, y así debe quedar documentado (tarea 10.4).
- **Neo4j como dependencia opcional:** cualquier tarea del bloque 11 relacionada con Neo4j (11.1-11.4) requiere Java/Docker disponibles en la máquina de ejecución; su ausencia no afecta al MVP porque 6.1 y 6.2* ya cubren el contrato del grafo solo con `SqliteGraphProvider`.
- **Extracción de PDF con herramienta propia (no oficial):** el método de 2.1 no es una fuente oficial en sí misma; design.md recomienda contrastar una muestra manualmente, lo cual se traduce en la tarea opcional 11.9.

## Estado tras el Bloque 3 (pendientes e incidencias)

Última actualización: cierre del Bloque 3 (tareas 3.1 a 3.25 completadas; 500 pruebas del backend en verde).

### Pendiente (siguiente trabajo)
- **Bloque 4 (motor de inferencias):** completado (ver "Estado tras el Bloque 4" al final).
- **Bloque 5 en adelante:** mapa (`/me/map`, `/mentor/students/{id}/map`), pantallas del frontend, privacidad avanzada, historial, documentación y Neo4j opcional. Sin empezar.
- **Frontend:** solo existe el entorno Vite + React + Tailwind y una pantalla de bienvenida. Para ver lo hecho hasta ahora, usar `/docs` de la API o `docs/demo_bloque3.html` (se regenera con `tools/demo_bloque3.py`).
- **Rutas del diseño aún no implementadas en backend (bloques posteriores):** `/me/interests`, `/me/goals`, `/me/availability`, `/me/learning-preferences`, `/me/functional-needs`, `/me/data-purposes`, `/me/visibility`, `/me/mentor-access-log`, `/me/history`, `/me/timeline`, `/me/provenance`, `/me/map`, `/mentor/students/{id}/strengths|map|context`.

### Incidencias y decisiones a revisar
1. **Valores de `nivel` (Nivel_Dominio):** los requisitos no los fijan. El prototipo usa `basico`, `intermedio` y `avanzado` (`app/schemas/profile.py`). Confirmar o cambiar.
2. **Origen de las competencias acreditadas:** el enum de `DataItemMeta.origen` no tiene valor para acreditaciones. Se muestran como `origen='declarado'` con `estado='acreditada'`. Valorar añadir un valor propio al diseño.
3. **Resultados propios de asignatura:** ninguna fila de `relacion_asignatura_resultado` los referencia (el seed 2.3 los carga aparte). `GET /catalog/learning-outcomes` los devuelve en `resultados_propios`, separados de las relaciones.
4. **Borrado de experiencias o evidencias:** se retiran las evidencias sustentantes y las inferidas que quedan sin soporte. El recálculo de score y explicación del resto corresponde al motor (4.9, 4.12).
5. **Temas de experiencia:** se validan contra los temas de las reglas de inferencia activas (lista cerrada). Un tema sin regla se rechaza con 422.
6. **`httpx==0.28.1`** añadido a `requirements.txt` (lo necesita `TestClient`).
7. **Fecha de última actualización del mentor:** se calcula solo con datos visibles para el mentor, para no revelar actividad en categorías no compartidas.
8. **`tasks.meta.json`:** archivo de Kiro sin versionar a propósito.
9. **`origin/main`** se movió a un commit del Bloque 3 sin que se hiciera `push` desde esta sesión (posible sincronización del IDE). Comprobar el estado del remoto.
10. **Pruebas lentas:** las pruebas de propiedades (100 iteraciones cada una) hacen que la suite completa tarde unos 3,5 minutos. Valorar marcarlas para ejecutarlas por separado.
11. **Consola de Windows:** los textos con tildes pueden verse como caracteres raros en PowerShell; es solo la consola, los datos son UTF-8 correctos.

## Estado tras el Bloque 4 (motor de inferencias)

Tareas 4.1 a 4.19 completadas. Motor puro en `backend/app/inference/engine.py`; persistencia y acciones del estudiante en `backend/app/services/inference_service.py`.

### Decisiones tomadas donde los documentos no precisan (revisar)
1. **Reglas `evidencia_experiencia` (R-WEB-02, R-PROY-02):** no suman puntos aparte, tal como indica la tabla de puntuación de design.md. Un certificado de participación solo verifica la experiencia (1 punto pasa a 2). Las reglas se cargan y validan, pero su efecto está en la verificación.
2. **`nuevas_evidencias`:** se marca solo con evidencia **nueva o mejorada** (p. ej. una experiencia que pasa a verificada). Quitar una evidencia recalcula puntos y confianza pero no activa la marca. Confirmar o rechazar también la limpia, y `mark-reviewed` la limpia sin cambiar el estado (idempotente).
3. **Qué cuenta como "verificada" en la explicación:** experiencias verificadas y asignaturas aprobadas (el expediente es el soporte documental). No hay reglas de asignatura sembradas, así que hoy solo cuentan experiencias.
4. **Conflicto (RN-20):** hay conflicto cuando ambos niveles existen y son **distintos**. Los niveles no tienen orden ni equivalencias. Si el estudiante cambia su nivel declarado y sigue siendo incompatible, un conflicto ya revisado vuelve a `pendiente`. Si deja de ser incompatible, el registro se elimina.
5. **Rechazadas:** se congela la decisión mientras no llegue evidencia nueva o mejorada de al menos 2 puntos. Si su evidencia desaparece por completo, se elimina la inferencia. *(Redacción original corregida en el cierre correctivo: ni "se congela el contenido" ni "se eliminan sus eventos"; ver abajo.)*
6. **Explicación:** la frase de cada evidencia se genera con una heurística determinista de artículos ("un proyecto web personal", "mi sitio web"). Puede fallar en géneros poco habituales; no afecta a puntos ni a la confianza. La explicación sembrada de Daniel (redactada a mano) se reemplaza por la generada en su primer recálculo.
7. **Autoevaluación (4.18):** el identificador `ra_id` se interpreta según `?ambito=global|asignatura` (por defecto `global`). El resultado debe estar relacionado con la asignatura de la matrícula (relación del catálogo o resultado propio de su guía). Se permite en cualquier estado de matrícula.
8. **Mark-reviewed y confirmar sobre inferidas no pendientes:** confirmar o rechazar solo es posible desde `pendiente` (409 en otro caso); `mark-reviewed` funciona en cualquier estado.

### Pendiente o diferido
- **Mapa activo (REQ-15):** el filtrado de rechazadas del mapa se verificará en el Bloque 6; en el Bloque 4 se comprueba el contrato que lo alimenta (fortalezas del mentor y estado en la API del estudiante).
- **Conflictos hacia el mentor:** REQ-22 AC4 (mostrar el conflicto al mentor) corresponde a 7.16 y no se ha expuesto todavía; hoy el mentor no ve declaradas ni conflictos.
- **Asignaturas como evidencia:** el motor las soporta con reglas `asignatura_codigo`, pero no hay reglas sembradas para ellas (no se han inventado relaciones académicas).
- **Pruebas lentas:** la suite completa (633 pruebas) tarda unos 3 minutos por las pruebas de propiedades de flujo completo (cada ejemplo restaura la base).

### Cierre correctivo del Bloque 4

Revisión posterior al checkpoint 4.19. No se ha cambiado la numeración de tareas ni `requirements.md`. Cambios y decisiones aprobadas:

- **A. Trazabilidad mínima (migración 008).** `inferencia_evento.competencia_estudiante_id` pasa a ser nullable con `ON DELETE SET NULL`. Los eventos existentes se conservan con su id. Al eliminar una inferencia solo sobreviven `id`, `accion`, `fecha` y `usuario_id` del evento, sin referencia a la competencia ni copia de evidencias, explicación o puntuación. No se reconstruyen eventos eliminados antes de la migración. No hay endpoints que los expongan. Probada sobre instalación limpia, sobre base existente con eventos, con rollback ante fallo y con `PRAGMA foreign_key_check`.
- **B. Rechazadas.** Se congela la decisión, no el contenido: una rechazada que no cumple el criterio de reapertura conserva `rechazada`, `nuevas_evidencias = 0` y no genera eventos, pero sincroniza evidencias, score, confianza, explicación y versión de regla. Quitar una evidencia no reabre; una evidencia nueva o mejorada de 2 o más puntos sí. Se actualizaron los comentarios y docstrings del motor y del servicio.
- **C. Olvido.** Cuando desaparecen todas las evidencias, la inferencia (cualquiera que sea su estado) y sus evidencias se eliminan. Si luego aparecen evidencias equivalentes se genera una inferencia nueva `pendiente`, sin recuperar el rechazo o la confirmación anteriores. No hay marcas persistentes de rechazo por competencia. Documentado en `design.md`.
- **D. Metadata de Kiro.** `tasks.meta.json` deja de versionarse (`git rm --cached`) y se excluye en `.gitignore`; el fichero local se conserva y `.config.kiro` sigue versionado.

Pruebas añadidas: `test_migration_008.py`, `test_inferencias_cierre_correctivo.py` (13 regresiones) y `test_pbt_inferencias_persistidas.py` (propiedad con 100 iteraciones sobre la invariante del estado persistido, con helper `inferencia_invariantes.py`). Las regresiones y la propiedad fallan si se reintroduce el defecto (comprobado reactivando temporalmente la rama que omitía la sincronización).

Aclaraciones y decisiones pendientes:
1. **Referencia a REQ-08:** REQ-08 tiene solo cuatro criterios de aceptación (AC1-AC4). La eliminación de información opcional está en **REQ-18 AC5** (con RN-12, RN-13, RN-16, RN-26). `design.md` distingue REQ-08 AC1 (modificación de datos estables) de REQ-18 AC5 (eliminación de opcionales) y declara explícitamente la eliminación de referencias derivadas de experiencias como decisión de diseño.
2. **Re-añadir una evidencia retirada:** la referencia para reabrir es la última sincronización. Si el estudiante retira un certificado de una rechazada y lo vuelve a añadir, la evidencia cuenta como mejorada y puede reabrirla. Es coherente con "evidencia nueva posterior al rechazo"; confirmar si se desea otro criterio.
3. **Confirmadas sin evidencia:** al borrar toda su evidencia, una confirmada desaparece sin aviso (también de la vista del mentor). Valorar un aviso en la interfaz (Bloque 7).
4. **Explicaciones sembradas:** las de Daniel y de otros seeds escritos a mano se normalizan en el primer recálculo.
