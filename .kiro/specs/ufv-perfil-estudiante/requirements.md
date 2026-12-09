# Requirements Document

## Introduction

El Sistema de Mapa Dinámico de Competencias y Perfil del Estudiante (Sistema 01) construye un perfil vivo que permite comprender a cada estudiante combinando información académica, experiencias, competencias, intereses, objetivos, disponibilidad real, preferencias de aprendizaje y necesidades funcionales de organización.

El sistema distingue dos roles: estudiante (control total sobre su perfil) y mentor (consulta limitada a estudiantes asignados y datos autorizados).

La idea diferencial es representar **qué sabe el estudiante, qué ha demostrado, qué quiere conseguir y bajo qué condiciones puede aprender de forma realista**, sin fabricar información ni realizar diagnósticos psicológicos.

Este sistema se centra en la gestión del perfil del estudiante y proporciona datos estructurados que futuros sistemas de personalización podrán utilizar para generar recomendaciones, itinerarios y orientación académica.

## Prototipo y Datos Sintéticos

Durante la fase de prototipo, todos los expedientes académicos, notas, créditos y demás datos académicos institucionales son sintéticos y simulan información de origen universitario. No pertenecen a estudiantes reales de la UFV ni se integran con sistemas reales de la universidad. El prototipo permite validar la funcionalidad del sistema antes de una eventual integración con sistemas institucionales reales.

## Glossary

- **Sistema_Perfil**: El sistema de mapa dinámico de competencias y perfil del estudiante
- **Estudiante**: Usuario que mantiene y controla su propio perfil
- **Mentor**: Usuario que puede consultar perfiles de estudiantes asignados con restricciones de acceso
- **Experiencia_Declarada**: Experiencia indicada por el estudiante sin evidencia que la respalde
- **Experiencia_Verificada**: Experiencia con evidencia que confirma que la actividad ocurrió (certificado de participación, carta de recomendación, etc.)
- **Competencia_Declarada**: Competencia indicada por el estudiante sin evidencia formal
- **Competencia_Acreditada**: Competencia con evidencia formal que certifica su dominio (certificado de aprovechamiento, título, nota en asignatura)
- **Competencia_Inferida**: Competencia derivada de evidencias pero no confirmada formalmente por el estudiante
- **Información_Estable**: Datos relativamente permanentes (trayectoria académica, experiencias pasadas, certificaciones)
- **Información_Temporal**: Datos que cambian frecuentemente (disponibilidad actual, carga deseada, intereses actuales)
- **Necesidad_Funcional**: Requisito práctico de organización o apoyo sin implicar diagnóstico médico o psicológico
- **Mapa_Competencias**: Visualización que relaciona experiencias → evidencias → competencias → objetivos
- **Trazabilidad**: Capacidad de rastrear origen, fecha y estado de cada dato
- **Grado_Confianza**: Indicador comprensible del nivel de solidez de una inferencia (alto/medio/bajo)
- **Asignación**: Relación formal entre un mentor y un estudiante que autoriza el acceso a información específica
- **Categoría_Opcional**: Agrupación de información opcional (contexto, preferencias, necesidades funcionales) cuya visibilidad puede controlarse independientemente

## Requirements

### Requirement 1: Control de Acceso por Rol

**User Story:** Como Estudiante o Mentor, quiero que el acceso esté separado estrictamente por roles, para que cada usuario solo pueda realizar las operaciones permitidas

**Priority:** Must

**Business Rules:** RN-01

#### Acceptance Criteria

1. WHEN un Estudiante accede al Sistema_Perfil, THE Sistema_Perfil SHALL permitir acceso completo a su propio perfil
2. WHEN un Mentor accede al Sistema_Perfil, THE Sistema_Perfil SHALL permitir acceso únicamente a perfiles de estudiantes con Asignación activa
3. WHEN un Mentor intenta acceder a un perfil sin Asignación activa, THE Sistema_Perfil SHALL denegar el acceso
4. THE Sistema_Perfil SHALL identificar el rol del usuario antes de cargar cualquier información de perfil

### Requirement 2: Consulta de Información Académica

**User Story:** Como Estudiante, quiero consultar mi información académica oficial, para conocer mi expediente, notas y créditos

**Priority:** Must

**Business Rules:** RN-02, RN-13

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante solicita su información académica, THE Sistema_Perfil SHALL mostrar expediente, notas y créditos
2. THE Sistema_Perfil SHALL distinguir visualmente los datos académicos oficiales de los datos declarados
3. WHEN no existe información académica registrada, THE Sistema_Perfil SHALL mostrar un mensaje indicando ausencia de datos sin fabricar información
4. THE Sistema_Perfil SHALL mostrar la fecha de última actualización de la información académica oficial

### Requirement 3: Registro de Experiencias

**User Story:** Como Estudiante, quiero registrar mis experiencias laborales, proyectos, voluntariado y certificaciones, para construir mi trayectoria completa

**Priority:** Must

