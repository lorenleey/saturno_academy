-- Migracion 006: informacion temporal y opcional (Sistema 01, Saturno
-- Academy UFV)
--
-- Tablas de "Informacion temporal y opcional" (design.md, seccion "Modelo
-- de datos SQLite"): intereses (`interes`), objetivos y su relacion con
-- la taxonomia del prototipo (`objetivo`, `objetivo_competencia`),
-- contexto de disponibilidad (`disponibilidad`) y preferencias de
-- aprendizaje (`preferencia_aprendizaje`), el catalogo cerrado de
-- necesidades funcionales y las necesidades registradas por cada
-- estudiante (`catalogo_necesidad`, `necesidad_funcional`), la
-- visibilidad por categoria opcional frente al mentor
-- (`visibilidad_categoria`) y el catalogo de finalidad de cada categoria
-- opcional (`catalogo_finalidad_dato`).
--
-- Cada una de estas tablas guarda unicamente el valor ACTUAL del dato:
-- las hasta 24 versiones anteriores de la informacion temporal (REQ-14)
-- se conservan en `historial_version` (migracion 007, tarea 1.11), no
-- aqui. La ausencia de fila en estas tablas es un estado valido (REQ-09
-- AC4, REQ-10 AC5): un estudiante sin intereses, objetivos, contexto o
-- preferencias no tiene fila, no una fila vacia.
--
-- RN-09/RN-10/RN-11 (REQ-13): `necesidad_funcional` solo acepta codigos
-- del catalogo cerrado `catalogo_necesidad` mediante una clave foranea; no
-- existe columna de texto libre para necesidades, de forma que el sistema
-- no puede solicitar ni almacenar un diagnostico aunque quisiera.
--
-- RN-21/REQ-27: `visibilidad_categoria` cubre las cuatro categorias
-- opcionales (`contexto_disponibilidad`, `preferencias_aprendizaje`,
-- `necesidades_funcionales`, `intereses`) y queda desactivada por defecto
-- (`DEFAULT 0`) para cada una.
--
-- `catalogo_necesidad` (4 codigos iniciales: `recordatorios_frecuentes`,
-- `objetivos_pequenos`, `mayor_flexibilidad`, `seguimiento_frecuente`) y
-- `catalogo_finalidad_dato` (las 4 categorias opcionales) son catalogos
-- cerrados propios del diseño, no datos sinteticos ni reales de la UFV:
-- a diferencia del catalogo academico (migracion 002, sembrado en el
-- bloque 2) o de las reglas de inferencia (migracion 003, sembradas en la
-- tarea 2.5), su contenido es fijo y lo exige la propia tarea 1.10 (la
-- tarea 11.5 solo amplia `catalogo_necesidad` "mas alla de los 4
-- iniciales", lo que presupone que ya existen desde esta migracion); por
-- eso se insertan aqui, junto con la definicion de las tablas.
--
-- Requisitos: REQ-09, REQ-10, REQ-11, REQ-12, REQ-13, REQ-27, REQ-28,
-- RN-09, RN-21.

-- `intereses` (REQ-09): texto libre legitimo (RN-09 AC7 en REQ-13 aplica
-- igual aqui: no se filtra por palabras clave medicas). Cuarta categoria
-- opcional con visibilidad propia.
CREATE TABLE interes (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    texto TEXT NOT NULL,
    modificado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX idx_interes_estudiante ON interes (estudiante_id);

-- `objetivos` (REQ-10). `estado` no tiene una lista cerrada en design.md
-- (a diferencia de, por ejemplo, `experiencia.estado_verificacion`), asi
-- que aqui solo se exige NOT NULL con un valor por defecto razonable; la
-- lista de valores admitidos, si se necesita, se añadira cuando el
-- servicio de objetivos (bloque 7) la defina explicitamente.
CREATE TABLE objetivo (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    titulo TEXT NOT NULL,
    descripcion TEXT,
    estado TEXT NOT NULL DEFAULT 'activo',
    creado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    modificado_en TEXT
);

CREATE INDEX idx_objetivo_estudiante ON objetivo (estudiante_id);

-- Relacion objetivo -> competencia (REQ-10 AC4: relacionar objetivos con
-- competencias actuales del Mapa_Competencias). Sin atributos propios,
-- igual que `inferencia_evidencia`/`acreditacion` en la migracion 005: su
-- clave natural ya impide duplicar la misma relacion.
CREATE TABLE objetivo_competencia (
    objetivo_id INTEGER NOT NULL REFERENCES objetivo (id),
    competencia_id INTEGER NOT NULL REFERENCES competencia (id),
    PRIMARY KEY (objetivo_id, competencia_id)
);

CREATE INDEX idx_objetivo_competencia_competencia ON objetivo_competencia (competencia_id);

-- `contexto_disponibilidad` (REQ-11, REQ-18 AC4: se sirve al mentor como
-- dato neutro de contexto, nunca con etiquetas negativas, RN-26). Una
-- sola fila por estudiante (PK `estudiante_id`): no existe un "historico"
-- propio aqui, solo el valor actual (ver cabecera de este fichero).
-- `franjas_json` es un array JSON de la enumeracion cerrada de REQ-11 AC1
-- (mañanas/tardes/noches/fines_de_semana); `compromisos_simultaneos` es
-- el unico campo opcional de `AvailabilityIn` en design.md (marcado con
-- `?`), el resto se exige junto en el mismo formulario voluntario.
CREATE TABLE disponibilidad (
    estudiante_id INTEGER PRIMARY KEY REFERENCES usuario (id),
    horas_semanales INTEGER NOT NULL,
    franjas_json TEXT NOT NULL,
    modalidad TEXT NOT NULL,
    carga_deseada TEXT NOT NULL,
    compromisos_simultaneos INTEGER,
    actualizado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (horas_semanales >= 0),
    CHECK (json_valid(franjas_json)),
    CHECK (modalidad IN ('presencial', 'online', 'hibrido')),
    CHECK (carga_deseada IN ('baja', 'moderada', 'alta')),
    CHECK (compromisos_simultaneos IS NULL OR compromisos_simultaneos >= 0)
);

-- `franjas_json` guarda varios valores (seleccion multiple de franjas);
-- su enumeracion no se puede expresar con un CHECK de columna sobre JSON,
-- por lo que se valida con un trigger usando `json_each` (extension JSON1
-- de SQLite). La condicion comprueba `json_valid` primero: SQLite evalua
-- `AND`/`OR` con cortocircuito, de modo que un JSON invalido nunca llega
-- a `json_each` (que lanzaria un error distinto de IntegrityError) y en
-- su lugar lo detiene el CHECK de la propia columna.
CREATE TRIGGER trg_disponibilidad_insert_franjas_validas
BEFORE INSERT ON disponibilidad
FOR EACH ROW
WHEN json_valid(NEW.franjas_json)
    AND EXISTS (
        SELECT 1 FROM json_each(NEW.franjas_json)
        WHERE value NOT IN ('mañanas', 'tardes', 'noches', 'fines_de_semana')
    )
BEGIN
    SELECT RAISE(ABORT, 'disponibilidad.franjas_json solo admite mañanas, tardes, noches o fines_de_semana (REQ-11 AC1)');
END;

CREATE TRIGGER trg_disponibilidad_update_franjas_validas
BEFORE UPDATE OF franjas_json ON disponibilidad
FOR EACH ROW
WHEN json_valid(NEW.franjas_json)
    AND EXISTS (
        SELECT 1 FROM json_each(NEW.franjas_json)
        WHERE value NOT IN ('mañanas', 'tardes', 'noches', 'fines_de_semana')
    )
BEGIN
    SELECT RAISE(ABORT, 'disponibilidad.franjas_json solo admite mañanas, tardes, noches o fines_de_semana (REQ-11 AC1)');
END;

-- `preferencias_aprendizaje` (REQ-12): estrategias de seleccion multiple
-- (RN-18: revisables, nunca etiquetas rigidas tipo visual/auditivo/
-- kinestesico, por eso no se incluyen aqui) y formato de sesion. Mismo
-- patron de una fila por estudiante que `disponibilidad`.
CREATE TABLE preferencia_aprendizaje (
    estudiante_id INTEGER PRIMARY KEY REFERENCES usuario (id),
    estrategias_json TEXT NOT NULL,
    formato_sesion TEXT NOT NULL,
    actualizado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (json_valid(estrategias_json)),
    CHECK (formato_sesion IN ('sesiones_cortas', 'sesiones_largas'))
);

-- Igual que `disponibilidad.franjas_json`: enumeracion de `estrategias_json`
-- (REQ-12 AC1) validada con trigger y `json_each`, con el mismo
-- cortocircuito sobre `json_valid` para no invocar `json_each` con JSON
-- invalido.
CREATE TRIGGER trg_preferencia_aprendizaje_insert_estrategias_validas
BEFORE INSERT ON preferencia_aprendizaje
FOR EACH ROW
WHEN json_valid(NEW.estrategias_json)
    AND EXISTS (
        SELECT 1 FROM json_each(NEW.estrategias_json)
        WHERE value NOT IN ('proyectos_practicos', 'explicaciones_guiadas', 'trabajo_colaborativo', 'aprendizaje_autonomo')
    )
BEGIN
    SELECT RAISE(ABORT, 'preferencia_aprendizaje.estrategias_json solo admite proyectos_practicos, explicaciones_guiadas, trabajo_colaborativo o aprendizaje_autonomo (REQ-12 AC1)');
END;

CREATE TRIGGER trg_preferencia_aprendizaje_update_estrategias_validas
BEFORE UPDATE OF estrategias_json ON preferencia_aprendizaje
FOR EACH ROW
WHEN json_valid(NEW.estrategias_json)
    AND EXISTS (
        SELECT 1 FROM json_each(NEW.estrategias_json)
        WHERE value NOT IN ('proyectos_practicos', 'explicaciones_guiadas', 'trabajo_colaborativo', 'aprendizaje_autonomo')
    )
BEGIN
    SELECT RAISE(ABORT, 'preferencia_aprendizaje.estrategias_json solo admite proyectos_practicos, explicaciones_guiadas, trabajo_colaborativo o aprendizaje_autonomo (REQ-12 AC1)');
END;

-- Catalogo cerrado de necesidades funcionales (REQ-13 AC1, AC2): ninguna
-- columna de texto libre en ningun lado de este catalogo ni de
-- `necesidad_funcional`. `codigo` es la clave natural y el destino de la
-- FK de `necesidad_funcional` (no un id numerico interno).
CREATE TABLE catalogo_necesidad (
    codigo TEXT PRIMARY KEY,
    etiqueta TEXT NOT NULL
);

INSERT INTO catalogo_necesidad (codigo, etiqueta) VALUES
    ('recordatorios_frecuentes', 'Recordatorios frecuentes'),
    ('objetivos_pequenos', 'Objetivos pequeños'),
    ('mayor_flexibilidad', 'Mayor flexibilidad'),
    ('seguimiento_frecuente', 'Seguimiento frecuente');

-- `necesidades_funcionales` (REQ-13): la FK a `catalogo_necesidad` es la
-- proteccion estructural contra texto libre y diagnosticos (RN-09, RN-10,
-- RN-11), no un filtro de palabras clave. Un estudiante puede tener
-- varias necesidades (p. ej. Irene, Escenario D), de ahi la clave
-- compuesta en vez de un id propio.
CREATE TABLE necesidad_funcional (
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    codigo TEXT NOT NULL REFERENCES catalogo_necesidad (codigo),
    actualizado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (estudiante_id, codigo)
);

-- Visibilidad por categoria opcional frente al mentor (REQ-27, RN-21):
-- `DEFAULT 0` en `visible_mentor` deja las cuatro categorias desactivadas
-- por defecto hasta que el propio estudiante las active.
CREATE TABLE visibilidad_categoria (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    categoria TEXT NOT NULL,
    visible_mentor INTEGER NOT NULL DEFAULT 0,
    actualizado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (categoria IN ('contexto_disponibilidad', 'preferencias_aprendizaje', 'necesidades_funcionales', 'intereses')),
    CHECK (visible_mentor IN (0, 1)),
    UNIQUE (estudiante_id, categoria)
);

CREATE INDEX idx_visibilidad_categoria_estudiante ON visibilidad_categoria (estudiante_id);

-- Finalidad y transparencia de cada categoria opcional (REQ-28), mostrada
-- por `<DataPurposeCard />` antes de cualquier formulario opcional. Una
-- fila fija por categoria (misma lista cerrada que `visibilidad_categoria`).
CREATE TABLE catalogo_finalidad_dato (
    categoria TEXT PRIMARY KEY,
    finalidad TEXT NOT NULL,
    obligatorio INTEGER NOT NULL DEFAULT 0,
    uso TEXT NOT NULL,
    quien_puede_ver TEXT NOT NULL,
    modificable INTEGER NOT NULL DEFAULT 1,
    eliminable INTEGER NOT NULL DEFAULT 1,
    CHECK (categoria IN ('contexto_disponibilidad', 'preferencias_aprendizaje', 'necesidades_funcionales', 'intereses')),
    CHECK (obligatorio IN (0, 1)),
    CHECK (modificable IN (0, 1)),
    CHECK (eliminable IN (0, 1))
);

INSERT INTO catalogo_finalidad_dato (categoria, finalidad, obligatorio, uso, quien_puede_ver, modificable, eliminable) VALUES
    (
        'contexto_disponibilidad',
        'Conocer tu disponibilidad horaria, modalidad preferida y carga deseada para contextualizar tu aprendizaje',
        0,
        'Se muestra en tu perfil como dato neutro de contexto y, si activas su visibilidad, en la vista de tu mentor; no alimenta el motor de inferencias',
        'Tu siempre; tu mentor solo si activas la visibilidad de esta categoria',
        1,
        1
    ),
    (
        'preferencias_aprendizaje',
        'Conocer tu forma de aprender actual sin convertirla en una etiqueta permanente',
        0,
        'Se muestra en tu perfil y, si activas su visibilidad, en la vista de tu mentor; es revisable en cualquier momento y no alimenta el motor de inferencias',
        'Tu siempre; tu mentor solo si activas la visibilidad de esta categoria',
        1,
        1
    ),
    (
        'necesidades_funcionales',
        'Registrar necesidades de organizacion y apoyo sin revelar diagnosticos medicos o psicologicos',
        0,
        'Se usa unicamente para reflejar tus necesidades de organizacion y apoyo; el sistema no solicita ni infiere diagnosticos',
        'Tu siempre; tu mentor solo si activas la visibilidad de esta categoria',
        1,
        1
    ),
    (
        'intereses',
        'Conocer tus areas de motivacion actuales para contextualizar tu mapa de competencias',
        0,
        'Se muestra en tu perfil y, si activas su visibilidad, en la vista de tu mentor; no alimenta el motor de inferencias',
        'Tu siempre; tu mentor solo si activas la visibilidad de esta categoria',
        1,
        1
    );
