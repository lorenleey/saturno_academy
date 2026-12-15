# Design Document

## Overview

Este documento define el diseño técnico del Sistema 01 de Saturno Academy UFV: **Mapa dinámico de competencias y perfil del estudiante**. Cubre REQ-01 a REQ-30 y RN-01 a RN-26 de `requirements.md`, y los escenarios A-G.

El sistema es un prototipo local con dos experiencias conectadas (Estudiante y Mentor) sobre un mismo backend. Su idea central es representar qué sabe el estudiante, qué ha demostrado, qué quiere conseguir y en qué condiciones puede aprender, sin fabricar datos ni diagnosticar.

### Principios de diseño

1. **Privacidad por diseño.** Toda restricción de visibilidad se aplica en el servidor. El frontend nunca decide qué puede ver un mentor. Los datos opcionales son opt-in para el mentor (visibilidad desactivada por defecto) y eliminables sin rastro del contenido.
2. **No fabricar datos.** Si no hay evidencia, el sistema muestra ausencia de información. Todo dato lleva origen (`catalogo_oficial`, `expediente_sintetico`, `declarado`, `autoevaluado`, `inferido`) y, cuando procede, estado de verificación.
3. **Inferencia explicable.** Reglas declarativas y deterministas. Cada inferencia es una propuesta con explicación, confianza y evidencias, que el estudiante confirma o rechaza.
4. **Separación de roles.** Solo existen `estudiante` y `mentor`. El mentor solo accede a estudiantes con asignación activa y a categorías autorizadas.
5. **Simplicidad primero.** Una única fuente de verdad (SQLite). Todo lo demás (grafo en Neo4j) es derivado y opcional.
6. **Honestidad del catálogo.** El catálogo UFV real y el expediente sintético viven separados y marcados. Los campos no verificados se marcan como tales y nunca se completan por analogía.

### Estado verificado de las fuentes del catálogo

El catálogo se basa exclusivamente en cuatro fuentes públicas oficiales (detalle y URLs en el **Anexo A**):

- **F1, Plan de estudios UFV 2025-2026** (grupo GIA3): código, asignatura, ECTS, tipología, cuatrimestre e idioma de 1º a 3º curso. No incluye 4º curso.
- **F2, Resultados de aprendizaje del grado** (marzo de 2023): resultados globales CONT1-CONT9, HAB1-HAB9 y COMP2-COMP8. **COMP1 no se ha localizado** y consta `pendiente_de_verificar`.
- **F3, Guías docentes** (`https://notas.ufv.es/documentos/gd/{codigo}_p.pdf`): disponibles para 1º y 2º curso, no para 3º. Confirman el curso de 1º y 2º, y permiten documentar la relación asignatura-resultado global por coincidencia literal de texto (la guía no imprime los códigos).
- **F4, Páginas oficiales del grado:** nombres de asignaturas (incluidas 4º curso y optativas), 240 ECTS, 4 años, presencial y castellano.

Situación real, que sustituye a la hipótesis anterior de "catálogo sin verificar":

- **Verificado:** 34 asignaturas de 1º a 3º curso (180 ECTS) con código, cuatrimestre, ECTS, tipología e idioma. El contraste de F1 con F3 en las 23 asignaturas de 1º y 2º curso coincide en ECTS, tipología, curso y semestre. El 3º curso se atribuye por la maquetación del plan (`curso_atribucion='maquetacion_plan'`), sin confirmación por guía.
- **Verificado:** 25 resultados de aprendizaje globales y 23 asignaturas con relaciones `documentada` (A.3).
- **Pendiente de verificar:** código, curso, ECTS y tipología del 4º curso y de las optativas (solo constan por nombre en F4); COMP1; y las relaciones de 3º, 4º y optativas, por falta de guía docente.
- **Método y garantía:** los datos se obtuvieron extrayendo el texto de los PDF con un extractor propio de la biblioteca estándar de Python. El seed debe incluir una comprobación automática que reconstruya y compare estos datos contra las fuentes antes de darlos por buenos.

Decisiones:

- El esquema mantiene estados de verificación por campo (`verificado` / `pendiente_de_verificar`), pero solo los campos realmente pendientes los usan. Nada se completa por analogía con otros grados presentes en F1.
- **Dos conceptos separados:** los *resultados de aprendizaje oficiales* (`resultado_aprendizaje`, `resultado_asignatura`) y la *taxonomía del prototipo* (`competencia`, `ambito='prototipo'`, unas 12-15 competencias complementarias). La taxonomía se rotula siempre "no oficial" y no se presenta como resultados oficiales. Toda relación de asignaturas o evidencias con la taxonomía es `inferida`.
- Una relación asignatura-resultado es `documentada` solo si procede de la guía docente de esa asignatura (con método de vínculo `texto_identico`); en caso contrario es `inferida`. Hoy solo existen documentadas para 1º y 2º curso.
- **Riesgo residual:** la demo de RN-25 se apoya en 1º y 2º curso; para 3º, 4º y optativas hay que localizar guías docentes. Ver preguntas abiertas.

### Evaluación y simplificación de arquitectura

| Tecnología | Qué aporta | Alternativa más simple | Decisión |
|---|---|---|---|
| React + Vite + Tailwind | SPA responsive, iteración rápida, buen control visual | Plantillas server-side (más limitado en interacción del mapa) | **Adoptar** |
| FastAPI + Python | API tipada, Pydantic, OpenAPI automática, TestClient | Flask (sin validación integrada) | **Adoptar** |
| SQLite | Fuente de verdad única, cero instalación, transacciones, ficheros portables | Postgres (excesivo para demo local) | **Adoptar** (con `PRAGMA foreign_keys=ON`, `secure_delete=ON`, WAL con checkpoint tras eliminaciones) |
| Neo4j | Consultas de caminos en grafo, visualización de relaciones | Construir el grafo en memoria desde SQLite | **Opcional y degradable**, complementario: proyección de lectura regenerable (ver abajo). Solo se implementa si no pone en riesgo terminar el prototipo |
| Cytoscape.js | Grafo interactivo, estilos por atributos, layouts, accesible vía API | D3 (más bajo nivel), vis-network | **Adoptar** |
| Motor de reglas propio | Determinista, explicable, testeable | scikit-learn / modelos | **Adoptar reglas**, descartar ML |
| scikit-learn | Clasificadores, similitud | Reglas | **No usar**: sin datos de entrenamiento reales, opacidad contraria a RN-05, no aporta valor |
| AWS / S3 | Almacén de evidencias | Campo `archivo_ref` local | **No usar en MVP**. Solo evolución futura para evidencias |
| Streamlit | Prototipado rápido de pantallas | React + Vite + Tailwind | **No usar**: limita la interacción del mapa y el control visual |
| Servicios de IA externos | Inferencia o generación con modelos remotos | Motor de reglas propio | **No usar**: opacidad contraria a RN-05 y envío de datos de estudiantes a terceros |
| Auth externa (OIDC) | SSO real | Token firmado con usuarios sembrados | **No usar** (fuera de alcance) |

#### Evaluación crítica de Neo4j

El volumen es pequeño: el catálogo ronda las decenas de asignaturas y cada estudiante tiene decenas de nodos. Las consultas necesarias (vecinos de un nodo, camino experiencia → evidencia → competencia → objetivo) son uniones simples en SQL, y construir el grafo en memoria con `networkx`-free código propio cuesta milisegundos. **Neo4j no aporta capacidad funcional necesaria para ningún requisito.** Lo que sí aporta es un valor demostrativo (modelo de grafo explícito, consultas Cypher de exploración) y una vía natural de evolución cuando crezcan catálogos y relaciones (otros grados, Sistemas 02-04).

Riesgos de incluirlo: dependencia de Java/Docker en la máquina del usuario, dos almacenes que pueden divergir, y mayor superficie de fallo en la demo.

**Decisión:**

- **SQLite es la única fuente de verdad** de datos, permisos, privacidad, historial y trazabilidad.
- **Neo4j es una proyección de lectura opcional y regenerable** del grafo de competencias, activable con `GRAPH_BACKEND=neo4j`. Por defecto `GRAPH_BACKEND=sqlite`.
- Existe una interfaz `GraphProvider` con dos implementaciones: `SqliteGraphProvider` (siempre disponible) y `Neo4jGraphProvider`. Si Neo4j no responde, el sistema degrada automáticamente a `SqliteGraphProvider` y lo registra en el log.
- **Ningún requisito Must, ninguna regla de privacidad, ninguna separación de roles y ninguna persistencia dependen de Neo4j.** El grafo del mentor nunca se consulta en Neo4j (ver abajo).
- **Criterio de implementación:** el backend SQLite y el `GraphProvider` por defecto se terminan primero. `Neo4jGraphProvider` y `GraphProjector` se implementan únicamente si, con el prototipo funcional, queda margen; si no, el diseño queda documentado como evolución. Sistemas 02, 03 y 04 y otros grados quedan como evolución futura.
- **Coherencia entre almacenes:** Neo4j no es nunca escrito por la API de usuario; solo lo escribe el `GraphProjector`, que reconstruye por completo el subgrafo de un estudiante (borrar subgrafo + recrear en una transacción) tras cada cambio relevante. Cada estudiante tiene un contador `graph_version` en SQLite. El nodo `Estudiante` de Neo4j guarda la versión proyectada. Si no coinciden o el proyector falla, la lectura cae a SQLite. Un comando de administración `rebuild-graph` regenera todo.

## Architecture

### Componentes

```mermaid
flowchart LR
  subgraph FE["Frontend React + Vite + Tailwind"]
    SE["Experiencia Estudiante"]
    ME["Experiencia Mentor"]
    CY["Cytoscape.js Mapa"]
  end
  subgraph BE["Backend FastAPI"]
    R["Routers v1"]
    AUTH["Autenticacion y Autorizacion"]
    PRIV["Capa de Privacidad y Filtrado"]
    S["Servicios de dominio"]
    INF["Motor de Inferencia"]
    GP["GraphProvider"]
    REPO["Repositorios"]
  end
  DB[("SQLite fuente de verdad")]
  NEO[("Neo4j opcional")]
  SE --> R
  ME --> R
  CY --- SE
  CY --- ME
  R --> AUTH --> PRIV --> S
  S --> INF
  S --> REPO --> DB
  S --> GP
  GP -->|"por defecto"| REPO
  GP -.->|"opcional"| NEO
  S -.->|"GraphProjector tras cambios"| NEO
```

### Capas del backend

- **Routers (`/api/v1`)**: validan entrada con Pydantic, resuelven el usuario actual y delegan. No contienen lógica.
- **Autenticación y autorización**: dependencia FastAPI que valida el token y expone `CurrentUser(id, rol)`. Una segunda dependencia `require_student_self` o `require_mentor_for(student_id)` aplica la matriz de permisos.
- **Capa de privacidad (`PrivacyFilter`)**: único punto que decide qué ve un mentor. Recibe el perfil completo del estudiante y la configuración de visibilidad y devuelve el `MentorView`. Es la misma función que alimenta la pantalla "Qué ve mi mentor" del estudiante.
- **Servicios**: `ProfileService`, `ExperienceService`, `CompetencyService`, `InferenceService`, `TemporalInfoService` (con historial), `VisibilityService`, `CatalogService`, `MapService`, `AuditService`.
- **Motor de inferencia**: módulo puro, sin acceso a BD, que recibe hechos y reglas y devuelve candidatos.
- **Repositorios**: acceso SQL parametrizado (sin SQL construido por concatenación).
- **GraphProvider / GraphProjector**: construyen el grafo para el mapa.

### Cómo se aplica la visibilidad del mentor

1. El router del mentor obtiene `student_id` de la ruta.
2. `require_mentor_for(student_id)` consulta `asignacion` (activa). Si no existe, devuelve una respuesta **idéntica** (mismo código de estado, cuerpo y cabeceras) a la de un estudiante inexistente, sin mensaje explicativo diferenciado, y registra el intento denegado. La comprobación se hace en el backend en cada petición, con independencia de la interfaz.
3. Los servicios cargan datos del estudiante, y **antes de serializar** se pasan por `PrivacyFilter.to_mentor_view()`. Este aplica: (a) contenido siempre visible según REQ-19 (académico, competencias acreditadas, inferidas confirmadas, objetivos); (b) exclusión de inferidas no confirmadas y rechazadas (REQ-21, REQ-22); (c) inclusión de cada una de las **cuatro categorías opcionales** (contexto_disponibilidad, preferencias_aprendizaje, necesidades_funcionales, intereses) solo si `visible_mentor = 1`; (d) exclusión de competencias declaradas como fortaleza y de las autoevaluaciones de resultados de aprendizaje.
4. Los esquemas de respuesta del mentor son **tipos distintos** de los del estudiante (`MentorProfileOut`), de forma que un campo no autorizado no puede serializarse por error.
5. El mapa del mentor se construye siempre con `SqliteGraphProvider` a partir del `MentorView` ya filtrado. Neo4j contiene datos completos del estudiante (incluidas inferidas pendientes) y por tanto **no se consulta nunca para el mentor**.

### Flujo: inferencia → confirmación / rechazo

```mermaid
sequenceDiagram
  participant E as Estudiante
  participant API as API
  participant INF as Motor de inferencia
  participant DB as SQLite
  participant GP as GraphProjector
  E->>API: Registra experiencia o evidencia
  API->>DB: Guarda dato y recalcula experiencia declarada o verificada
  API->>INF: evaluate con hechos del estudiante y reglas
  INF-->>API: Candidatos con score, explicacion y evidencias
  API->>DB: Upsert inferencias pendientes y marca nuevas evidencias
  API->>GP: Reproyectar si Neo4j activo
  E->>API: GET inferencia
  API-->>E: Explicacion, confianza y evidencias
  alt Confirma
    E->>API: POST confirmar
    API->>DB: estado confirmada y evento de trazabilidad
  else Rechaza
    E->>API: POST rechazar
    API->>DB: estado rechazada y evento de trazabilidad
    Note over API,DB: Excluida del mapa activo y de fortalezas
  end
  API->>GP: Reproyectar si Neo4j activo
```

### Flujo: acceso del mentor