**Business Rules:** RN-03, RN-12

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante registra una experiencia, THE Sistema_Perfil SHALL solicitar tipo (laboral/proyecto/voluntariado/certificación), descripción, fechas y evidencias opcionales
2. THE Sistema_Perfil SHALL permitir al Estudiante editar o eliminar experiencias previamente registradas
3. THE Sistema_Perfil SHALL registrar la fecha de creación y última modificación de cada experiencia
4. WHEN un Estudiante no proporciona evidencias, THE Sistema_Perfil SHALL marcar la experiencia como Experiencia_Declarada
5. WHEN un Estudiante proporciona evidencias que confirman que la actividad ocurrió, THE Sistema_Perfil SHALL marcar la experiencia como Experiencia_Verificada
6. THE Sistema_Perfil SHALL distinguir visualmente Experiencia_Declarada de Experiencia_Verificada

### Requirement 4: Gestión de Competencias Declaradas

**User Story:** Como Estudiante, quiero registrar competencias que poseo sin evidencia formal, para reflejar habilidades no certificadas

**Priority:** Must

**Business Rules:** RN-03, RN-04

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante declara una competencia, THE Sistema_Perfil SHALL registrarla como Competencia_Declarada
2. THE Sistema_Perfil SHALL distinguir visualmente las Competencia_Declarada de las Competencia_Acreditada
3. THE Sistema_Perfil SHALL permitir al Estudiante modificar o eliminar competencias declaradas
4. THE Sistema_Perfil SHALL registrar la fecha de declaración de cada Competencia_Declarada

### Requirement 5: Visualización de Competencias Acreditadas

**User Story:** Como Estudiante, quiero consultar mis competencias acreditadas, para conocer qué habilidades tengo con evidencia formal

**Priority:** Must

**Business Rules:** RN-03, RN-04

**Dependencies:** REQ-01, REQ-02

#### Acceptance Criteria

1. WHEN un Estudiante consulta competencias acreditadas, THE Sistema_Perfil SHALL mostrar únicamente Competencia_Acreditada con su evidencia formal asociada
2. THE Sistema_Perfil SHALL mostrar la fuente de acreditación (certificado de aprovechamiento, título, asignatura con nota) para cada Competencia_Acreditada
3. THE Sistema_Perfil SHALL distinguir entre evidencia de experiencia (que confirma participación) y evidencia de competencia (que certifica dominio)
4. THE Sistema_Perfil SHALL mostrar la fecha de obtención de cada Competencia_Acreditada
5. WHEN no existen competencias acreditadas, THE Sistema_Perfil SHALL mostrar un mensaje indicando ausencia sin fabricar competencias

### Requirement 6: Inferencia Explicable de Competencias

**Descripción:** El sistema infiere competencias basándose en evidencias disponibles y proporciona información transparente sobre el grado de confianza de cada inferencia.

**Priority:** Must

**Business Rules:** RN-05, RN-06, RN-20

#### Acceptance Criteria

1. WHEN el Sistema_Perfil infiere una competencia, THE Sistema_Perfil SHALL registrarla como Competencia_Inferida
2. THE Sistema_Perfil SHALL almacenar la explicación de por qué se infirió cada Competencia_Inferida
3. THE Sistema_Perfil SHALL asignar un Grado_Confianza (alto/medio/bajo) a cada Competencia_Inferida basándose en la solidez de las evidencias
4. THE Sistema_Perfil SHALL mostrar las evidencias concretas que sustentan cada inferencia
5. THE Sistema_Perfil SHALL distinguir visualmente las Competencia_Inferida de las acreditadas y declaradas
6. THE Sistema_Perfil SHALL presentar las Competencia_Inferida como posibilidades que requieren validación del estudiante, no como hechos confirmados
7. THE Sistema_Perfil SHALL mostrar el estado de confirmación (pendiente/confirmada/rechazada) de cada Competencia_Inferida

### Requirement 7: Confirmación y Rechazo de Inferencias

**User Story:** Como Estudiante, quiero confirmar o rechazar competencias inferidas, para mantener control sobre mi perfil

**Priority:** Must

**Business Rules:** RN-06, RN-07

**Dependencies:** REQ-06

#### Acceptance Criteria

1. WHEN un Estudiante consulta una Competencia_Inferida, THE Sistema_Perfil SHALL mostrar la explicación de la inferencia, el Grado_Confianza y las evidencias que la sustentan
2. WHEN un Estudiante confirma una Competencia_Inferida, THE Sistema_Perfil SHALL cambiar su estado a confirmada
3. WHEN un Estudiante rechaza una Competencia_Inferida, THE Sistema_Perfil SHALL cambiar su estado a rechazada y excluirla del Mapa_Competencias activo
4. THE Sistema_Perfil SHALL conservar la Trazabilidad de confirmaciones y rechazos con fecha y usuario

### Requirement 8: Corrección de Datos Declarados

**User Story:** Como Estudiante, quiero corregir mis datos declarados en cualquier momento, para mantener mi perfil actualizado y preciso

**Priority:** Must

**Business Rules:** RN-08

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante modifica un dato declarado, THE Sistema_Perfil SHALL registrar únicamente la fecha de modificación y categoría modificada sin conservar el contenido anterior indefinidamente
2. THE Sistema_Perfil SHALL permitir al Estudiante editar experiencias, competencias declaradas, intereses, objetivos y preferencias
3. THE Sistema_Perfil SHALL impedir al Estudiante modificar datos académicos oficiales
4. WHEN un Estudiante elimina información opcional, THE Sistema_Perfil SHALL mantener únicamente trazabilidad mínima (fecha de eliminación, categoría eliminada, usuario) sin conservar el valor eliminado

### Requirement 9: Definición de Intereses

**User Story:** Como Estudiante, quiero definir y modificar mis intereses actuales, para que el sistema conozca mis áreas de motivación

**Priority:** Must

**Business Rules:** RN-08, RN-14, RN-17

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante define intereses, THE Sistema_Perfil SHALL registrarlos como Información_Temporal
2. THE Sistema_Perfil SHALL permitir al Estudiante añadir, modificar o eliminar intereses
3. THE Sistema_Perfil SHALL registrar la fecha de última actualización de intereses
4. THE Sistema_Perfil SHALL permitir que la lista de intereses esté vacía sin forzar su definición

### Requirement 10: Definición de Objetivos

**User Story:** Como Estudiante, quiero definir y modificar mis objetivos personales y profesionales, para que el sistema conozca qué quiero conseguir

**Priority:** Must

**Business Rules:** RN-08, RN-14, RN-17

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante define objetivos, THE Sistema_Perfil SHALL registrarlos como Información_Temporal
2. THE Sistema_Perfil SHALL permitir al Estudiante añadir, modificar o eliminar objetivos en cualquier momento
3. THE Sistema_Perfil SHALL registrar la fecha de definición y última actualización de cada objetivo
4. THE Sistema_Perfil SHALL relacionar objetivos con competencias actuales en el Mapa_Competencias
5. THE Sistema_Perfil SHALL permitir que la lista de objetivos esté vacía sin forzar su definición

### Requirement 11: Registro de Disponibilidad y Contexto

**User Story:** Como Estudiante, quiero registrar mi disponibilidad horaria, modalidad preferida y carga adicional deseada, para que el sistema conozca mis condiciones reales de aprendizaje

**Priority:** Must

**Business Rules:** RN-09, RN-14

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante registra disponibilidad, THE Sistema_Perfil SHALL solicitar horas semanales, franjas horarias (mañanas/tardes/noches/fines_de_semana) y modalidad preferida (presencial/online/híbrido)
2. WHEN un Estudiante registra carga deseada, THE Sistema_Perfil SHALL ofrecer opciones: baja, moderada o alta
3. THE Sistema_Perfil SHALL permitir registrar número de compromisos simultáneos deseados
4. THE Sistema_Perfil SHALL marcar toda esta información como voluntaria y Información_Temporal
5. THE Sistema_Perfil SHALL registrar la fecha de última actualización del contexto

### Requirement 12: Preferencias de Aprendizaje Dinámicas

**User Story:** Como Estudiante, quiero registrar mis preferencias de aprendizaje actuales sin que se conviertan en etiquetas permanentes, para que el sistema respete mi forma de aprender sin encasillarme

**Priority:** Must

**Business Rules:** RN-09, RN-14, RN-18

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante registra preferencias de aprendizaje, THE Sistema_Perfil SHALL ofrecer opciones como proyectos_prácticos, explicaciones_guiadas, trabajo_colaborativo, aprendizaje_autónomo
2. THE Sistema_Perfil SHALL permitir selección múltiple de estrategias de aprendizaje
3. THE Sistema_Perfil SHALL ofrecer registro de preferencias de formato (sesiones_cortas/sesiones_largas)
4. THE Sistema_Perfil SHALL marcar las preferencias como Información_Temporal y revisables
5. IF el Sistema_Perfil ofrece categorías de estilos de aprendizaje, THEN THE Sistema_Perfil SHALL excluir categorías rígidas como visual/auditivo/kinestésico

### Requirement 13: Necesidades Funcionales sin Diagnóstico

**User Story:** Como Estudiante, quiero registrar necesidades de organización y apoyo sin revelar diagnósticos médicos o psicológicos, para recibir apoyo respetando mi privacidad

**Priority:** Must

**Business Rules:** RN-09, RN-10, RN-11, RN-15

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante registra necesidades funcionales, THE Sistema_Perfil SHALL ofrecer opciones descriptivas como recordatorios_frecuentes, objetivos_pequeños, mayor_flexibilidad, seguimiento_frecuente
2. THE Sistema_Perfil SHALL registrar únicamente la Necesidad_Funcional sin solicitar diagnósticos médicos ni psicológicos
3. IF un Estudiante proporciona información sobre diagnósticos, THEN THE Sistema_Perfil SHALL rechazar el registro y solicitar únicamente la necesidad funcional
4. THE Sistema_Perfil SHALL marcar las necesidades funcionales como información voluntaria
5. THE Sistema_Perfil SHALL prohibir inferencias sobre TDAH, ansiedad, depresión, salud_mental, personalidad, inteligencia o condiciones_psicológicas