```mermaid
flowchart TD
  A["Peticion de mentor sobre estudiante X"] --> B{"Token valido y rol mentor"}
  B -- "No" --> U["401 o 403 generico"]
  B -- "Si" --> C{"Asignacion activa mentor-X"}
  C -- "No" --> D["Registrar intento denegado"]
  D --> N["404 uniforme identico a estudiante inexistente"]
  C -- "Si" --> E["Cargar datos de X"]
  E --> F["PrivacyFilter: solo acreditadas, confirmadas, objetivos y categorias con visibilidad activa"]
  F --> G["Registrar acceso permitido"]
  G --> H["Responder MentorProfileOut"]
```

### Flujo: eliminación de dato opcional

```mermaid
flowchart TD
  A["Estudiante elimina dato opcional"] --> B["Transaccion SQLite"]
  B --> C["Borrar fila actual del dato"]
  C --> D["Borrar TODAS las versiones en historial_version de esa entidad"]
  D --> E["Insertar registro_eliminacion: fecha, categoria, usuario"]
  E --> F["Incrementar graph_version"]
  F --> G["Commit"]
  G --> H["Mejor esfuerzo: secure_delete, checkpoint WAL y VACUUM"]
  H --> I["Reproyectar o invalidar Neo4j si esta activo"]
  I --> J["Resultado: contenido no recuperable desde la API ni desde tablas activas"]
  J --> K["Limitacion RN-26: copias de seguridad, exportaciones y restos fisicos no garantizados"]
```

### Autenticación y roles del MVP

- **Usuarios sembrados** (todos sintéticos). La pantalla de inicio muestra un **selector de persona demo** (tarjetas con nombre ficticio, rol y escenario ilustrado).
- `POST /api/v1/auth/demo-login` recibe `user_id` y devuelve un token firmado (JWT HS256 con `sub`, `rol`, `exp` corto). Sin contraseñas, sin proveedores externos. `DEMO_MODE=true` es obligatorio para habilitar el endpoint, y la UI muestra un aviso permanente "Datos y personas ficticias".
- El rol se identifica en la dependencia antes de cargar cualquier perfil (REQ-01 AC4).
- Las asignaciones mentor-estudiante están **preconfiguradas por seed** (Out of Scope).

#### Matriz de permisos (rol × recurso × acción)

| Recurso | Estudiante (propio) | Mentor (asignado activo) | Mentor (no asignado) |
|---|---|---|---|
| Información académica oficial | Leer | Leer (resumen) | Denegado (404) |
| Datos académicos oficiales | Modificar: **nunca** | Nunca | Denegado |
| Experiencias y evidencias | Crear, leer, editar, eliminar | No (solo reflejadas en mapa filtrado) | Denegado |
| Competencias declaradas | CRUD | No (nunca se presentan como fortaleza confirmada) | Denegado |
| Autoevaluación de resultados de aprendizaje | Crear, leer, eliminar (origen `autoevaluado`) | No | Denegado |
| Competencias acreditadas | Leer | Leer | Denegado |
| Inferidas pendientes y rechazadas | Leer, confirmar, rechazar | **Nunca** | Denegado |
| Inferidas confirmadas | Leer | Leer | Denegado |
| Intereses | CRUD | Leer si visibilidad activa (cuarta categoría opcional) | Denegado |
| Objetivos | CRUD | Leer | Denegado |
| Disponibilidad / contexto | CRUD | Leer si visibilidad activa | Denegado |
| Preferencias de aprendizaje | CRUD | Leer si visibilidad activa | Denegado |
| Necesidades funcionales | CRUD | Leer si visibilidad activa | Denegado |
| Configuración de visibilidad | Leer, modificar | Nunca | Denegado |
| Vista "Qué ve mi mentor" | Leer | N/A | N/A |
| Historial / evolución | Leer | No | Denegado |
| Log de accesos del mentor | Leer los propios accesos (transparencia) | No | No |
| Catálogo académico | Leer | Leer | Leer |

Reglas adicionales:

- Una asignación desactivada (`activa = 0`) revoca el acceso en la siguiente petición porque la comprobación consulta la BD cada vez (sin caché de permisos), cumpliendo REQ-23 AC4.
- Las rutas de mentor no aceptan `student_id` fuera de sus asignaciones: la búsqueda (`GET /mentor/students`) devuelve solo asignados.
- Un estudiante nunca puede invocar rutas de mentor y viceversa (403 genérico por rol).
- La autorización (rol y asignación) se verifica en el backend en cada petición; la interfaz solo refleja el resultado. Los intentos denegados se registran sin filtrar la existencia del perfil.

## Components and Interfaces

### Motor de inferencia determinista y explicable

**Ubicación:** `backend/app/inference/`. Módulo puro (sin I/O): `evaluate(facts, rules, existing_state) -> InferenceResult`.

**Entradas (`facts`)**: matrículas aprobadas con nota; experiencias con tipo, temas y estado (declarada/verificada); evidencias con tipo (de experiencia / de competencia / académica). **No recibe** necesidades funcionales, disponibilidad, preferencias ni intereses (RN-11, RN-15, REQ-25).

**Reglas declarativas** (tabla `regla_inferencia`, versionada, cargada desde YAML de seed):

| Campo | Significado |
|---|---|
| `id`, `version` | Identificador de la regla y su versión |
| `fuente_tipo` | `asignatura`, `experiencia`, `evidencia_experiencia` |
| `criterio` | Condición declarativa: asignatura X aprobada; experiencia con tema T; etc. |
| `competencia_id` | Competencia candidata (de la taxonomía del prototipo) |
| `peso` | Entero ≥ 1, aportación base |

**Puntuación por evidencia sustentante** (cada evidencia cuenta una sola vez por competencia):

| Evidencia sustentante | Puntos |
|---|---|
| Asignatura aprobada vinculada por regla, nota ≥ 7 | 2 |
| Asignatura aprobada vinculada por regla, nota < 7 | 1 |
| Experiencia **verificada** con tema relacionado | 2 |
| Experiencia **declarada** con tema relacionado | 1 |
| Certificado de participación (evidencia de experiencia) que verifica la experiencia relacionada | La experiencia pasa de declarada a verificada (2 puntos en lugar de 1); no se suma aparte. Puede subir el Grado_Confianza, pero no acredita |

Estos puntos y umbrales son **criterios del prototipo**, documentados y configurables en `regla_inferencia`; no tienen pretensión de validez psicométrica ni académica.

El peso de la regla actúa como multiplicador entero acotado (1 o 2) del punto base; la suma se acota a un máximo de 8.

**Grado_Confianza (umbrales documentados):**

| Score | Grado |
|---|---|
| ≥ 5 | alto |
| 3 a 4 | medio |
| 1 a 2 | bajo |
| 0 | No se propone inferencia |

Además, **una competencia con una única evidencia nunca supera "medio"**, y nunca se propone una inferencia sin al menos una evidencia concreta (REQ-06 AC4).

**Explicación por plantilla:** `"Inferida porque {lista de evidencias en lenguaje natural}. Confianza {grado}: {n} evidencias, de ellas {k} verificadas."` Se generan las evidencias en orden estable (por tipo y fecha). Sin lenguaje de certeza ("posible competencia", no "tiene").

**Propiedades del motor:**

- **Determinismo e idempotencia:** misma entrada y mismas reglas → misma salida; reaplicar `evaluate` sobre su propio resultado no cambia nada. Se ordena todo con claves estables.
- **Upsert, no duplicado:** clave `(estudiante, competencia, origen='inferida')`.
- **Recálculo con nuevas evidencias (Escenario G):** si el conjunto de evidencias sustentantes cambia, se actualizan score, grado y explicación, y se pone `nuevas_evidencias = 1` (marca visible en la UI "hay evidencias nuevas pendientes de revisión", sin notificaciones). El estado `confirmada` se conserva pero se vuelve a pedir revisión (el flag se limpia al revisar). Un estado `pendiente` sigue pendiente.
- **No re-proponer rechazadas (decisión):** una inferencia `rechazada` **no reaparece** salvo que se añada una evidencia nueva posterior al rechazo con al menos 2 puntos (experiencia verificada o asignatura aprobada con nota ≥ 7). En ese caso pasa a `pendiente` con `nuevas_evidencias = 1` y se conserva el evento histórico de rechazo. Justificación: respeta la decisión del estudiante (RN-06) y evita insistir con el mismo dato, pero no ignora información genuinamente nueva.
- **Significado de "congelada" (cierre correctivo del Bloque 4):** lo que se congela es la **decisión del estudiante**, no el contenido de la inferencia. Mientras una rechazada no cumpla el criterio de reapertura, el motor mantiene `estado_inferencia = 'rechazada'`, `nuevas_evidencias = 0` y no genera eventos, pero **sigue sincronizando** las evidencias sustentantes, el score, el Grado_Confianza, la explicación y la versión de regla con las evidencias actuales. Quitar una evidencia nunca reabre una rechazada; solo la reabre una evidencia **nueva o mejorada** (respecto a las evidencias registradas en la última sincronización) de al menos 2 puntos. La rechazada sigue fuera de las fortalezas del mentor y del mapa activo. Invariante: toda inferida persistida conserva al menos una evidencia sustentante válida y su contenido es coherente con las evidencias actuales.
- **Olvido al desaparecer toda la evidencia (excepción a "no re-proponer rechazadas"):** si desaparecen **todas** las evidencias sustentantes de una inferida (cualquiera que sea su estado: pendiente, confirmada o rechazada), la inferencia y sus filas de `inferencia_evidencia` se eliminan (REQ-06 AC4: no existe inferida sin evidencia). No se guarda ninguna marca persistente de rechazo por competencia ni otro mecanismo de memoria. Si más tarde el estudiante aporta evidencias equivalentes, el motor genera una inferencia **nueva** en estado `pendiente`, sin recuperar el rechazo ni la confirmación anteriores, y el estudiante puede decidir de nuevo. La regla de "no re-proponer" solo protege la decisión mientras la evidencia que la motivó siga existiendo; borrar la evidencia es una decisión explícita del estudiante que reinicia el proceso. Una confirmada que pierde toda su evidencia deja también de ser fortaleza visible para el mentor (nunca fue una acreditación).
- **Conflicto (RN-20):** el motor **no** convierte Grado_Confianza en Nivel_Dominio y no existe equivalencia alguna entre ambos. Hay conflicto solo cuando, para la misma competencia, existen afirmaciones comparables e incompatibles: una `declarada` con `nivel` y otra `acreditada` con `nivel` distinto e incompatible (por ejemplo nivel declarado frente al nivel de una acreditación). Una Competencia_Inferida, que muestra confianza y no nivel, nunca genera conflicto. Se registra en `conflicto_competencia` con `estado` (`pendiente`, `revisado_por_estudiante`), se conservan y muestran ambos datos y el sistema no resuelve el conflicto automáticamente (revisión humana).
- **Aprobar ≠ dominar (RN-24, REQ-30):** aprobar una asignatura registra la nota como Evidencia_Académica, que puede aportar puntos a una inferida `pendiente`, pero **nunca** crea una competencia `acreditada` ni `confirmada`. La confirmación por el estudiante de un resultado de aprendizaje es una **autoevaluación** (`autoevaluacion_resultado`, origen `autoevaluado`): no acredita, no confirma inferencias y no alimenta el motor.
- **Cuatro estados distintos (RN-04):** declarada; inferida pendiente; inferida confirmada por el estudiante (reconocimiento personal, no certificación); acreditada. Una competencia solo pasa a `acreditada` con una evidencia de tipo `de_competencia` que certifique realmente el dominio (certificado de aprovechamiento con evaluación, título o certificación externa verificable; en el prototipo, sintética). La evidencia de experiencia (certificado de participación) y la Evidencia_Académica jamás acreditan. No existe ninguna otra vía hacia `acreditada`.
- **Prohibiciones:** no existen reglas ni competencias sobre salud, personalidad, inteligencia o condiciones psicológicas; la taxonomía y las reglas se revisan en el seed (revisión de contenido, sin filtro de palabras clave). El motor no recibe necesidades funcionales, disponibilidad, preferencias ni intereses.
- **Sin datos suficientes (REQ-24 AC2):** si no hay evidencias, `evaluate` devuelve una lista vacía.

**Ejemplo trabajado (Escenario G):**

Estado inicial: experiencia declarada "Proyecto web personal" con tema `desarrollo_web`.

- Regla `R-WEB-01`: experiencia con tema `desarrollo_web` → `Desarrollo_Web`, peso 1.
- Evidencias: 1 experiencia declarada = 1 punto → score 1 → **bajo**. Explicación: "Inferida porque declaraste un proyecto web personal. Confianza bajo: 1 evidencia, 0 verificadas."

La estudiante añade una experiencia con certificado de participación de bootcamp (evidencia de experiencia). La experiencia pasa a **verificada** → 2 puntos. Score total 1 + 2 = 3 → **medio**. Explicación actualizada: "Inferida porque declaraste un proyecto web personal y verificaste una experiencia de bootcamp de desarrollo web. Confianza medio: 2 evidencias, 1 verificada." Se marca `nuevas_evidencias = 1`. Sigue `pendiente` y **no** se acredita, porque un certificado de participación es evidencia de experiencia. Si el estudiante la confirma, queda `confirmada` (inferida confirmada, reconocimiento personal y no certificación), nunca `acreditada`. Solo una evidencia `de_competencia` (certificado de aprovechamiento con evaluación, título o certificación externa verificable) podría acreditarla.

### Privacidad por diseño