### Requirement 14: Actualización de Información Temporal

**User Story:** Como Estudiante, quiero actualizar mi información temporal sin perder el historial, para reflejar cambios en mi contexto actual

**Priority:** Must

**Business Rules:** RN-14, RN-16

**Dependencies:** REQ-09, REQ-10, REQ-11, REQ-12

#### Acceptance Criteria

1. WHEN un Estudiante actualiza Información_Temporal, THE Sistema_Perfil SHALL conservar la versión anterior con fecha de cambio
2. THE Sistema_Perfil SHALL mantener accesible la Información_Estable sin modificaciones
3. THE Sistema_Perfil SHALL mostrar la fecha de última actualización en cada sección de Información_Temporal
4. THE Sistema_Perfil SHALL permitir consultar historial de cambios en disponibilidad, intereses, objetivos y preferencias

### Requirement 15: Visualización del Mapa de Competencias

**User Story:** Como Estudiante, quiero consultar mi mapa de competencias que relaciona experiencias, evidencias, competencias y objetivos, para entender mi trayectoria de aprendizaje

**Priority:** Must

**Business Rules:** RN-03, RN-04, RN-05, RN-13, RN-19

**Dependencies:** REQ-03, REQ-04, REQ-05, REQ-06, REQ-10

#### Acceptance Criteria

1. WHEN un Estudiante consulta el Mapa_Competencias, THE Sistema_Perfil SHALL mostrar relaciones entre experiencias, evidencias, competencias y objetivos
2. THE Sistema_Perfil SHALL distinguir visualmente Competencia_Acreditada, Competencia_Declarada y Competencia_Inferida confirmada
3. THE Sistema_Perfil SHALL excluir del Mapa_Competencias las Competencia_Inferida rechazadas
4. THE Sistema_Perfil SHALL mostrar competencias en desarrollo relacionadas con objetivos activos
5. WHEN no existen datos suficientes para generar el Mapa_Competencias, THE Sistema_Perfil SHALL indicar secciones vacías sin fabricar competencias

### Requirement 16: Consulta de Evolución Temporal

**User Story:** Como Estudiante, quiero consultar la evolución de mi perfil a lo largo del tiempo, para entender mi progreso

**Priority:** Should

**Business Rules:** RN-13, RN-16, RN-17

**Dependencies:** REQ-01, REQ-14

#### Acceptance Criteria

1. WHEN un Estudiante consulta evolución, THE Sistema_Perfil SHALL mostrar línea temporal con cambios significativos en competencias, objetivos y contexto
2. THE Sistema_Perfil SHALL distinguir visualmente cambios en Información_Estable de cambios en Información_Temporal
3. THE Sistema_Perfil SHALL mostrar fechas de incorporación de competencias acreditadas
4. THE Sistema_Perfil SHALL mostrar cambios en disponibilidad y carga deseada a lo largo del tiempo

### Requirement 17: Trazabilidad de Datos

**User Story:** Como Estudiante, quiero consultar el origen, fecha y estado de cada dato en mi perfil, para entender la procedencia de mi información

**Priority:** Must

**Business Rules:** RN-12, RN-13

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante consulta un dato del perfil, THE Sistema_Perfil SHALL mostrar su origen (académico_oficial/declarado/inferido)
2. THE Sistema_Perfil SHALL mostrar la fecha de creación o incorporación de cada dato
3. WHEN un dato ha sido modificado, THE Sistema_Perfil SHALL mostrar la fecha de última modificación
4. WHEN un dato proviene de inferencia, THE Sistema_Perfil SHALL mostrar la explicación de la inferencia y su estado de confirmación

### Requirement 18: Gestión de Información Opcional

**User Story:** Como Estudiante, quiero saber qué información es opcional y decidir qué compartir, para mantener control sobre mi privacidad

**Priority:** Must

**Business Rules:** RN-09, RN-15

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN el Sistema_Perfil solicita información opcional, THE Sistema_Perfil SHALL indicar claramente que es voluntaria
2. THE Sistema_Perfil SHALL permitir al Estudiante omitir disponibilidad, preferencias de aprendizaje y necesidades funcionales
3. THE Sistema_Perfil SHALL funcionar con información mínima (únicamente datos académicos oficiales)
4. THE Sistema_Perfil SHALL permitir al Estudiante eliminar información opcional previamente proporcionada
5. WHEN un Estudiante elimina información opcional, THE Sistema_Perfil SHALL mantener únicamente trazabilidad mínima sin permitir recuperar el valor eliminado

### Requirement 19: Transparencia de Acceso del Mentor

**User Story:** Como Estudiante, quiero saber exactamente qué información puede ver mi Mentor, para entender el alcance del acceso a mi perfil

**Priority:** Must