- **Minimización:** solo se pide lo necesario; el sistema funciona con datos académicos únicamente (REQ-18 AC3). Los campos opcionales se solicitan con `catalogo_finalidad_dato` visible antes del input.
- **Necesidades funcionales (REQ-13):** catálogo cerrado `catalogo_necesidad` (`recordatorios_frecuentes`, `objetivos_pequenos`, `mayor_flexibilidad`, `seguimiento_frecuente`, ampliable por seed). El API acepta solo códigos del catálogo. **No existe campo de texto libre** para necesidades ni "otra necesidad". El sistema no solicita ni infiere diagnósticos (RN-09, RN-10, RN-11).
- **Sin filtro de palabras clave sobre texto libre:** no se implementa un módulo de términos bloqueados. Títulos de experiencias, intereses y objetivos se aceptan sin filtrar por palabras médicas (REQ-13 AC7), porque un filtro léxico generaría falsos positivos con proyectos legítimos, por ejemplo de IA aplicada a la salud, y daría falsa sensación de protección. La protección es estructural: catálogo cerrado para necesidades, ausencia de campos que pidan diagnósticos, finalidad visible antes de cada campo opcional con la indicación de que no hace falta aportar datos de salud, y visibilidad para el mentor desactivada por defecto. Limitación asumida: un estudiante puede escribir datos sensibles en un título libre; el sistema no los analiza ni los usa en inferencias (el motor no recibe intereses ni necesidades).
- **Visibilidad por categoría (REQ-27):** `visibilidad_categoria` por estudiante y categoría, con **cuatro categorías opcionales** (`contexto_disponibilidad`, `preferencias_aprendizaje`, `necesidades_funcionales`, `intereses`), todas desactivadas por defecto (`DEFAULT 0`). Cambios aplicados al instante y revocables. `/me/visibility`, `/me/mentor-view`, `/mentor/students/{id}/context` y `/mentor/students/{id}/summary` usan las mismas cuatro categorías.
- **Finalidad antes del dato (REQ-28):** cada categoría opcional tiene en `catalogo_finalidad_dato`: finalidad, obligatoriedad, uso, quién puede verlo, modificable, eliminable. El componente `<DataPurposeCard />` se renderiza **antes** del formulario y es obligatorio en cada formulario opcional.
- **Vista "Qué ve mi mentor" (REQ-19):** el endpoint `GET /me/mentor-view` llama a la **misma función** `PrivacyFilter.to_mentor_view(profile, visibility)` que usa el endpoint del mentor, por lo que ambas vistas son idénticas por construcción. Se prueba con una propiedad.
- **Sin etiquetas negativas (REQ-26):** la disponibilidad se serializa como pares neutros (`horas_semanales`, `franjas`, `modalidad`, `carga_deseada`). Un test de contrato verifica que ninguna respuesta contiene etiquetas del tipo "limitada", "restringida" o similares. La UI presenta la disponibilidad con iconografía neutra.
- **Necesidades funcionales no excluyen (REQ-25):** no se pasan al motor de inferencia, al mapa ni a ningún filtro. Solo se almacenan y se exponen (con visibilidad) como datos estructurados para sistemas futuros. No se generan recomendaciones.
- **Preferencias no son etiquetas (RN-18):** se almacenan con fecha y como "preferencias actuales, revisables". No hay catálogo visual/auditivo/kinestésico.
- **Registro de accesos del mentor:** se registra solo `mentor_id`, `estudiante_id` solicitado, recurso, resultado y fecha, sin contenido.

### API REST FastAPI

- Prefijo `/api/v1` (versionado simple por prefijo).
- Formato de error uniforme: `{"error": {"code": "string", "message": "string", "details": [..]}}`.
- Códigos: `200/201/204`, `400` (petición mal formada), `401` (sin token o token inválido), `403` (rol no permitido), `404` (**uniforme** para recurso inexistente o no autorizado del mentor), `409` (conflicto de estado, p. ej. confirmar una inferida rechazada), `422` (validación Pydantic, por ejemplo un código fuera del catálogo cerrado de necesidades), `500`.
- La respuesta de denegación al mentor es **idéntica** (mismo código de estado, cuerpo y cabeceras, y misma ruta de código) a la de un estudiante inexistente, para no revelar existencia ni asignación.
- Paginación mínima (`limit`, `offset`, por defecto 50) en listados de catálogo, experiencias y estudiantes asignados.

| Método | Ruta | Rol | Descripción | Requisitos |
|---|---|---|---|---|
| POST | `/auth/demo-login` | público (demo) | Token para persona sembrada | REQ-01 |
| GET | `/auth/personas` | público (demo) | Lista de personas demo | REQ-01 |
| GET | `/me` | ambos | Usuario y rol actual | REQ-01 |
| GET | `/catalog/degree` | ambos | Grado, fuente, versión, estado de verificación | REQ-29 |
| GET | `/catalog/subjects` | ambos | Asignaturas con filtros `curso`, `cuatrimestre`, `semestre` (una anual coincide con sus dos semestres) y `tipologia` | REQ-29 |
| GET | `/me/academic` | estudiante | Expediente, notas, créditos, fecha de actualización | REQ-02 |
| GET | `/me/profile` | estudiante | Perfil con origen/fecha por dato | REQ-17, REQ-24 |
| GET/POST | `/me/experiences` | estudiante | Listar y crear experiencias | REQ-03 |
| PUT/DELETE | `/me/experiences/{id}` | estudiante | Editar y eliminar | REQ-03, REQ-08 |
| POST/DELETE | `/me/experiences/{id}/evidences[/{eid}]` | estudiante | Añadir/quitar evidencia | REQ-03, REQ-05 |
| GET/POST | `/me/competencies/declared` | estudiante | Listar y declarar | REQ-04 |
| PUT/DELETE | `/me/competencies/declared/{id}` | estudiante | Editar y eliminar | REQ-04, REQ-08 |
| GET | `/me/competencies/accredited` | estudiante | Acreditadas con fuente | REQ-05 |
| GET | `/me/competencies/inferred` | estudiante | Inferidas con explicación, confianza, evidencias, estado | REQ-06 |
| POST | `/me/competencies/inferred/{id}/confirm` | estudiante | Confirmar | REQ-07 |
| POST | `/me/competencies/inferred/{id}/reject` | estudiante | Rechazar | REQ-07 |
| POST | `/me/competencies/inferred/{id}/mark-reviewed` | estudiante | Limpiar marca de nuevas evidencias | REQ-06, Esc. G |
| POST/DELETE | `/me/subjects/{matricula_id}/learning-outcomes/{ra_id}/self-assess` | estudiante | Autoevaluar un resultado de aprendizaje (origen `autoevaluado`); no acredita ni confirma competencias | REQ-30 |
| POST | `/me/conflicts/{id}/mark-reviewed` | estudiante | Marcar un conflicto como revisado por el estudiante (sin resolución automática) | REQ-22 |
| GET | `/catalog/learning-outcomes` | ambos | Resultados globales (con COMP1 pendiente) y relaciones documentadas o inferidas por asignatura | REQ-29, REQ-30 |
| GET | `/me/map` | estudiante | Grafo del mapa (GraphProvider) | REQ-15, REQ-30 |
| GET/PUT/DELETE | `/me/interests` | estudiante | Intereses | REQ-09 |
| GET/POST/PUT/DELETE | `/me/goals[/{id}]` | estudiante | Objetivos y relación con competencias | REQ-10 |
| GET/PUT/DELETE | `/me/availability` | estudiante | Disponibilidad y contexto | REQ-11, REQ-18 |
| GET/PUT/DELETE | `/me/learning-preferences` | estudiante | Preferencias | REQ-12, REQ-18 |
| GET/PUT/DELETE | `/me/functional-needs` | estudiante | Necesidades (códigos del catálogo) | REQ-13, REQ-25 |
| GET | `/me/data-purposes` | estudiante | Finalidades de datos opcionales | REQ-28 |
| GET/PUT | `/me/visibility` | estudiante | Visibilidad por categoría | REQ-27 |
| GET | `/me/mentor-view` | estudiante | Lo que ve el mentor (mismo filtro) | REQ-19 |
| GET | `/me/mentor-access-log` | estudiante | Accesos de su mentor (transparencia) | REQ-19, REQ-20 |
| GET | `/me/history` | estudiante | Historial de información temporal | REQ-14 |
| GET | `/me/timeline` | estudiante | Línea temporal de evolución | REQ-16 |
| GET | `/me/provenance/{kind}/{id}` | estudiante | Origen, fechas y explicación de un dato | REQ-17 |
| GET | `/mentor/students` | mentor | Estudiantes con asignación activa | REQ-20, REQ-23 |
| GET | `/mentor/students/{id}/summary` | mentor | Resumen filtrado | REQ-21 |
| GET | `/mentor/students/{id}/strengths` | mentor | Fortalezas, objetivos, áreas de desarrollo, conflictos | REQ-22 |
| GET | `/mentor/students/{id}/map` | mentor | Mapa de lectura filtrado | REQ-15, REQ-21 |
| GET | `/mentor/students/{id}/context` | mentor | Categorías opcionales visibles | REQ-26, REQ-27 |

**Esquemas Pydantic principales (descritos):**

- `DataItemMeta`: `origen` (`catalogo_oficial|expediente_sintetico|declarado|autoevaluado|inferido`), `creado_en`, `modificado_en?`, `estado?`. Se incluye en todo dato del perfil (REQ-17).
- `ExperienceIn/Out`: tipo (enum), título, descripción, fechas, evidencias, `estado_verificacion` (derivado, no editable por cliente).
- `CompetencyOut`: `origen`, `nivel?`, `estado_inferencia?`, `grado_confianza?`, `explicacion?`, `evidencias[]`, `nuevas_evidencias`, `conflicto?` (con `estado`: `pendiente` o `revisado_por_estudiante`). Las inferidas devuelven `grado_confianza` y nunca `nivel`; el `nivel` solo existe en declaradas y acreditadas.
- `AvailabilityIn`: `horas_semanales`, `franjas[]` (enum), `modalidad` (enum), `carga_deseada` (baja|moderada|alta), `compromisos_simultaneos?`.
- `FunctionalNeedsIn`: `codigos[]` (enum cerrado).
- `VisibilityIn`: mapa categoría → booleano, con las cuatro categorías (`contexto_disponibilidad`, `preferencias_aprendizaje`, `necesidades_funcionales`, `intereses`); todas `false` por defecto.
- `MentorProfileOut`: tipo distinto de `StudentProfileOut`, solo con campos autorizados.
- `GraphOut`: `nodes[]`, `edges[]`, `meta {backend, graph_version, vacio, mensaje?}`.

### Diseño de frontend

**Stack:** React 18 + Vite + Tailwind, React Router, TanStack Query, Cytoscape.js (con layout `dagre` por capas). Estado de sesión en memoria y `sessionStorage`.

#### Rutas

| Ruta | Rol | Pantalla |
|---|---|---|
| `/` | público | Inicio / selector de persona demo |
| `/app/mapa` | estudiante | **Mapa de competencias** (pantalla principal) |
| `/app/trayectoria` | estudiante | Trayectoria académica |
| `/app/experiencias` | estudiante | Experiencias y evidencias |
| `/app/intereses-objetivos` | estudiante | Intereses y objetivos |
| `/app/contexto` | estudiante | Contexto y preferencias |
| `/app/privacidad` | estudiante | Privacidad y visibilidad ("Qué ve mi mentor") |
| `/app/evolucion` | estudiante | Evolución temporal |
| `/app/origen/:kind/:id` | estudiante | Origen de un dato (panel o página) |
| `/mentor` | mentor | Estudiantes asignados |
| `/mentor/estudiantes/:id` | mentor | Resumen |
| `/mentor/estudiantes/:id/mapa` | mentor | Mapa en modo lectura filtrado |
| `/mentor/estudiantes/:id/desarrollo` | mentor | Fortalezas, objetivos y áreas de desarrollo |

#### Inicio / selector de persona demo

Tarjetas grandes con avatar ilustrado, nombre ficticio, rol y una línea de contexto. Banner fijo: "Prototipo con datos ficticios. El catálogo académico procede de fuentes públicas de la UFV." Sin formulario de contraseña.

#### Mapa de competencias (protagonista)

El mapa ocupa casi toda la pantalla como lienzo; la navegación pasa a un rail lateral compacto y los paneles son flotantes.

```
+--------------------------------------------------------------------------+
| Rail |  Filtros (chips): [Acreditadas][Declaradas][Inferidas][Docum.][Obj] |
|      |  Buscar competencia...                          [Centrar] [Zoom]  |
|  o   +-------------------------------------------------+-----------------+
|  o   |                                                 | PANEL DETALLE   |
|  o   |  Experiencias -> Evidencias -> Competencias -> Objetivos  | Python  |
|  o   |                                                 | Inferida        |
|      |   [Exp]--[Evid]--(Competencia)--<Objetivo>      | Confianza: Medio|
|      |   [Asig]-------/                                | "Inferida porque| 
|      |                                                 |  ..."           |
|      |   Leyenda (abajo izquierda)                     | Evidencias: ... |
|      |                                                 | [Confirmar]     |
|      |                                                 | [Rechazar]      |
+------+-------------------------------------------------+-----------------+
```

- **Leyenda por forma, borde y relleno (no solo color):**
  - Acreditada: círculo relleno sólido, borde grueso, icono de sello.
  - Declarada: círculo relleno suave, borde sólido fino.
  - Inferida pendiente: círculo con borde **discontinuo**, relleno translúcido, icono de interrogación.
  - Inferida confirmada: círculo con borde sólido y marca de verificación.
  - Asignatura: rectángulo redondeado; Resultado de aprendizaje oficial: etiqueta pequeña con su código (CONT/HAB/COMP); Experiencia: rombo; Evidencia: hexágono pequeño; Objetivo: diana/estrella.
  - Competencias de la taxonomía del prototipo: siempre con la etiqueta "prototipo, no oficial". Resultado autoevaluado: marca discreta "autoevaluado" que no cambia el estado de ninguna competencia.
  - Aristas: línea sólida = relación documentada; línea punteada = relación inferida (REQ-30 AC2).
  - Inferidas rechazadas: no se dibujan (REQ-15 AC3).
- **Interacción:** hover resalta vecinos y atenúa el resto; clic abre el panel de detalle (origen, fechas, explicación, grado de confianza, evidencias, estado, conflicto si lo hay); los botones Confirmar/Rechazar aparecen solo en inferidas. Aparece una insignia "Hay evidencias nuevas pendientes de revisión" cuando procede (Esc. G). Transiciones suaves al confirmar (el nodo cambia de borde discontinuo a sólido) o al rechazar (se desvanece).
- **Competencias en desarrollo** (REQ-15 AC4): competencias vinculadas a objetivos activos sin acreditar se muestran con un halo suave que las conecta al objetivo.
- **Estado vacío (REQ-15 AC5, REQ-24):** lienzo con ilustración sobria y texto como "Aún no hay datos suficientes para dibujar tu mapa. Puedes añadir una experiencia o un objetivo cuando quieras." Solo se muestran nodos de asignaturas aprobadas si existen. Sin presión ni indicadores negativos.
- **Mapa del mentor:** mismo componente en `readOnly`, sin acciones, con los datos ya filtrados por el servidor; el panel de detalle omite explicaciones de inferidas no confirmadas porque no existen en su dataset.

#### Otras pantallas del estudiante

- **Trayectoria académica:** línea por curso con tarjetas de asignaturas aprobadas (nota sintética). Etiqueta "Catálogo UFV (fuente pública)" frente a "Expediente sintético". Para 1º a 3º curso se muestran código, cuatrimestre (o "Anual" con sus dos semestres), ECTS, tipología e idioma verificados; los créditos del expediente marcados `provisional_sintetico` se rotulan así. Los campos pendientes (4º curso y optativas) se muestran como "Pendiente de verificar" con icono discreto. Fecha de última actualización del expediente (REQ-02 AC4). Acción "Autoevaluar resultado de aprendizaje" (REQ-30 AC8), rotulada como autoevaluación personal, no como acreditación; se distingue la relación documentada (guía docente) de la inferida.
- **Experiencias y evidencias:** lista de tarjetas con distintivo "Declarada" o "Verificada"; formulario con tipo, descripción, fechas y evidencias (subida simulada: se guarda nombre y metadatos, no el archivo). Se distingue claramente "evidencia de experiencia" y "evidencia de competencia".
- **Intereses y objetivos:** chips editables para intereses, precedidos por `DataPurposeCard` (finalidad, opcional, quién puede verlo, modificable, eliminable) y con su interruptor de visibilidad para el mentor (desactivado por defecto); tarjetas de objetivos con vínculo a competencias. Listas vacías son un estado válido, no un fallo.
- **Contexto y preferencias:** secciones plegables (Disponibilidad, Preferencias de aprendizaje, Necesidades de organización y apoyo), cada una precedida por `DataPurposeCard` (finalidad, opcional, uso, quién lo ve, modificable, eliminable) y botón "Omitir". Necesidades como lista de opciones descriptivas (sin campo libre). Botón "Eliminar esta información" con confirmación que explica que no se puede recuperar.
- **Privacidad y visibilidad:** interruptores independientes para las cuatro categorías opcionales (contexto y disponibilidad, preferencias de aprendizaje, necesidades funcionales e intereses), y un panel "Esto es lo que ve tu mentor ahora" renderizado a partir de `/me/mentor-view`, con bloques "Siempre visible", "Visible porque lo activaste" y "No visible". Registro de accesos del mentor.
- **Evolución temporal:** línea de tiempo vertical con iconos distintos para cambios en información estable (competencias acreditadas, experiencias) y temporal (disponibilidad, objetivos, preferencias). La disponibilidad cambia mostrando "antes → ahora" con fechas (Esc. B).
- **Origen de cada dato:** panel lateral reutilizable accesible desde cualquier tarjeta con un "ⓘ Origen": origen, creación, modificación y, para inferencias, explicación y estado.

#### Experiencia del mentor

- **Estudiantes asignados:** tarjetas con nombre ficticio, y fecha de última actualización; búsqueda solo entre asignados.
- **Resumen:** información académica oficial, competencias acreditadas, objetivos, categorías opcionales visibles entre las cuatro, incluidos los intereses si el estudiante los activó (disponibilidad como dato neutro de contexto), fecha de actualización del perfil. Si no hay datos, mensaje "Este perfil aún no tiene suficiente información para mostrar conclusiones".
- **Fortalezas, objetivos y áreas de desarrollo:** fortalezas = acreditadas + inferidas confirmadas, cada una etiquetada con su estado (las declaradas no se presentan como fortaleza confirmada); intereses junto a los objetivos si son visibles; áreas de desarrollo = competencias vinculadas a objetivos del estudiante no consolidadas; nota "Información revisable, no valoraciones permanentes". Los conflictos entre una afirmación declarada y otra acreditada con niveles incompatibles se muestran con ambos datos y la indicación "pendiente de revisión humana".
- **Acceso denegado:** pantalla genérica "No se encontró el recurso" sin detalles.

#### Directrices visuales

- **Paleta "Saturno":** fondo cálido muy claro (`#FAF8F5`), tinta índigo oscuro para texto (`#1E1B3A`), acento violeta (`#6C4DF0`), secundario ámbar suave (`#F2B35E`), verde salvia para confirmado (`#4C9A7A`), gris azulado para neutros. Modo oscuro opcional para el mapa.
- **Tipografía:** Inter (UI) y una display serif ligera (p. ej. Fraunces) solo para títulos grandes; escala modular, interlineado generoso.
- **Componentes:** tarjetas con esquinas grandes y sombra suave, chips, paneles flotantes con desenfoque, rail lateral compacto, toasts discretos.
- **Estados:** carga con esqueletos, vacío con ilustración y frase cercana, error con mensaje claro y reintento.
- **Accesibilidad básica:** contraste AA, estados con forma/texto además de color, foco visible, navegación por teclado en el panel y la lista de nodos (alternativa textual del mapa en una vista de lista), `aria-live` para cambios de estado, respeto a `prefers-reduced-motion`.
- **Responsive:** en móvil el panel de detalle pasa a hoja inferior y los filtros a un menú; el mapa permite pellizcar y mover.
- **Tono:** cercano y neutro, sin juicios; nunca se usa "limitado", "bajo rendimiento" o similares. Nada de apariencia de panel administrativo con tablas densas: el mapa es el lienzo central y las tablas solo aparecen donde son imprescindibles.

## Data Models

### Modelo de datos SQLite

Convenciones: claves `INTEGER PRIMARY KEY`; fechas ISO-8601 en UTC; `PRAGMA foreign_keys = ON`, `PRAGMA secure_delete = ON`; migraciones simples versionadas; todo dato de estudiante lleva `estudiante_id` con índice.

#### Usuarios y asignaciones

| Tabla | Columnas clave | Restricciones / índices |
|---|---|---|
| `usuario` | `id`, `nombre_demo`, `rol`, `es_sintetico` | `CHECK rol IN ('estudiante','mentor')`, `es_sintetico = 1` |
| `asignacion` | `id`, `mentor_id`, `estudiante_id`, `activa`, `desde`, `hasta` | `UNIQUE(mentor_id, estudiante_id)`, índice `(mentor_id, activa)`, FK a `usuario`, checks de rol vía trigger |
| `perfil_estudiante` | `usuario_id`, `expediente_actualizado_en`, `perfil_actualizado_en`, `graph_version` | PK `usuario_id` |

#### Catálogo oficial UFV - marca `origen_dato = 'catalogo_oficial'`

| Tabla | Columnas clave | Notas |
|---|---|---|
| `fuente_catalogo` | `id`, `codigo_fuente` (F1..F4), `tipo` (`plan`, `resultados_grado`, `guia_docente`, `pagina_grado`), `asignatura_id` (solo para `guia_docente`), `url`, `version_academica`, `fecha_documento`, `fecha_consulta`, `metodo_verificacion` | Obligatoria para grado, asignatura, resultado y relación documentada (REQ-29 AC6) |
| `grado` | `id`, `nombre`, `institucion`, `ubicacion`, `url_oficial`, `ects_totales`, `duracion_anios`, `modalidad`, `idioma`, `fuente_id` | 240 ECTS, 4 años, presencial, castellano (F4) |
| `asignatura` | `id`, `grado_id`, `codigo`, `nombre`, `curso`, `cuatrimestre` (`1`, `2`, `anual`), `semestre_inicio`, `semestre_fin`, `ects`, `tipologia` (`formacion_basica`, `obligatoria`), `idioma` (`es`, `en`), `curso_atribucion` (`guia_docente`, `maquetacion_plan`), `codigo_estado`, `curso_estado`, `cuatrimestre_estado`, `ects_estado`, `tipologia_estado`, `idioma_estado`, `fuente_id`, `version_academica` | Valores `NULL` permitidos solo con estado `pendiente_de_verificar`. `semestre_inicio` y `semestre_fin` se derivan: `(curso-1)*2 + cuatrimestre` para 1º y 2º cuatrimestre (inicio = fin); `(curso-1)*2 + 1` a `(curso-1)*2 + 2` para anuales. `CHECK` de coherencia entre curso, cuatrimestre y semestres. Un filtro por semestre incluye las anuales si el semestre está entre inicio y fin. Índices por `(grado_id, curso, cuatrimestre, tipologia)` |
| `resultado_aprendizaje` | `id`, `codigo` (CONT1..CONT9, HAB1..HAB9, COMP1..COMP8), `tipo` (`CONT`, `HAB`, `COMP`), `texto`, `fuente_id`, `fecha_documento`, `estado` | Resultados **globales** oficiales (F2, marzo 2023). `fuente_id NOT NULL`. COMP1 con `texto NULL` y `estado='pendiente_de_verificar'`; `CHECK (estado <> 'verificado' OR texto IS NOT NULL)` |
| `resultado_asignatura` | `id`, `asignatura_id`, `texto`, `orden`, `fuente_id`, `revision_manual` | Resultados **propios** de la asignatura tomados de su guía docente F3 (por ejemplo los de 8826). No son resultados globales |
| `relacion_asignatura_resultado` | `id`, `asignatura_id`, `resultado_id` (global, nullable), `resultado_asignatura_id` (nullable), `origen` (`documentada`, `inferida`), `fuente_id`, `metodo_vinculo` (`texto_identico`), `revision_manual` | `CHECK` exactamente uno de `resultado_id` y `resultado_asignatura_id`. `CHECK (origen <> 'documentada' OR (fuente_id IS NOT NULL AND metodo_vinculo IS NOT NULL))`. Un trigger exige que, si `origen='documentada'`, `fuente_catalogo.tipo='guia_docente'` y `fuente_catalogo.asignatura_id = asignatura_id` (RN-25) |

Los resultados globales **no** se relacionan con cada asignatura por el mero hecho de pertenecer al grado: solo existe relación cuando hay fila en `relacion_asignatura_resultado`. Para 3º curso, 4º curso y optativas no hay guía, por lo que no hay relaciones `documentada`.

#### Taxonomía del prototipo y relaciones de competencias

| Tabla | Columnas clave | Notas |
|---|---|---|
| `competencia` | `id`, `codigo`, `nombre`, `descripcion`, `ambito` | `CHECK ambito = 'prototipo'`. Siempre rotulada "taxonomía del prototipo, no oficial". No se presenta como resultado de aprendizaje oficial |
| `competencia_relacion` | `origen_id`, `destino_id`, `tipo` | Competencia→Competencia (`prerrequisito`, `relacionada`) |
| `asignatura_competencia` | `asignatura_id`, `competencia_id`, `origen`, `peso` | `CHECK origen = 'inferida'`: toda relación de asignaturas o evidencias con la taxonomía es inferida (REQ-30 AC5) |
| `regla_inferencia` | `id`, `version`, `fuente_tipo`, `criterio_json`, `competencia_id`, `peso`, `activa` | Reglas versionadas y configurables; son criterios del prototipo |
| `experiencia_tema` | `experiencia_id`, `tema` | Temas de lista cerrada (p. ej. `desarrollo_web`) usados por las reglas |

#### Expediente sintético - `origen_dato = 'expediente_sintetico'`

| Tabla | Columnas clave | Notas |
|---|---|---|
| `matricula` | `id`, `estudiante_id`, `asignatura_id`, `estado`, `nota`, `creditos`, `creditos_estado` (`coincide_catalogo`, `provisional_sintetico`), `fecha`, `origen_dato` | `origen_dato = 'expediente_sintetico'` fijo. Solo lectura vía API. Referencia al catálogo, nunca lo duplica. Si `asignatura.ects_estado='verificado'`, `creditos = asignatura.ects` y `creditos_estado='coincide_catalogo'`; en otro caso `provisional_sintetico` (comprobación automática) |
| `autoevaluacion_resultado` | `id`, `estudiante_id`, `matricula_id`, `resultado_id` (global, nullable), `resultado_asignatura_id` (nullable), `origen` (`autoevaluado`), `autoevaluado_en` | REQ-30 AC8. Autoevaluación del estudiante: **sin** FK a `acreditacion` ni a `competencia_estudiante`; no genera acreditación ni inferencia confirmada |

Los créditos superados de un estudiante se calculan sumando `matricula.creditos` de las asignaturas aprobadas. No existe un campo propio de créditos superados en `perfil_estudiante`.

#### Experiencias, evidencias y competencias del estudiante

| Tabla | Columnas clave | Notas |
|---|---|---|
| `experiencia` | `id`, `estudiante_id`, `tipo`, `titulo`, `descripcion`, `fecha_inicio`, `fecha_fin`, `estado_verificacion`, `creado_en`, `modificado_en` | `tipo IN ('laboral','proyecto','voluntariado','certificacion')`; `estado_verificacion IN ('declarada','verificada')` derivado en servicio |
| `evidencia` | `id`, `estudiante_id`, `tipo_evidencia`, `subtipo`, `titulo`, `fecha`, `archivo_ref`, `experiencia_id`, `competencia_estudiante_id`, `matricula_id`, `creado_en` | `tipo_evidencia IN ('de_experiencia','de_competencia','academica')`; checks de coherencia (de_experiencia→`experiencia_id`, de_competencia→competencia, academica→`matricula_id`); `archivo_ref` solo metadato local (evolución futura: S3). Las evidencias `de_competencia` tienen `subtipo` en (`certificado_aprovechamiento_con_evaluacion`, `titulo`, `certificacion_externa_verificable`) y en el prototipo son sintéticas; `de_experiencia` (p. ej. certificado de participación) y `academica` nunca acreditan |
| `competencia_estudiante` | `id`, `estudiante_id`, `competencia_id`, `origen`, `nivel`, `estado_inferencia`, `grado_confianza`, `score`, `explicacion`, `regla_version`, `nuevas_evidencias`, `fecha_origen`, `modificado_en` | `origen IN ('acreditada','declarada','inferida')`; `UNIQUE(estudiante_id, competencia_id, origen)`; checks: inferida ⇒ `estado_inferencia IN ('pendiente','confirmada','rechazada')`, `grado_confianza IN ('alto','medio','bajo')`, `explicacion NOT NULL`, `nivel IS NULL` (la inferida muestra confianza, no nivel); no inferida ⇒ `estado_inferencia IS NULL` y `grado_confianza IS NULL`; `nivel` solo para declarada y acreditada. Una inferida `confirmada` es reconocimiento personal, no certificación |
| `conflicto_competencia` | `id`, `estudiante_id`, `competencia_id`, `declarada_id`, `acreditada_id`, `estado` (`pendiente`, `revisado_por_estudiante`), `detectado_en`, `revisado_en` | Solo entre una `declarada` y una `acreditada`, ambas con `nivel` incompatible. Se conservan ambos datos; sin resolución automática (RN-20) |
| `inferencia_evidencia` | `competencia_estudiante_id`, `tipo_fuente`, `fuente_id`, `regla_id`, `puntos`, `incorporada_en`, `revisada` | Evidencias sustentantes; una inferida sin filas aquí no es válida (invariante verificado por servicio y test) |
| `inferencia_evento` | `id`, `competencia_estudiante_id` (nullable, `ON DELETE SET NULL`), `accion`, `fecha`, `usuario_id` | `accion IN ('confirmada','rechazada','reabierta_por_evidencia')`; trazabilidad REQ-07 AC4. Al eliminarse la inferida el evento se conserva **desvinculado** (`competencia_estudiante_id = NULL`, migración 008): solo `id`, `accion`, `fecha` y `usuario_id`. Sin endpoints que lo expongan |
| `acreditacion` | `competencia_estudiante_id`, `evidencia_id`, `fecha_obtencion` | Fuente de acreditación (REQ-05 AC2, AC4). `evidencia_id` obligatoria y con `tipo_evidencia='de_competencia'` (trigger). No referencia matrículas ni autoevaluaciones: una asignatura superada o una autoevaluación jamás acreditan |