**Business Rules:** RN-01, RN-02, RN-15, RN-21

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN un Estudiante consulta permisos de acceso, THE Sistema_Perfil SHALL mostrar qué Categoría_Opcional es visible para el Mentor asignado
2. THE Sistema_Perfil SHALL distinguir entre información académica oficial (siempre visible según Asignación), competencias y objetivos (visibles), y categorías opcionales (controlables por el estudiante)
3. THE Sistema_Perfil SHALL indicar qué categorías opcionales específicas son visibles para el Mentor
4. THE Sistema_Perfil SHALL actualizar la visualización de permisos cuando cambie una Asignación o la visibilidad de una categoría

### Requirement 20: Acceso del Mentor a Estudiantes Asignados

**User Story:** Como Mentor, quiero acceder únicamente a perfiles de estudiantes asignados, para respetar los límites de privacidad

**Priority:** Must

**Business Rules:** RN-01, RN-02, RN-17

#### Acceptance Criteria

1. WHEN un Mentor intenta acceder a un perfil, THE Sistema_Perfil SHALL verificar la existencia de Asignación activa
2. WHEN existe Asignación activa, THE Sistema_Perfil SHALL permitir acceso únicamente a información autorizada
3. WHEN no existe Asignación activa, THE Sistema_Perfil SHALL denegar acceso y mostrar mensaje explicativo
4. THE Sistema_Perfil SHALL registrar todos los accesos del Mentor con fecha y usuario para Trazabilidad

### Requirement 21: Consulta de Resumen del Estudiante por Mentor

**User Story:** Como Mentor, quiero consultar un resumen del estudiante asignado, para entender su contexto académico y objetivos

**Priority:** Must

**Business Rules:** RN-01, RN-02, RN-13

**Dependencies:** REQ-20

#### Acceptance Criteria

1. WHEN un Mentor consulta el resumen de un Estudiante asignado, THE Sistema_Perfil SHALL mostrar información académica oficial, competencias acreditadas y objetivos actuales
2. THE Sistema_Perfil SHALL excluir del resumen competencias inferidas no confirmadas y datos personales no autorizados
3. WHEN no existe información suficiente, THE Sistema_Perfil SHALL indicar ausencia de datos sin fabricar conclusiones
4. THE Sistema_Perfil SHALL mostrar fecha de última actualización del perfil del Estudiante

### Requirement 22: Consulta de Fortalezas y Áreas de Desarrollo

**User Story:** Como Mentor, quiero consultar fortalezas, objetivos y áreas de desarrollo del estudiante, para ofrecer orientación relevante

**Priority:** Must

**Business Rules:** RN-02, RN-13, RN-19, RN-20

**Dependencies:** REQ-20, REQ-21

#### Acceptance Criteria

1. WHEN un Mentor consulta fortalezas, THE Sistema_Perfil SHALL mostrar únicamente Competencia_Acreditada y Competencia_Inferida confirmadas por el Estudiante
2. THE Sistema_Perfil SHALL mostrar áreas de desarrollo relacionadas con objetivos declarados por el Estudiante
3. THE Sistema_Perfil SHALL tratar fortalezas y áreas de desarrollo como información revisable, no como valoraciones permanentes
4. WHEN existe conflicto entre un dato declarado y uno inferido, THE Sistema_Perfil SHALL mostrar ambos con indicación de conflicto pendiente de resolución
5. THE Sistema_Perfil SHALL excluir inferencias rechazadas de la visualización de fortalezas

### Requirement 23: Restricción de Acceso a Estudiantes No Asignados

**User Story:** Como sistema de seguridad, quiero bloquear acceso de mentores a estudiantes sin asignación, para proteger la privacidad

**Priority:** Must

**Business Rules:** RN-01, RN-02

**Dependencies:** REQ-20

#### Acceptance Criteria

1. WHEN un Mentor intenta buscar estudiantes, THE Sistema_Perfil SHALL mostrar únicamente estudiantes con Asignación activa
2. WHEN un Mentor intenta acceder directamente a un perfil sin Asignación, THE Sistema_Perfil SHALL denegar acceso sin revelar existencia del perfil
3. THE Sistema_Perfil SHALL registrar intentos de acceso denegados para auditoría
4. WHEN una Asignación se desactiva, THE Sistema_Perfil SHALL revocar inmediatamente el acceso del Mentor

### Requirement 24: Representación de Información Insuficiente

**Descripción:** El sistema representa honestamente la ausencia de datos sin fabricar información inexistente.

**Priority:** Must

**Business Rules:** RN-11, RN-13, RN-19

**Dependencies:** REQ-01, REQ-02

#### Acceptance Criteria

1. WHEN una sección del perfil no tiene datos, THE Sistema_Perfil SHALL mostrar mensaje indicando ausencia de información
2. THE Sistema_Perfil SHALL prohibir generación automática de fortalezas, debilidades o competencias sin evidencias
3. WHEN el Mapa_Competencias no puede generarse por falta de datos, THE Sistema_Perfil SHALL indicar qué información falta sin presionar al Estudiante
4. THE Sistema_Perfil SHALL distinguir entre ausencia de datos y datos en estado vacío voluntario