#### Información temporal y opcional

| Tabla | Columnas clave | Categoría |
|---|---|---|
| `interes` | `id`, `estudiante_id`, `texto`, `modificado_en` | `intereses` (opcional, temporal; cuarta categoría con visibilidad propia) |
| `objetivo` | `id`, `estudiante_id`, `titulo`, `descripcion`, `estado`, `creado_en`, `modificado_en` | `objetivos` (temporal) |
| `objetivo_competencia` | `objetivo_id`, `competencia_id` | Relación objetivo→competencia |
| `disponibilidad` | `estudiante_id`, `horas_semanales`, `franjas_json`, `modalidad`, `carga_deseada`, `compromisos_simultaneos`, `actualizado_en` | `contexto_disponibilidad` (opcional, temporal) |
| `preferencia_aprendizaje` | `estudiante_id`, `estrategias_json`, `formato_sesion`, `actualizado_en` | `preferencias_aprendizaje` (opcional, temporal) |
| `catalogo_necesidad` | `codigo`, `etiqueta` | Catálogo cerrado |
| `necesidad_funcional` | `estudiante_id`, `codigo`, `actualizado_en` | `necesidades_funcionales` (opcional); FK a `catalogo_necesidad`; sin texto libre |
| `visibilidad_categoria` | `estudiante_id`, `categoria`, `visible_mentor`, `actualizado_en` | `UNIQUE(estudiante_id, categoria)`; `CHECK categoria IN ('contexto_disponibilidad','preferencias_aprendizaje','necesidades_funcionales','intereses')`; `DEFAULT 0` |
| `catalogo_finalidad_dato` | `categoria`, `finalidad`, `obligatorio`, `uso`, `quien_puede_ver`, `modificable`, `eliminable` | REQ-28 |

#### Historial, trazabilidad y auditoría

| Tabla | Columnas clave | Notas |
|---|---|---|
| `historial_version` | `id`, `estudiante_id`, `categoria`, `entidad_id`, `version_n`, `snapshot_json`, `valido_desde`, `valido_hasta` | Versiones anteriores de **información temporal** (REQ-14). Se purga al eliminar |
| `registro_modificacion` | `id`, `fecha`, `categoria`, `usuario_id` | Para datos declarados estables editados (REQ-08 AC1): solo fecha y categoría, sin contenido |
| `registro_eliminacion` | `id`, `fecha`, `categoria`, `usuario_id` | Trazabilidad mínima (REQ-08 AC4, REQ-18 AC5, RN-12, RN-13). **Sin contenido, sin referencia a la entidad** |
| `acceso_mentor_log` | `id`, `mentor_id`, `estudiante_id_solicitado`, `recurso`, `resultado`, `fecha` | `resultado IN ('permitido','denegado')`; sin contenido (REQ-20 AC4, REQ-23 AC3) |
| `grafo_proyeccion_estado` | `estudiante_id`, `version_proyectada`, `sincronizado_en`, `estado` | Control de Neo4j |

#### Política de historial y eliminación

La política alinea REQ-08, REQ-14, REQ-18, RN-13, RN-16 y RN-26.

**Retención por tipo de dato:**

| Tipo de dato | Qué se conserva al modificar | Retención |
|---|---|---|
| Declarado estable (experiencias, competencias declaradas) | Solo `registro_modificacion` (fecha y categoría). **No** se guarda el valor anterior | Sin versiones |
| Información_Temporal (intereses, objetivos, disponibilidad/contexto, preferencias de aprendizaje) | Versiones anteriores en `historial_version`, cada una con fecha de cambio | Hasta **24 versiones anteriores** mientras el dato exista; al superarse se poda la más antigua; purga total al eliminar el dato |
| Necesidades funcionales | Solo el valor actual y traza mínima (fecha, categoría, usuario). **Sin historial de valores** | N/A |
| Eliminado | Solo `registro_eliminacion` (fecha, categoría, usuario) | Sin contenido ni referencia a la entidad |
| Inferida (dato derivado) que pierde toda su evidencia | Se elimina la inferida y sus evidencias sustentantes. Se conservan **solo** sus eventos de confirmación/rechazo/reapertura, desvinculados: `id`, `accion`, `fecha`, `usuario_id` | Sin referencia a la competencia ni copia de evidencias, explicación, puntuación o contenido |

**Política de conservación mínima de eventos de inferencia (decisión explícita de diseño):**

- **REQ-08 AC1 y REQ-18 AC5 se distinguen.** REQ-08 AC1 regula la *modificación* de datos declarados estables (experiencias, competencias declaradas): solo fecha y categoría, sin valor anterior. La *eliminación de información opcional* la regula REQ-18 AC5 (con RN-12, RN-13, RN-16 y RN-26): solo trazabilidad mínima (fecha, categoría, usuario), sin contenido. REQ-08 solo tiene cuatro criterios de aceptación y ninguno regula la eliminación.
- Las experiencias **no** son una de las cuatro categorías opcionales, pero al eliminarlas se aplica el mismo patrón mínimo (`registro_eliminacion`). Las inferencias son datos **derivados** de esas evidencias, no datos aportados por el estudiante. Eliminar las referencias derivadas de una experiencia eliminada es una decisión explícita de diseño: la inferida deja de existir (REQ-06 AC4) y no se guarda su competencia, su explicación ni sus evidencias.
- REQ-07 AC4 exige conservar la trazabilidad de confirmaciones y rechazos **con fecha y usuario**, y no exige conservar la competencia. Por eso el evento sobrevive con `competencia_estudiante_id = NULL`: es el mismo patrón de trazabilidad mínima de `registro_eliminacion`. No se reconstruyen eventos eliminados antes de la migración 008.
- No se introducen registros de supresión por competencia ni marcas de "esta competencia fue rechazada" que sobrevivan a la inferida (ver "Olvido" en el motor de inferencia).

**Eliminación de un dato opcional (incluidos los intereses):**

- En una única transacción se borra la fila actual **y todas sus versiones en `historial_version`** (por `categoria` y `entidad_id`) y se inserta solo `registro_eliminacion(fecha, categoria, usuario)`. El historial sobre un dato eliminado no existe (REQ-14 AC5 aplica a información no eliminada).
- `registro_modificacion` no contiene contenido, por lo que puede conservarse.
- La proyección en Neo4j nunca contiene categorías opcionales; si hubiera objetivos eliminados, la reproyección del subgrafo los retira.
- La línea temporal (REQ-16) se construye solo con datos no eliminados y con las versiones conservadas.

**Limitación (RN-26):** el prototipo local **no garantiza** el borrado de copias de seguridad, ficheros exportados ni copias externas a la aplicación, ni la ausencia absoluta de restos físicos en el fichero SQLite o en el WAL. Lo que sí se garantiza y se prueba es que el contenido eliminado no es recuperable desde la API ni desde las tablas de historial activas de la base de datos.

**Mitigaciones de mejor esfuerzo (sin prometer irrecuperabilidad absoluta):**

- `PRAGMA secure_delete = ON` para sobrescribir con ceros el contenido borrado en las páginas de la base.
- Tras cada eliminación de dato opcional, `PRAGMA wal_checkpoint(TRUNCATE)` para volcar y vaciar el WAL.
- `VACUUM` tras eliminaciones (configurable) para reducir restos en páginas liberadas.
- No se generan exportaciones ni copias automáticas dentro de la aplicación, y los logs no contienen contenido de datos opcionales.
- La interfaz informa de que la eliminación se aplica a la aplicación y no cubre copias externas.

### Modelo de grafo Neo4j (proyección opcional)

**Nodos:**

| Etiqueta | Propiedades principales |
|---|---|
| `Estudiante` | `id`, `alias`, `graph_version` |
| `Asignatura` | `id`, `codigo?`, `nombre`, `curso?`, `cuatrimestre?`, `aprobada`, `nota?`, `origen` |
| `ResultadoAprendizaje` | `id`, `codigo`, `tipo` (CONT/HAB/COMP), `estado_verificacion`, `ambito` (`global` o `asignatura`) |
| `Experiencia` | `id`, `tipo`, `titulo`, `estado_verificacion` |
| `Evidencia` | `id`, `tipo_evidencia`, `titulo` |
| `Competencia` | `id`, `codigo`, `nombre`, `ambito` |
| `Objetivo` | `id`, `titulo`, `estado` |

**Relaciones:**

| Relación | Propiedades |
|---|---|
| `(Estudiante)-[:REALIZO]->(Experiencia)` | `fecha` |
| `(Estudiante)-[:CURSO]->(Asignatura)` | `nota`, `fecha` |
| `(Experiencia)-[:RESPALDADA_POR]->(Evidencia)` | |
| `(Asignatura)-[:RESPALDADA_POR]->(Evidencia)` | evidencia académica |
| `(Evidencia)-[:SUSTENTA]->(Competencia)` | `tipo_relacion` (inferida/acreditacion) |
| `(Estudiante)-[:TIENE_COMPETENCIA]->(Competencia)` | `origen` (acreditada/declarada/inferida), `estado` (pendiente/confirmada), `grado_confianza`, `nuevas_evidencias` |
| `(Competencia)-[:RELACIONADA_CON]->(Competencia)` | `tipo` |
| `(Asignatura)-[:CUBRE]->(ResultadoAprendizaje)` | `origen='documentada'`, `fuente` (guía docente), `metodo_vinculo` |
| `(Asignatura)-[:SE_RELACIONA]->(ResultadoAprendizaje)` | `origen='inferida'` |
| `(Asignatura)-[:DESARROLLA]->(Competencia)` | `origen='inferida'` siempre (competencia de la taxonomía del prototipo, no oficial) |
| `(Estudiante)-[:AUTOEVALUO]->(ResultadoAprendizaje)` | `origen='autoevaluado'`, `fecha`; no genera `TIENE_COMPETENCIA` |
| `(Competencia)-[:CONTRIBUYE_A]->(Objetivo)` | |
| `(Estudiante)-[:PERSIGUE]->(Objetivo)` | |

**Origen de una competencia:** se codifica en la propiedad `origen` de `TIENE_COMPETENCIA` (no en tres etiquetas), con `estado` solo cuando `origen='inferida'`. Una misma competencia puede tener varias relaciones `TIENE_COMPETENCIA` con orígenes distintos, lo que permite mostrar conflicto.

**Inferidas pendientes/confirmadas/rechazadas:** la proyección **solo escribe** las relaciones `pendiente` y `confirmada`. Las `rechazadas` no se proyectan, de modo que ninguna consulta puede devolverlas al mapa activo.

**Datos excluidos de Neo4j:** disponibilidad, preferencias, necesidades funcionales, intereses y cualquier categoría opcional.

**Cypher conceptual (ilustrativo):**

```cypher
// Mapa completo del estudiante: experiencias -> evidencias -> competencias -> objetivos
MATCH (s:Estudiante {id: $sid})
OPTIONAL MATCH p1 = (s)-[:REALIZO]->(:Experiencia)-[:RESPALDADA_POR]->(:Evidencia)-[:SUSTENTA]->(:Competencia)
OPTIONAL MATCH p2 = (s)-[:TIENE_COMPETENCIA]->(:Competencia)-[:CONTRIBUYE_A]->(:Objetivo)
RETURN p1, p2;

// Relaciones asignatura-competencia, distinguiendo documentada de inferida
MATCH (a:Asignatura)-[r:CUBRE|SE_RELACIONA]->(ra:ResultadoAprendizaje)
RETURN a.nombre, ra.codigo, type(r), r.origen;
```

**Estrategia de proyección y fallback:**

1. `GraphProjector.project(student_id)` se invoca tras cambios relevantes (experiencia, evidencia, competencia, objetivo, inferencia, matrícula). Es idempotente: borra el subgrafo del estudiante y lo recrea en una transacción, subiendo `version_proyectada`.
2. Los nodos globales (asignaturas, competencias, relaciones del catálogo) se cargan con `MERGE` por `id` al arrancar (`rebuild-graph`).
3. `GraphProvider.get_map(student_id, viewer)`:
   - Si `viewer` es mentor → siempre `SqliteGraphProvider` sobre el `MentorView`.
   - Si `GRAPH_BACKEND=neo4j` y Neo4j responde y `version_proyectada == graph_version` → Neo4j.
   - En cualquier otro caso → `SqliteGraphProvider` y `meta.backend = 'sqlite'`.
4. El contrato de salida (`GraphOut`) es idéntico en ambos backends, y se verifica con pruebas de contrato.
5. Un fallo del proyector nunca falla la operación de usuario: se marca `estado='obsoleto'` en `grafo_proyeccion_estado` y se registra.

### Datos semilla

- **Separación (RN-23):** ficheros y cargadores distintos:
  - `seeds/catalogo_real/` (grado, asignaturas, resultados de aprendizaje globales, resultados de asignatura, relaciones documentadas y fuentes F1-F4): `origen_dato='catalogo_oficial'`, con URL, versión académica y fecha de consulta. Se genera a partir del inventario verificado del **Anexo A**.
  - `seeds/sintetico/` (usuarios, asignaciones, matrículas, experiencias, evidencias, objetivos, etc.): `origen_dato='expediente_sintetico'`, nombres ficticios y `es_sintetico=1`.
  - `seeds/prototipo/` (taxonomía de competencias y reglas de inferencia): `ambito='prototipo'`, rotulada no oficial.