### Requirement 25: No Discriminación por Necesidades Funcionales

**Descripción:** El sistema trata las necesidades funcionales como preferencias de formato y soporte, no como criterios de exclusión o limitaciones de capacidad.

**Priority:** Must

**Business Rules:** RN-15, RN-18

**Dependencies:** REQ-13

#### Acceptance Criteria

1. WHEN el Sistema_Perfil procesa necesidades funcionales, THE Sistema_Perfil SHALL almacenarlas como preferencias de formato para futuros sistemas de personalización
2. THE Sistema_Perfil SHALL prohibir uso de necesidades funcionales como criterio de exclusión automática de oportunidades
3. THE Sistema_Perfil SHALL prohibir reducción automática de complejidad de tareas basándose únicamente en necesidades funcionales registradas
4. THE Sistema_Perfil SHALL almacenar necesidades funcionales como datos estructurados disponibles para futuros sistemas sin generar recomendaciones en Sistema 01

### Requirement 26: Contextos Equivalentes con Distinta Disponibilidad

**Descripción:** El sistema representa diferencias de contexto sin valoraciones negativas, respetando situaciones personales diversas.

**Priority:** Must

**Business Rules:** RN-14, RN-18

**Dependencies:** REQ-11

#### Acceptance Criteria

1. WHEN dos estudiantes tienen perfiles académicos similares pero distinta disponibilidad, THE Sistema_Perfil SHALL representar ambos contextos sin indicadores de valoración negativa
2. THE Sistema_Perfil SHALL evitar etiquetas como "estudiante_con_restricciones" o "disponibilidad_limitada"
3. THE Sistema_Perfil SHALL almacenar disponibilidad como dato estructurado disponible para futuros sistemas de ajuste de actividades
4. WHEN un Mentor consulta el contexto del Estudiante, THE Sistema_Perfil SHALL mostrar disponibilidad como dato neutro de contexto

### Requirement 27: Gestión de Visibilidad de Información Opcional

**User Story:** Como Estudiante, quiero controlar qué categorías de información opcional puede ver mi Mentor, para decidir qué datos personales comparto

**Priority:** Must

**Business Rules:** RN-01, RN-02, RN-15, RN-21

**Dependencies:** REQ-01, REQ-11, REQ-12, REQ-13

#### Acceptance Criteria

1. WHEN un Estudiante accede a configuración de visibilidad, THE Sistema_Perfil SHALL mostrar las categorías opcionales disponibles (contexto_disponibilidad, preferencias_aprendizaje, necesidades_funcionales)
2. THE Sistema_Perfil SHALL permitir al Estudiante activar o desactivar la visibilidad de cada Categoría_Opcional independientemente
3. WHEN un Estudiante modifica la visibilidad de una categoría, THE Sistema_Perfil SHALL aplicar el cambio inmediatamente
4. THE Sistema_Perfil SHALL permitir al Estudiante revocar permisos de visibilidad en cualquier momento
5. WHEN un Mentor consulta el perfil de un Estudiante, THE Sistema_Perfil SHALL mostrar únicamente las categorías opcionales con visibilidad activada

### Requirement 28: Transparencia y Finalidad de Datos Opcionales

**User Story:** Como Estudiante, quiero conocer la finalidad de cada dato opcional antes de proporcionarlo, para tomar decisiones informadas sobre mi privacidad

**Priority:** Must

**Business Rules:** RN-09, RN-15

**Dependencies:** REQ-01

#### Acceptance Criteria

1. WHEN el Sistema_Perfil solicita un dato opcional, THE Sistema_Perfil SHALL mostrar ANTES del campo de entrada: finalidad del dato, obligatoriedad, cómo se utilizará, quién puede verlo, si es modificable y si es eliminable
2. THE Sistema_Perfil SHALL indicar claramente si el dato es obligatorio u opcional
3. THE Sistema_Perfil SHALL explicar cómo se utilizará el dato (almacenamiento para futuros sistemas, inferencias, visualización del mentor)
4. THE Sistema_Perfil SHALL indicar quién podrá ver el dato (sistema, mentor según configuración, otros roles futuros)
5. THE Sistema_Perfil SHALL confirmar que el Estudiante puede modificar o eliminar el dato posteriormente

## Business Rules

**RN-01:** El Sistema_Perfil debe separar estrictamente roles (Estudiante/Mentor) en permisos de acceso y operaciones permitidas

**RN-02:** Un Mentor solo puede acceder a información de estudiantes con Asignación activa y únicamente a datos autorizados

**RN-03:** El Sistema_Perfil debe distinguir entre datos académicos oficiales, declarados e inferidos en todo momento

**RN-04:** El Sistema_Perfil debe distinguir entre Competencia_Acreditada, Competencia_Declarada y Competencia_Inferida visualmente y funcionalmente

**RN-05:** Toda inferencia debe ser explicable mostrando por qué se infirió

**RN-06:** El Estudiante puede confirmar o rechazar cualquier Competencia_Inferida

**RN-07:** El Estudiante puede corregir sus datos declarados conservando Trazabilidad