- **Catálogo real:** se cargan las 34 asignaturas de 1º a 3º curso (180 ECTS) con código, curso, cuatrimestre, ECTS, tipología e idioma verificados (A.1); los 25 resultados globales verificados y COMP1 como `pendiente_de_verificar` (A.2); y las relaciones documentadas de 1º y 2º curso con la guía docente como fuente y `metodo_vinculo='texto_identico'` (A.3). Las asignaturas solo listadas en F4 se cargan solo con nombre e idioma; código, curso, ECTS y tipología quedan `NULL` y `pendiente_de_verificar`. No se completan por analogía con otros grados presentes en F1.
- **Comprobación automática previa (obligatoria):** el seed incluye un verificador que reconstruye el inventario (asignaturas, resultados globales y relaciones) extrayendo el texto de F1, F2 y F3, y lo compara con los ficheros de seed. Si hay diferencias, la carga falla y no se dan los datos por buenos. Las relaciones de 8822 y 8825 se marcan `revision_manual=1` hasta su comprobación manual, y se aplica la misma salvedad al texto de los resultados propios de 8805 y 8807 cargados desde sus guías.
- **Coherencia de expedientes (RN-23):** los créditos de cada matrícula sintética coinciden con el ECTS verificado de su asignatura (comprobación automática, P18); si la asignatura no tiene ECTS verificados, los créditos se marcan `provisional_sintetico`. Los créditos superados de un expediente son la suma de sus matrículas, por lo que son siempre múltiplos de 3.
- **Pruebas de humo del seed:** ninguna tabla de catálogo contiene filas sintéticas y viceversa; ninguna asignatura tiene ECTS sin estado `verificado`; toda relación `documentada` tiene guía de esa asignatura como fuente.
- **Personas sintéticas (cubren Esc. A-G):**

| Persona | Rol | Escenario |
|---|---|---|
| Estudiante A "Lucía" | estudiante | A: 60 créditos (1º curso completo, composición sugerida), nota media 7.5, 12 h/semana, tardes, carga alta |
| Estudiante B "Marcos" | estudiante | A: 66 créditos (1º curso completo más Estadística II, composición sugerida), nota media 7.3, 4 h/semana, fines de semana, carga baja |
| Estudiante C "Sofía" | estudiante | B: pasa de 10 h (2024-01-15) a 3 h (2024-09-10); tiene 3 experiencias, 5 acreditadas |
| Estudiante D "Daniel" | estudiante | C: inferencia "Gestión_de_proyectos" pendiente que rechaza |
| Estudiante E "Elena" | estudiante | F: solo expediente (nota 7.0, 30 créditos, p. ej. 8800, 8801, 8802, 8803, 8804 y 8820; sin perfil) |
| Estudiante F "Pablo" | estudiante | G: "Desarrollo_Web" inferida baja, y luego añade bootcamp |
| Estudiante G "Irene" | estudiante | D: necesidades funcionales seleccionadas del catálogo |
| Mentor 1 | mentor | E: asignado a A, C, D, E, F, G |
| Mentor 2 | mentor | E: asignado solo a B; sirve para probar acceso denegado a A |

  Nota: las matrículas sintéticas solo usan asignaturas de 1º a 3º curso (ECTS verificados). Los créditos y notas medias son datos ficticios coherentes con el catálogo.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Alcance: las propiedades se aplican a la lógica pura y a servicios con persistencia en memoria (autorización, filtrado de privacidad, motor de inferencia, historial, catálogo y seed). No se usan para la UI, el diseño visual ni la conexión a Neo4j (pruebas de ejemplo e integración). Tras la reflexión de propiedades se fusionaron las redundantes (revocación en autorización, aprobar y evidencia de experiencia en una sola propiedad de acreditación, filtros y semestres derivados, necesidades del catálogo y no influencia) y se retiró la propiedad basada en términos de diagnóstico. La reapertura de inferencias rechazadas se verifica con pruebas de ejemplo.

### Property 1: Autorización por rol y asignación

*For any* conjunto de usuarios, asignaciones (con secuencias de activación y desactivación) y petición de un mentor sobre un estudiante, la petición se permite si y solo si existe una asignación activa en ese momento entre ambos, incluida la petición inmediatamente posterior a desactivarla; y *for any* estudiante, solo puede acceder a su propio perfil.

**Validates: Requirements 1.1, 1.2, 1.3, 1.5, 20.1, 20.2, 20.5, 23.1, 23.4**

### Property 2: Denegación indistinguible

*For any* mentor y *for any* estudiante sin asignación activa con él, la respuesta (código de estado, cuerpo y cabeceras) es idéntica a la obtenida al solicitar un identificador de estudiante inexistente, y se registra un intento denegado.

**Validates: Requirements 20.3, 23.2, 23.3**

### Property 3: Visibilidad por categoría opcional

*For any* perfil de estudiante y *for any* configuración de visibilidad de las cuatro categorías opcionales (contexto_disponibilidad, preferencias_aprendizaje, necesidades_funcionales, intereses), la vista del mentor contiene los datos de una categoría si y solo si su visibilidad está activada, y por defecto no contiene ninguna.

**Validates: Requirements 21.2, 21.5, 22.6, 27.2, 27.3, 27.4, 27.5, 27.6**

### Property 4: Coherencia de la vista "Qué ve mi mentor"

*For any* perfil y configuración de visibilidad, la vista que el estudiante obtiene en `/me/mentor-view` es igual a la respuesta que recibe el mentor asignado.

**Validates: Requirements 19.1, 19.2, 19.3, 19.4**

### Property 5: Fortalezas del mentor

*For any* perfil, las fortalezas que ve el mentor son exactamente el conjunto de competencias acreditadas más inferidas confirmadas, cada una etiquetada con su estado, y nunca incluyen competencias declaradas, inferidas pendientes ni rechazadas.

**Validates: Requirements 21.2, 22.1, 22.5**

### Property 6: Completitud de toda inferencia y vacío sin evidencias

*For any* conjunto de hechos, toda competencia inferida producida por el motor tiene explicación no vacía, Grado_Confianza en {alto, medio, bajo}, estado de confirmación, al menos una evidencia sustentante y ningún Nivel_Dominio; y si no existen experiencias, evidencias ni asignaturas aprobadas, el motor no produce competencias y el mapa no contiene nodos de competencia.

**Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.7, 6.8, 15.5, 24.2**

### Property 7: Determinismo e idempotencia del motor

*For any* conjunto de hechos y reglas, evaluar dos veces da el mismo resultado, y reaplicar la evaluación sobre su propio resultado no modifica el estado.

**Validates: Requirements 6.1, 6.3**

### Property 8: Rechazadas fuera del mapa y de las fortalezas

*For any* perfil con inferencias rechazadas, ninguna competencia rechazada aparece en el mapa del estudiante ni del mentor, ni en las fortalezas.

**Validates: Requirements 7.3, 15.3, 22.5**

### Property 9: Solo la evidencia de competencia acredita

*For any* conjunto de evidencias de experiencia, evidencias académicas (matrículas aprobadas con cualquier nota), confirmaciones de inferencias y autoevaluaciones de resultados de aprendizaje, ninguna competencia pasa a `acreditada` si no existe una evidencia de tipo `de_competencia` que la certifique, y ninguna autoevaluación crea una acreditación ni una inferencia confirmada.

**Validates: Requirements 5.1, 5.3, 5.6, 5.7, 30.6, 30.7, 30.8, 3.7**

### Property 10: Clasificación de la experiencia y efecto de la verificación

*For any* experiencia, es `verificada` si y solo si tiene al menos una evidencia de tipo `de_experiencia` que confirma la actividad; y *for any* inferencia relacionada, añadir esa evidencia no reduce su Grado_Confianza y no la convierte en `acreditada`.

**Validates: Requirements 3.4, 3.5, 6.9**

### Property 11: Historial temporal acotado

*For any* secuencia de actualizaciones de información temporal (intereses, objetivos, disponibilidad, preferencias), el historial del dato conserva como máximo 24 versiones anteriores, con su fecha, las más recientes, y la información estable (expediente, experiencias, acreditadas) permanece idéntica.

**Validates: Requirements 14.1, 14.2, 14.3, 14.4, 8.2**

### Property 12: Sin valor anterior en datos estables y necesidades funcionales

*For any* modificación de una experiencia, una competencia declarada o una necesidad funcional, el valor anterior no se conserva en ninguna tabla activa de historial y solo se registra fecha, categoría y usuario de la modificación.

**Validates: Requirements 8.1, 13.6, 14.7**

### Property 13: Sin contenido tras eliminar

*For any* dato opcional (incluidos los intereses) con cualquier número de versiones previas, tras eliminarlo no existe su contenido ni el de sus versiones en ninguna tabla activa ni en ninguna respuesta de la API, y solo queda un registro con fecha, categoría y usuario.

**Validates: Requirements 8.5, 14.6, 18.4, 18.5**

### Property 14: Necesidades funcionales solo del catálogo y sin influencia

*For any* código que no pertenezca al catálogo cerrado, el registro de necesidades funcionales es rechazado; las necesidades almacenadas siempre pertenecen al catálogo; y *for any* perfil, el resultado del motor de inferencia y el mapa son idénticos con o sin necesidades funcionales registradas.

**Validates: Requirements 13.1, 13.2, 25.1, 25.2, 25.3**

### Property 15: Trazabilidad en todo dato

*For any* dato de perfil devuelto por la API del estudiante, incluye origen (catálogo oficial, expediente sintético, declarado, autoevaluado o inferido) y fecha de creación; si es inferido, incluye explicación y estado de confirmación.

**Validates: Requirements 17.1, 17.2, 17.4, 2.2**

### Property 16: Datos académicos oficiales inmutables

*For any* intento del estudiante de modificar matrículas, notas o catálogo, la operación es rechazada y los datos no cambian.

**Validates: Requirements 8.4**

### Property 17: Semestres derivados y filtros del catálogo

*For any* asignatura con curso y cuatrimestre verificados, `semestre_inicio` es (curso-1)×2 + cuatrimestre (o (curso-1)×2 + 1 si es anual) y `semestre_fin` es el mismo valor (o (curso-1)×2 + 2 si es anual); y *for any* combinación de filtros por grado, curso, cuatrimestre, semestre y tipología, todas las asignaturas devueltas cumplen todos los filtros y no se omite ninguna que los cumpla.

**Validates: Requirements 29.2, 29.11**

### Property 18: Coherencia de créditos del expediente sintético

*For any* matrícula del expediente sintético, si el ECTS de su asignatura está verificado en el catálogo, los créditos de la matrícula coinciden con ese ECTS; en otro caso, los créditos están marcados `provisional_sintetico`.

**Validates: Requirements 2.5, 2.6**

### Property 19: Relaciones documentadas con fuente específica

*For any* relación asignatura-resultado de aprendizaje, es `documentada` solo si tiene como fuente la guía docente de esa misma asignatura y un método de vínculo registrado; toda relación de una asignatura o evidencia con una competencia de la taxonomía del prototipo es `inferida`; y no existe ninguna relación `documentada` para asignaturas sin guía docente verificada.

**Validates: Requirements 29.9, 30.2, 30.3, 30.4, 30.5**

### Property 20: Conflictos solo entre afirmaciones comparables

*For any* conjunto de afirmaciones sobre una misma competencia (declarada, acreditada, inferida), existe conflicto si y solo si hay una afirmación declarada y otra acreditada, ambas con Nivel_Dominio, y esos niveles son incompatibles; una inferida sin nivel nunca genera conflicto, y ambas afirmaciones permanecen visibles.

**Validates: Requirements 22.4**

### Property 21: Contrato del grafo entre backends

*For any* perfil, el grafo construido por `SqliteGraphProvider` y el proyectado por Neo4j (cuando está disponible) contienen los mismos nodos y aristas, distinguen relaciones documentadas de inferidas y no contienen ninguna competencia rechazada.

**Validates: Requirements 15.1, 15.3, 30.1, 30.2**

## Error Handling

- **Formato de error uniforme** descrito en la API. Los errores 422 por código fuera del catálogo cerrado de necesidades devuelven un mensaje neutro.
- **Estados vacíos ("información insuficiente"):**
  - La API distingue **ausencia de datos** (`meta.estado = 'sin_datos'`) de **vacío voluntario** (`meta.estado = 'omitido_por_estudiante'`) (REQ-24 AC4). Se guarda `omitido_en` cuando el estudiante pulsa "Omitir".
  - El mapa y los resúmenes devuelven `vacio: true` y un mensaje que indica qué se puede aportar, sin presión.
  - Nunca se generan fortalezas, debilidades ni competencias sin evidencias.
- **Mentor sin asignación:** respuesta genérica idéntica a la de un perfil inexistente (mismo código, cuerpo y cabeceras), sin mensaje explicativo diferenciado; intento registrado en `acceso_mentor_log`.
- **Neo4j no disponible:** fallback silencioso a SQLite, con indicador discreto en `meta.backend` (solo visible en modo desarrollo). Nunca provoca error al usuario.
- **Conflictos de estado:** confirmar o rechazar una inferencia ya resuelta devuelve `409`.
- **Concurrencia:** cada operación de escritura usa una transacción única; las eliminaciones de opcionales son atómicas (borrado + historial + registro mínimo).
- **Token:** expirado o inválido → `401`; el frontend vuelve al selector de persona.
- **Observabilidad mínima:** logs estructurados (JSON) con `request_id`, ruta, usuario y rol, resultado. Logs de auditoría en `acceso_mentor_log`. **Los logs nunca contienen contenido de datos opcionales ni títulos libres de experiencias, intereses u objetivos.** Un endpoint `/health` indica estado de SQLite y de Neo4j.

## Testing Strategy

### Enfoque dual y priorización

- **Pruebas de ejemplo (pytest):** dominio, servicios, reglas del motor con casos concretos (Escenario G como caso de oro), permisos con la matriz, validaciones y formularios.
- **Pruebas de propiedades (Hypothesis):** las propiedades 1 a 21. Cada una se implementa con **una única prueba** de Hypothesis, con mínimo **100 iteraciones** (`settings(max_examples=100)`), usando SQLite en memoria y estrategias generadoras de perfiles, asignaciones, visibilidades y secuencias de eventos. Etiqueta en cada prueba: `Feature: ufv-perfil-estudiante, Property {n}: {texto}`.
- No se implementa PBT desde cero: se usa **Hypothesis**.
- La estrategia es amplia pero **priorizada** para poder terminar el prototipo:

| Nivel | Alcance | Obligatoriedad |
|---|---|---|
| **P0** | Privacidad y visibilidad por categoría (cuatro categorías), separación de roles y respuesta uniforme, eliminación y purga de historial, inferencias (determinismo, explicación, confianza, rechazadas fuera, evidencia de experiencia no acredita, aprobar no acredita), procedencia, coherencia de seed (créditos y relaciones documentadas con fuente) | Imprescindible para el MVP, automatizado |
| **P1** | Contrato de API, historial de 24 versiones, conflictos, grafo con y sin Neo4j, filtros de catálogo | Deseable, automatizado |
| **P2** | Pruebas de frontend (Vitest) y e2e (Playwright) de los escenarios A-G | Opcional si hay tiempo |

### Dónde NO se usa PBT

- UI y estilos (React): pruebas de ejemplo y snapshots.
- Neo4j real: pruebas de integración con 1-3 ejemplos (con y sin Neo4j).
- Seed y configuración: pruebas de humo y verificación contra fuentes.
- Visual del mapa: revisión manual y capturas e2e.
- Reglas de no etiquetado negativo y de ausencia de campo de texto libre en necesidades: prueba de contrato de ejemplo.

### Pruebas por capa

- **Backend (pytest):** dominio, inferencia (reglas, puntuación, umbrales, explicaciones), autorización y privacidad, servicios de historial y eliminación. Ejemplos de oro: Escenarios C, E y G a nivel de servicio y API (P0).
- **Verificación de seed (P0):** (1) reconstruir el inventario del Anexo A desde F1-F3 y compararlo con el seed; (2) los créditos de cada matrícula coinciden con el ECTS verificado de su asignatura, o están marcados `provisional_sintetico`; (3) toda relación `documentada` tiene `fuente_id` de la guía de esa misma asignatura y `metodo_vinculo`; (4) ninguna asignatura tiene ECTS sin estado `verificado`; (5) ningún dato sintético en tablas de catálogo y viceversa.
- **API (FastAPI `TestClient`, P1):** contratos de endpoints, códigos de error, respuesta uniforme del mentor (mismo código, cuerpo y cabeceras), formato de error y ausencia de etiquetas negativas de disponibilidad.
- **Contrato del grafo (P1):** el mismo conjunto de casos contra `SqliteGraphProvider` y, si hay Neo4j, `Neo4jGraphProvider` (se salta con `pytest.mark.skipif`). Se prueba el fallback con Neo4j caído (simulado).
- **Frontend (Vitest + React Testing Library, P2):** `DataPurposeCard` precede a los campos opcionales, estados vacíos, leyenda y panel de detalle, botones confirmar/rechazar solo en inferidas pendientes, ausencia de acciones en modo mentor.
- **E2E (Playwright, P2):** un recorrido por escenario A-G si hay tiempo. Los escenarios C, E y G ya están cubiertos a nivel de API en P0.

### Trazabilidad requisitos → pruebas (resumen)

| Requisitos | Pruebas | Prioridad |
|---|---|---|
| REQ-01, 20, 23 | P1, P2; API; ejemplo Escenario E | P0 |
| REQ-02, 29 | P16, P17, P18, P19; verificación de seed | P0 (P17: P1) |
| REQ-03, 05 | P9, P10 | P0 |
| REQ-06, 07 | P6, P7, P8; ejemplo Escenarios C y G | P0 |
| REQ-08, 18 | P12, P13, P16 | P0 |
| REQ-14, 16 | P11; ejemplo Escenario B | P1 |
| REQ-09, 10, 11, 12 | Validación de enums; API; P3 y P13 para intereses | P0 / P1 |
| REQ-13, 25 | P14; contrato de catálogo cerrado | P0 |
| REQ-15, 30 | P8, P19, P21; UI mapa | P0 (P21: P1; UI: P2) |
| REQ-17 | P15 | P0 |
| REQ-19, 21, 22, 27 | P3, P4, P5, P20 | P0 (P20: P1) |
| REQ-24 | P6 | P0 |
| REQ-26 | Contrato de etiquetas | P1 |
| REQ-28 | Humo de catálogo de finalidades; UI | P1 / P2 |

### Estructura del repositorio

```
saturno_academy/
  backend/
    app/
      main.py
      api/v1/            # routers: auth, catalog, student, mentor
      core/              # config, seguridad, errores
      auth/              # token demo, dependencias de rol
      privacy/           # PrivacyFilter
      services/          # dominio
      inference/         # motor puro y reglas
      graph/             # GraphProvider, Sqlite, Neo4j, GraphProjector
      repositories/      # SQL parametrizado
      db/                # esquema y migraciones
    tests/               # unit, properties (Hypothesis), api, graph_contract
  frontend/
    src/                 # pages, components (GraphCanvas, DataPurposeCard), api, styles
    tests/               # Vitest + RTL
    e2e/                 # Playwright
  seeds/
    catalogo_real/
    sintetico/
    prototipo/
  tools/                 # verificador del catálogo: reconstruye el Anexo A desde F1-F3 y lo compara con el seed
  docs/                  # fuentes, decisiones, notas del catálogo
  docker-compose.neo4j.yml   # opcional
  .env.example
```