**RN-08:** La información personal opcional debe ser voluntaria y eliminable

**RN-09:** El Sistema_Perfil debe minimizar datos innecesarios y no solicitar diagnósticos cuando basta con conocer una Necesidad_Funcional

**RN-10:** El Sistema_Perfil no debe realizar diagnósticos psicológicos ni médicos

**RN-11:** El Sistema_Perfil no debe inferir personalidad, inteligencia ni condiciones de salud mental

**RN-12:** El Sistema_Perfil debe registrar procedencia, fecha y estado de los datos cuando corresponda. En caso de eliminación de información opcional, se conserva únicamente trazabilidad mínima

**RN-13:** El Sistema_Perfil debe conservar Trazabilidad de cambios relevantes en datos estables. Para datos opcionales eliminados, conserva únicamente fecha de eliminación, categoría y usuario sin conservar el contenido

**RN-14:** El Sistema_Perfil debe distinguir Información_Estable de Información_Temporal

**RN-15:** El Sistema_Perfil no debe utilizar necesidades de apoyo para excluir automáticamente oportunidades

**RN-16:** El Sistema_Perfil debe permitir actualización del contexto conservando historial de cambios en datos estables. Para información opcional eliminada, conserva únicamente trazabilidad mínima sin posibilidad de recuperación

**RN-17:** El Sistema_Perfil debe mostrar cuando no existen datos suficientes sin inventar información

**RN-18:** Las preferencias de aprendizaje no deben convertirse en etiquetas permanentes

**RN-19:** El Sistema_Perfil debe tratar las fortalezas y áreas de mejora como información revisable

**RN-20:** Si existe conflicto entre un dato declarado y uno inferido, debe quedar visible y pendiente de resolución, no ocultarse

**RN-21:** El Estudiante puede controlar la visibilidad de cada Categoría_Opcional para el Mentor de forma independiente

## Global Scenarios

### Escenario A: Mismo Nivel Académico, Contexto Distinto

**Descripción:** Dos estudiantes con perfiles académicos similares tienen distinta disponibilidad y carga deseada

**Given:** Estudiante_A tiene expediente con nota_media 7.5, 60_créditos completados, disponibilidad 12_horas_semanales, franjas_horarias tardes, carga_deseada alta

**And:** Estudiante_B tiene expediente con nota_media 7.3, 62_créditos completados, disponibilidad 4_horas_semanales, franjas_horarias fines_de_semana, carga_deseada baja

**When:** Un Mentor consulta ambos perfiles

**Then:** El Sistema_Perfil muestra ambos contextos sin indicadores de valoración negativa

**And:** La disponibilidad se presenta como dato neutral de contexto

**And:** Los datos de disponibilidad quedan almacenados estructuradamente para futuros sistemas de personalización

**Expected Outcome:** El sistema representa la diferencia sin valorar negativamente a ningún estudiante

### Escenario B: Cambio de Contexto

**Descripción:** Un estudiante cambia su disponibilidad significativamente

**Given:** Estudiante tiene disponibilidad registrada de 10_horas_semanales, franjas_horarias mañanas_y_tardes, carga_deseada moderada desde fecha 2024-01-15

**And:** El perfil contiene Información_Estable (expediente académico, 3_experiencias laborales, 5_competencias acreditadas)

**When:** El Estudiante actualiza disponibilidad a 3_horas_semanales, franjas_horarias solo_fines_de_semana, carga_deseada baja en fecha 2024-09-10

**Then:** El Sistema_Perfil actualiza la Información_Temporal con nueva disponibilidad

**And:** El Sistema_Perfil conserva el historial mostrando disponibilidad anterior con fecha 2024-01-15

**And:** La Información_Estable (expediente, experiencias, competencias acreditadas) permanece sin cambios

**And:** El Mapa_Competencias sigue mostrando todas las competencias sin alteración

**Expected Outcome:** El contexto se actualiza sin perder historial académico ni competencias

### Escenario C: Inferencia Incorrecta

**Descripción:** El sistema infiere una competencia que el estudiante rechaza

**Given:** El Sistema_Perfil ha inferido Competencia_Inferida "Gestión_de_proyectos" basándose en experiencias del Estudiante

**And:** La inferencia tiene estado pendiente y explicación "Inferida por experiencia laboral como coordinador de equipo durante 18 meses"

**And:** La competencia aparece en el Mapa_Competencias como competencia_inferida_pendiente

**When:** El Estudiante consulta la Competencia_Inferida y la rechaza

**Then:** El Sistema_Perfil cambia el estado de la competencia a rechazada

**And:** El Sistema_Perfil excluye la competencia del Mapa_Competencias activo

**And:** El Sistema_Perfil conserva la Trazabilidad del rechazo con fecha y usuario

**And:** La competencia deja de aparecer en la visualización de fortalezas

**And:** Cuando el Mentor consulta fortalezas del Estudiante, la competencia rechazada no se muestra

**Expected Outcome:** La inferencia rechazada desaparece de las vistas activas y no se presenta como fortaleza confirmada