**Configuración local (descrita):** backend con entorno virtual de Python y `uvicorn`; frontend con `npm` y Vite; un comando de seed crea la BD SQLite desde `seeds/`. Variables de entorno: `DATABASE_URL` (ruta SQLite), `JWT_SECRET`, `DEMO_MODE`, `GRAPH_BACKEND` (`sqlite` por defecto o `neo4j`), `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `VITE_API_URL`. **Modo sin Neo4j:** es el predeterminado; no hay que instalar nada adicional. Con `GRAPH_BACKEND=neo4j` y el `docker-compose` opcional se activa la proyección.

## Matriz de trazabilidad requisitos → diseño

| REQ | Componentes / endpoints | Pantallas | Pruebas |
|---|---|---|---|
| 01 Control de acceso | Auth, `require_*`, matriz; verificación en backend en cada petición | Inicio, rutas protegidas | P1; API (P0) |
| 02 Información académica | `/me/academic`, `matricula`, `creditos_estado` | Trayectoria | P16, P18 |
| 03 Experiencias | `/me/experiences`, `evidencia` | Experiencias | P10 |
| 04 Competencias declaradas | `/me/competencies/declared` | Mapa, Experiencias | API |
| 05 Acreditadas | `acreditacion`, solo evidencia `de_competencia`; `/me/competencies/accredited` | Mapa | P9 |
| 06 Inferencia explicable | Motor, `inferencia_evidencia`, Grado_Confianza (sin nivel) | Mapa (panel) | P6, P7, P10 |
| 07 Confirmar/rechazar | `/confirm`, `/reject`, `inferencia_evento` | Mapa (panel) | P8 |
| 08 Corrección de datos | `registro_modificacion`, PUT/DELETE, política de retención | Formularios | P12, P13, P16 |
| 09 Intereses | `/me/interests`, categoría opcional `intereses` | Intereses y objetivos | P3, P11, P13 |
| 10 Objetivos | `/me/goals`, `objetivo_competencia` | Intereses y objetivos, Mapa | API |
| 11 Disponibilidad | `/me/availability` | Contexto | Validación |
| 12 Preferencias | `/me/learning-preferences` | Contexto | Validación |
| 13 Necesidades funcionales | `catalogo_necesidad` (catálogo cerrado, sin texto libre) | Contexto | P12, P14 |
| 14 Información temporal | `historial_version` (máximo 24 versiones) | Evolución | P11 |
| 15 Mapa | `GraphProvider`, `/me/map` | Mapa | P6, P8, P21 |
| 16 Evolución | `/me/timeline` | Evolución | Ejemplos B |
| 17 Trazabilidad | `/me/provenance`, `DataItemMeta` (origen de cinco valores) | Origen de cada dato | P15 |
| 18 Información opcional | Omitir/eliminar, `registro_eliminacion` | Contexto | P13 |
| 19 Transparencia mentor | `/me/mentor-view`, `PrivacyFilter` (cuatro categorías) | Privacidad | P3, P4 |
| 20 Acceso del mentor | `acceso_mentor_log`, `require_mentor_for`, respuesta uniforme | Mentor | P1, P2 |
| 21 Resumen | `/mentor/students/{id}/summary` (incluye intereses si visibles) | Resumen | P3, P5 |
| 22 Fortalezas | `/mentor/.../strengths`, `conflicto_competencia` | Desarrollo | P5, P20 |
| 23 Restricción | Respuesta uniforme, revocación inmediata | Mentor | P1, P2 |
| 24 Información insuficiente | `meta.estado`, estados vacíos | Todas | P6 |
| 25 No discriminación | Aislamiento del motor | Contexto | P14 |
| 26 Contextos equivalentes | Serialización neutra | Resumen mentor | Contrato de etiquetas |
| 27 Visibilidad | `visibilidad_categoria` (cuatro categorías), `/me/visibility` | Privacidad | P3 |
| 28 Finalidad | `catalogo_finalidad_dato` (cuatro categorías), `DataPurposeCard` | Contexto, Intereses | Humo, UI |
| 29 Catálogo | `/catalog/*`, `asignatura`, `resultado_aprendizaje`, `resultado_asignatura`, Anexo A | Trayectoria | P17, P19; verificación de seed |
| 30 Asignaturas-competencias | `relacion_asignatura_resultado`, `autoevaluacion_resultado`, `asignatura_competencia` | Mapa, Trayectoria | P9, P19, P21 |

## Riesgos, supuestos y preguntas abiertas

### Riesgos

- **Catálogo parcialmente verificado:** 1º a 3º curso (34 asignaturas, 180 ECTS) y 25 de los 26 resultados globales esperados están verificados (Anexo A). El 4º curso, las optativas, Prácticas Académicas Externas, Proyecto Fin de Grado y las Actividades Formativas Complementarias solo constan por nombre en F4. Mitigación: estados de verificación por campo, ningún dato se completa por analogía con otros grados, y la UI muestra "Pendiente de verificar".
- **Relaciones documentadas solo en 1º y 2º curso:** las guías docentes F3 no están disponibles para 3º curso. Las relaciones de 3º, 4º y optativas con resultados globales no se cargan como `documentada`. La demo de RN-25 se apoya en las 23 asignaturas de 1º y 2º curso (Anexo A.3).
- **Extracción de PDF propia:** los datos del Anexo A se obtuvieron con un extractor basado en la biblioteca estándar de Python. Mitigación: el seed incluye una comprobación automática que reconstruye el inventario desde las fuentes y lo compara antes de aceptarlo. Las frases de 8822 y 8825 (cabecera de página intercalada) llevan `revision_manual = 1`.
- **Atribución del 3º curso por maquetación:** el plan F1 no tiene guía docente que lo confirme. Se registra `curso_atribucion = 'maquetacion_plan'`.
- **Confusión catálogo oficial frente a taxonomía del prototipo:** la taxonomía de competencias no es oficial. Mitigación: rótulo permanente en UI y API, relaciones hacia ella siempre `inferida`, y separación de tablas (`competencia` frente a `resultado_aprendizaje`).
- **Borrado no absoluto:** el prototipo no garantiza la eliminación de copias de seguridad, ficheros exportados ni restos físicos en SQLite/WAL (RN-26). Mitigación de mejor esfuerzo descrita en la política de historial y eliminación.
- **Texto libre sin filtro por palabras clave:** títulos de experiencias, intereses y objetivos no se filtran (REQ-13 AC7). Riesgo: un estudiante podría escribir datos sensibles en texto libre. Mitigación: finalidad visible antes del campo, aviso de que no hace falta indicar diagnósticos, y visibilidad de intereses desactivada por defecto. La protección principal para necesidades de apoyo es el catálogo cerrado.
- **Neo4j:** dependencia opcional; solo se implementa si no pone en riesgo terminar el prototipo. Con dos almacenes puede haber divergencia; se mitiga con proyección unidireccional, versión y fallback a SQLite.
- **Versión académica:** el plan 2025-2026 es el más reciente localizado y puede cambiar. Se guardan `version_academica` y fecha de consulta.
- **Tiempo de demo:** el mapa y los escenarios A-G son el núcleo; las demás pantallas pueden simplificarse.

### Supuestos

- Un mentor tiene varias asignaciones y un estudiante puede tener uno o más mentores; la visibilidad es por estudiante y se aplica a todos sus mentores asignados.
- Las evidencias se simulan: se guarda metadato, no el archivo. Las evidencias `de_competencia` del prototipo son sintéticas.
- El expediente sintético es de solo lectura para el estudiante.
- Los criterios de puntuación y umbrales del motor de inferencia son decisiones del prototipo, documentadas y configurables, sin pretensión de validez psicométrica.
- El seed no genera relaciones inferidas entre asignaturas y resultados globales; el mecanismo existe en el modelo, pero no se cargan datos por analogía.
- Neo4j no es necesario para ningún requisito. Streamlit, AWS y servicios de IA externos quedan descartados.

### Preguntas abiertas

1. **COMP1:** no localizado en F2; permanece `pendiente_de_verificar` contra el PDF.
2. **Guías docentes de 3º, 4º y optativas:** no verificadas con el patrón F3, por lo que no hay relaciones documentadas para ellas.
3. **Atribución del 3º curso:** basada en la maquetación de F1, sin confirmación por guía.
4. **4º curso y optativas:** código, curso, ECTS y tipología siguen pendientes de verificar. No se infieren los 60 ECTS restantes hasta 240 aunque la resta sea posible.
5. **Texto de 8822 y 8825:** hay que verificar manualmente las coincidencias de texto por la cabecera intercalada en la extracción.
6. **Modo de extracción de PDF:** la extracción propia no es una fuente oficial. Conviene contrastar una muestra manualmente contra los PDF.
7. **Versión académica más reciente:** no se ha confirmado que 2025-2026 sea la última versión publicada.
8. **Versión académica de registros solo F4:** F4 no indica versión del plan; REQ-29 AC6 la pide por registro. Se propone registrar fecha de consulta y marcar la versión `pendiente_de_verificar`.
9. **Resultados propios de asignatura:** el Anexo A solo incluye como ejemplo los de 8826. Los de 8805, 8807 y las demás guías de 1º y 2º curso deben cargarse desde el seed verificado.
10. **REQ-29 AC2 frente a REQ-29 AC5:** AC2 pide `semestre` derivado; para asignaturas anuales el diseño usa `semestre_inicio` y `semestre_fin`, y REQ-29 AC11 se interpreta como que una anual coincide con cualquiera de sus dos semestres. Conviene confirmarlo en requirements.md.
11. **Glosario `Semestre_Derivado`:** el glosario lo define como un único valor; el diseño lo extiende a rango para las anuales. Propuesta de ajuste de redacción en requirements.md.

## Fuera de alcance (recordatorio) y evolución futura

Fuera de alcance: recomendador de asignaturas o microcredenciales, itinerarios personalizados, optimización de horarios, chatbot, predicción de abandono o éxito, detección de estrés o salud mental, gestión de matrícula y calificaciones, integración real con sistemas UFV, notificaciones, mensajería estudiante-mentor, gestión de asignaciones, **AWS**, Streamlit, servicios de IA externos, garantía de borrado de copias de seguridad o exportaciones (RN-26) y otros grados distintos al piloto.

Notas de evolución: almacenamiento de evidencias en S3 (sustituyendo `archivo_ref` local), Neo4j como almacén de lectura principal al crecer el catálogo, localización de guías docentes de 3º, 4º y optativas para documentar más relaciones, verificación de los datos pendientes del 4º curso, otros grados de la UFV, y consumo de los datos estructurados (disponibilidad, necesidades, preferencias) por los Sistemas 02-04 sin que Sistema 01 genere recomendaciones.

## Anexo A: inventario verificado del catálogo UFV

### Fuentes y método de verificación

- **F1, Plan de estudios 2025-2026 (grupo GIA3):** https://cdn-omnicanal-prod.ufv.es/PLANES_DE_ESTUDIOS_PARA_MATRICULA_CURSO_2526_48c720c79c.pdf
- **F2, Resultados de aprendizaje del grado (marzo de 2023):** https://notas.ufv.es/documentos/resultados_aprendizaje_inteligencia.pdf
- **F3, Guías docentes por asignatura:** https://notas.ufv.es/documentos/gd/{codigo}_p.pdf (disponibles para 1º y 2º curso, no para 3º)
- **F4, Páginas del grado:** https://www.ufv.es/estudiar-grado-ingenieria-inteligencia-artificial-madrid/ y https://estudiargrados.ufv.es/ingenieria-de-sistemas-de-inteligencia-artificial/ (nombres de asignaturas, 240 ECTS, 4 años, presencial, castellano)
- **Método:** texto extraído de los PDF con un extractor propio de la biblioteca estándar de Python, porque los PDF no son legibles con la herramienta web. El seed debe incluir una comprobación automática que reconstruya y compare estos datos contra las fuentes antes de darlos por buenos.
- **Atribución de curso:** 1º y 2º curso confirmados por el campo "Curso" de las guías F3. El 3º curso se atribuye por la maquetación del plan F1 (tabla de 60 ECTS bajo "Tercer curso, quinto y sexto semestre"), sin confirmación por guía.
- **Semestre derivado** = (curso-1)×2 + cuatrimestre. Las asignaturas "Anual" abarcan dos semestres (`semestre_inicio` y `semestre_fin`).

### A.1 Asignaturas verificadas

Leyenda: FB = Formación Básica, OB = Obligatoria, ES = castellano, EN = inglés. Cuatrimestre: 1º, 2º o Anual.

**Curso 1 (60 ECTS)**

| Código | Asignatura | Cuatrimestre | ECTS | Tipología | Idioma |
|---|---|---|---|---|---|
| 8800 | Álgebra | 1º | 6 | FB | ES |
| 8801 | Cálculo | 1º | 6 | FB | ES |
| 8802 | Programación | 1º | 6 | FB | ES |
| 8803 | Estadística I | 1º | 6 | FB | ES |
| 8804 | Lógica y Pensamiento Crítico | 1º | 3 | OB | ES |
| 8805 | Gestión del Conocimiento y Habilidades de la Persona | Anual | 6 | OB | ES |
| 8806 | Matemática Discreta | 2º | 6 | FB | ES |
| 8807 | Álgebra y Cálculo Avanzados | 2º | 6 | FB | ES |
| 8808 | Estructura de Datos | 2º | 6 | FB | ES |
| 8809 | Lógica para la Inteligencia Artificial | 2º | 6 | OB | ES |
| 8820 | Fundamentos de Inteligencia Artificial | 2º | 3 | OB | ES |

**Curso 2 (60 ECTS)**

| Código | Asignatura | Cuatrimestre | ECTS | Tipología | Idioma |
|---|---|---|---|---|---|
| 8821 | Estadística II | 1º | 6 | FB | ES |
| 8822 | Algoritmia | 1º | 6 | FB | ES |
| 8823 | Bases de Datos | 1º | 6 | OB | ES |
| 8824 | Neurociencia Cognitiva e Inteligencia Artificial | 1º | 3 | OB | ES |
| 8826 | Aprendizaje Automático I | 1º | 6 | OB | ES |
| 8825 | Sistemas Basados en el Conocimiento | 2º | 3 | OB | ES |
| 8827 | Antropología y Responsabilidad Social | Anual | 6 | OB | ES |
| 8828 | Complejidad Computacional | 2º | 6 | FB | ES |
| 8829 | Arquitectura HW para Inteligencia Artificial | 2º | 6 | OB | ES |
| 8845 | Proyecto Integrador de Inteligencia Artificial I | 2º | 3 | OB | ES |
| 8846 | Redes Neuronales | 2º | 6 | OB | ES |
| 8847 | Empresa y Transformación Digital | 2º | 3 | OB | ES |

**Curso 3 (60 ECTS, atribución por maquetación del plan F1)**

| Código | Asignatura | Cuatrimestre | ECTS | Tipología | Idioma |
|---|---|---|---|---|---|
| 8848 | Bases de Datos Avanzadas | 1º | 6 | OB | EN |
| 8849 | Redes, Infraestructura y Servicios Cloud | 1º | 6 | OB | EN |
| 8859 | Aprendizaje Automático II | 1º | 6 | OB | EN |
| 8874 | Algoritmos de Búsqueda | 1º | 6 | OB | ES |
| 8875 | Deep Learning | 1º | 6 | OB | EN |
| 8876 | Análisis, Etiquetado y Preprocesamiento de Datos | 2º | 6 | OB | EN |
| 8877 | Ciberseguridad | 2º | 3 | OB | ES |
| 8878 | Proyecto Integrador de Inteligencia Artificial II | 2º | 3 | OB | EN |
| 8879 | Señales y Datos Temporales | 2º | 6 | OB | ES |
| 8880 | Ingeniería y Gestión de Proyectos de Inteligencia Artificial | 2º | 6 | OB | ES |
| 8881 | Ética, Gobernanza y Política de Inteligencia Artificial | 2º | 6 | OB | ES |

Total verificado de 1º a 3º curso: 34 asignaturas y 180 ECTS. El contraste del plan F1 con las guías F3 en las 23 asignaturas de 1º y 2º curso coincide en ECTS, tipología, curso y semestre. Ejemplo de guía (8826 Aprendizaje Automático I): Obligatoria, 6 ECTS, curso 2, tercer semestre, 150 h de dedicación, castellano.

**Solo por nombre en F4 (código, curso, ECTS y tipología `pendiente_de_verificar`; no se rellenan por analogía con otros grados presentes en F1).** El plan F1 2025-2026 no incluye 4º curso.

- Con marca de inglés: Procesamiento de Lenguaje Natural; Procesamiento de Imagen y Visión Artificial; Inteligencia Artificial as a Service; Emprendimiento e Innovación de Empresas de Inteligencia Artificial; Implantación de Sistemas de Inteligencia Artificial.
- Sin marca de idioma verificada: Horizontes de la Ciencia y la Tecnología; Prácticas Académicas Externas; Proyecto Fin de Grado; Optatividad I; Optatividad II.
- Optativas y AFC: Visualización de Datos y de la Información; Aplicación Inteligencia Artificial a la Biotecnología y Digital Health; Procesamiento Avanzado de Lenguaje Natural; Computación Cuántica e Inteligencia Artificial; Arquitecturas de Sistemas Masivos de Datos; Aplicación de Inteligencia Artificial al Sector Financiero; Procesamiento de Audio; Historia de la Ciencia y la Tecnología; Actividades Formativas Complementarias I; Actividades Formativas Complementarias II.

### A.2 Resultados de aprendizaje globales oficiales (F2, marzo de 2023)

Texto literal, normalizando solo los guiones de salto de línea.

| Código | Texto |
|---|---|
| CONT1 | Describir los conceptos estadísticos y matemáticos aplicables a la modelización y resolución de problemas de Inteligencia Artificial |
| CONT2 | Reconocer las técnicas de programación y los fundamentos de algoritmia y complejidad computacional necesarios en el ámbito de la Inteligencia Artificial |
| CONT3 | Identificar las técnicas de adquisición, almacenamiento y procesamiento de datos en el contexto de la Inteligencia Artificial, así como las principales plataformas y sistemas de bases de datos |
| CONT4 | Identificar los elementos de arquitectura, las metodologías y herramientas de despliegue de soluciones de Inteligencia Artificial |
| CONT5 | Explicar los principios y características de los modelos y técnicas simbólicas y subsimbólicas fundamentales del ámbito de la Inteligencia Artificial |
| CONT6 | Describir los fundamentos éticos y antropológicos inherentes a la Inteligencia Artificial. |
| CONT7 | Enunciar los modelos de negocio y emprendimiento en el marco de las empresas basadas en la Inteligencia Artificial |
| CONT8 | Describir las fases de un proyecto de ingeniería y las metodologías y regulaciones que haya que considerar. |
| CONT9 | Relacionar los distintos ámbitos de aplicación con modelos y técnicas de Aprendizaje Automático |
| HAB1 | Aplicar de forma metodológica técnicas matemáticas, estadísticas y de programación en la solución a problemas de Inteligencia Artificial |
| HAB2 | Implementar soluciones de gestión de datos para su adquisición, almacenamiento y posterior preprocesamiento en función de los requerimientos para su uso |
| HAB3 | Diseñar arquitecturas HW/SW necesarias para el despliegue de sistemas de Inteligencia Artificial |
| HAB4 | Aplicar los modelos de Inteligencia Artificial necesarios de acuerdo con el tipo de problema. |
| HAB5 | Aplicar metodologías de desarrollo software en el diseño de soluciones a problemas de Inteligencia Artificial. |
| HAB6 | Razonar acerca de las implicaciones éticas, económicas, sociales y medioambientales que aparecen en el diseño de soluciones de Inteligencia Artificial |
| HAB7 | Elaborar un proyecto empresarial ligado a la aplicación de la inteligencia artificial. |
| HAB8 | Utilizar métodos de resolución de problemas propios de la Inteligencia Artificial con autonomía o en equipo |
| HAB9 | Determinar la idoneidad, rendimiento y complejidad computacional de los algoritmos propuestos para la resolución de un problema que requiera el uso de Inteligencia Artificial |
| COMP1 | No localizado en F2: `pendiente_de_verificar` contra el PDF (no inventar) |
| COMP2 | Realizar proyectos de ingeniería end-to-end desde el ámbito de la Inteligencia Artificial, para cubrir necesidades específicas, desde la identificación del problema hasta la puesta en servicio de la solución en un entorno de explotación. |
| COMP3 | Evaluar los desafíos éticos y el posible impacto negativo que un sistema de Inteligencia Artificial puede tener en relación con la exclusión social o el mal uso de la información. |
| COMP4 | Configurar infraestructuras de TI para la explotación de sistemas de inteligencia artificial en entornos on-site y cloud en un contexto empresarial específico. |
| COMP5 | Detectar la oportunidad para el emprendimiento y la innovación orientada al mercado aprovechando el uso de la Inteligencia Artificial |
| COMP6 | Desarrollar las diferentes actividades que como científico de datos o ingeniero de IA tiene lugar dentro de una empresa u organización. |
| COMP7 | Poner en práctica una actitud de apertura y diálogo ante la realidad y con otras personas, en búsqueda de la vedad [sic en la fuente: "verdad"] y el sentido de aquello que le rodea. |
| COMP8 | Realizar un proyecto donde integre todos los resultados de aprendizaje alcanzados a lo largo del Grado, así como su defensa oral y escrita. |

Los resultados globales no tienen relación oficial con cada asignatura por el mero hecho de pertenecer al grado.

### A.3 Relaciones asignatura → resultado global documentadas

Fuente específica: guía docente F3 de cada asignatura. Método de vínculo: `texto_identico`, porque la guía no imprime los códigos. Solo 1º y 2º curso; no hay relaciones documentadas para 3º, 4º ni optativas.

| Asignatura | Resultados globales |
|---|---|
| 8800 | CONT1, HAB1 |
| 8801 | CONT1, HAB1 |
| 8802 | CONT2, HAB1 |
| 8803 | CONT1, HAB1 |
| 8804 | CONT6, HAB6, HAB8, COMP3, COMP7 |
| 8805 | HAB6, COMP7 |
| 8806 | CONT1, HAB1 |
| 8807 | HAB1 |
| 8808 | CONT2, HAB1 |
| 8809 | CONT5, HAB1, HAB8 |
| 8820 | CONT5, HAB8 |
| 8821 | CONT1, HAB1 |
| 8822 | CONT2, HAB1 (revisión manual) |
| 8823 | CONT3, COMP4 |
| 8824 | HAB8 |
| 8825 | CONT5, HAB4 (revisión manual) |
| 8826 | CONT9, HAB4, HAB8 |
| 8827 | CONT6, HAB6, COMP3, COMP7 |
| 8828 | CONT2 |
| 8829 | HAB3 |
| 8845 | CONT8, HAB8 |
| 8846 | CONT5, HAB4, HAB5, HAB8 |
| 8847 | CONT7, HAB7, COMP5 |

**Salvedades:**

- En 8822 y 8825 la extracción del PDF intercala una cabecera de página dentro de la frase; el seed debe verificarlas manualmente (`revision_manual=1`).
- Las guías de 8805 y 8807 incluyen además resultados propios de la asignatura (no globales), que se cargan como `resultado_asignatura` desde la guía.
- Ejemplo de resultados propios de 8826: "Conoce los fundamentos del aprendizaje automático."; "Aprende a aplicar correctamente las técnicas de aprendizaje automático para obtener resultados fiables y significativos."; "Conoce las técnicas más representativas de aprendizaje no supervisado, y supervisado."; "Aplica la técnica de aprendizaje automático adecuada según sea un problema de clasificación o regresión."; "Implementa algoritmos básicos de aprendizaje automático con Python." Los propios de las demás asignaturas se cargarán desde el seed verificado.