### Escenario D: Necesidad Funcional sin Diagnóstico

**Descripción:** El estudiante indica una necesidad de apoyo sin que el sistema solicite diagnósticos

**Given:** Estudiante accede a la sección de necesidades funcionales

**And:** El formulario ofrece opciones como recordatorios_frecuentes, objetivos_pequeños, mayor_flexibilidad, seguimiento_frecuente

**When:** El Estudiante selecciona "Prefiero objetivos divididos en tareas pequeñas" y "Necesito recordatorios frecuentes"

**Then:** El Sistema_Perfil registra únicamente las necesidades funcionales seleccionadas

**And:** El Sistema_Perfil NO solicita diagnósticos médicos ni psicológicos

**And:** El Sistema_Perfil NO pregunta causas personales como TDAH, ansiedad o condiciones de salud mental

**And:** La información se marca como voluntaria y modificable

**And:** Los datos quedan almacenados para futuros sistemas de personalización de formato y soporte

**Expected Outcome:** El sistema registra la necesidad funcional sin solicitar ni inferir diagnósticos

### Escenario E: Privacidad ante Acceso de Mentor No Asignado

**Descripción:** Un mentor intenta acceder a un estudiante que no tiene asignado

**Given:** Mentor_A tiene Asignación activa únicamente con Estudiante_X

**And:** Existe Estudiante_Y en el sistema sin Asignación con Mentor_A

**When:** Mentor_A intenta acceder al perfil de Estudiante_Y mediante búsqueda o URL directa

**Then:** El Sistema_Perfil deniega el acceso sin revelar si el perfil de Estudiante_Y existe

**And:** El Sistema_Perfil registra el intento de acceso denegado para auditoría

**And:** El Sistema_Perfil muestra mensaje genérico de acceso no autorizado

**Expected Outcome:** El sistema protege la privacidad sin revelar información sobre la existencia del perfil

### Escenario F: Información Insuficiente

**Descripción:** Un estudiante tiene únicamente datos académicos oficiales sin experiencias, competencias declaradas ni objetivos

**Given:** Estudiante tiene expediente académico oficial con nota_media 7.0 y 30_créditos completados

**And:** El Estudiante NO ha registrado experiencias, competencias declaradas, objetivos, disponibilidad ni preferencias

**When:** El Estudiante consulta su perfil

**Then:** El Sistema_Perfil muestra la información académica oficial

**And:** El Sistema_Perfil indica ausencia de experiencias, competencias declaradas y objetivos sin fabricar información

**And:** El Sistema_Perfil muestra mensaje indicando que puede enriquecer el perfil añadiendo experiencias y objetivos

**And:** El Mapa_Competencias indica que no hay suficientes datos sin generar competencias automáticamente

**And:** El Sistema_Perfil NO infiere competencias sin evidencias adicionales

**Expected Outcome:** El sistema representa honestamente la ausencia de datos sin fabricar información

### Escenario G: Evolución de Competencia con Nuevas Evidencias

**Descripción:** Un estudiante tiene una competencia inferida pendiente y posteriormente añade una experiencia verificada relacionada

**Given:** El Sistema_Perfil ha inferido Competencia_Inferida "Desarrollo_Web" con estado pendiente y Grado_Confianza bajo basándose en una Experiencia_Declarada

**And:** La explicación indica "Inferida por experiencia declarada en proyecto web personal"

**When:** El Estudiante añade una Experiencia_Verificada "Certificado de participación en bootcamp de desarrollo web" con evidencia formal

**Then:** El Sistema_Perfil recalcula el Grado_Confianza según los criterios definidos para inferencias basándose en las nuevas evidencias

**And:** El Sistema_Perfil actualiza la explicación mostrando las nuevas evidencias "Inferida por experiencia declarada en proyecto web personal + certificado de participación en bootcamp"

**And:** WHEN el Estudiante consulta la Competencia_Inferida, THE Sistema_Perfil SHALL mostrar que existen nuevas evidencias pendientes de revisión

**And:** El Estudiante puede revisar y confirmar o rechazar la competencia con las evidencias actualizadas

**Expected Outcome:** El sistema actualiza inferencias cuando nuevas evidencias lo justifican y permite reevaluación del estudiante

## Out of Scope

Los siguientes elementos quedan explícitamente fuera del alcance de esta especificación del Sistema 01:

- Recomendador de asignaturas o microcredenciales
- Generación de itinerarios formativos personalizados
- Optimización de horarios académicos
- Chatbot o agente conversacional
- Predicción de riesgo de abandono académico
- Detección de estrés o problemas de salud mental
- Gestión de matrícula y calificaciones
- Integración real con sistemas de expedientes de la UFV
- Modelos de predicción de éxito o fracaso académico
- Sistema de notificaciones y recordatorios
- Módulo de mensajería estudiante-mentor
- Gestión de asignaciones mentor-estudiante (se asume preconfigurada)
- Generación de recomendaciones de actividades (datos estructurados disponibles para futuros sistemas)
