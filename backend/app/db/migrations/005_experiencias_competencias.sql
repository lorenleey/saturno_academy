-- Migracion 005: experiencias, evidencias y competencias del estudiante
-- (Sistema 01, Saturno Academy UFV)
--
-- Tablas de "Experiencias, evidencias y competencias del estudiante"
-- (design.md, seccion "Modelo de datos SQLite"): las experiencias que el
-- propio estudiante declara (`experiencia`), las evidencias que las
-- sustentan o acreditan competencias (`evidencia`), las competencias del
-- estudiante en sus tres orígenes (`competencia_estudiante`: declarada,
-- inferida, acreditada), los conflictos entre una declarada y una
-- acreditada con nivel incompatible (`conflicto_competencia`), la traza
-- de evidencias sustentantes y eventos del motor de inferencia
-- (`inferencia_evidencia`, `inferencia_evento`) y la fuente real de una
-- acreditación (`acreditacion`).
--
-- RN-04: cuatro estados de competencia que no se equiparan: declarada,
-- inferida pendiente, inferida confirmada (reconocimiento personal, no
-- certificación) y acreditada.
-- RN-05: toda inferencia es explicable (`explicacion` obligatoria) y el
-- `grado_confianza` nunca equivale a un `nivel` de dominio.
-- RN-24 / REQ-05 AC2, AC4: una competencia solo llega a `acreditada` por
-- una evidencia `de_competencia` que certifique el dominio; ni una
-- evidencia de experiencia (certificado de participación) ni una
-- Evidencia_Académica (nota de una asignatura aprobada) acreditan jamás.
-- Se valida con trigger porque requiere consultar `evidencia` (mismo
-- patrón que `trg_relacion_*` en la migración 002 y `trg_matricula_*` en
-- la migración 004).
--
-- Deuda pendiente de la migración 003 (tarea 1.7): `experiencia_tema.
-- experiencia_id` se creó sin `REFERENCES` porque la tabla `experiencia`
-- todavía no existía. Ahora que existe, esta migración añade la clave
-- foránea real recreando la tabla (patrón estándar de SQLite para añadir
-- una FK a una tabla existente: crear la tabla nueva con la FK, copiar
-- los datos, borrar la antigua y renombrar) y copiando sus filas.
--
-- Requisitos: REQ-03, REQ-04, REQ-05, REQ-06, REQ-07, RN-03, RN-04, RN-05,
-- RN-24.

CREATE TABLE experiencia (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    tipo TEXT NOT NULL,
    titulo TEXT NOT NULL,
    descripcion TEXT,
    fecha_inicio TEXT,
    fecha_fin TEXT,
    -- Derivado en servicio: pasa de 'declarada' a 'verificada' cuando una
    -- evidencia `de_experiencia` (certificado de participación) la
    -- verifica (design.md, "Puntuación por evidencia sustentante").
    estado_verificacion TEXT NOT NULL DEFAULT 'declarada',
    creado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    modificado_en TEXT,
    CHECK (tipo IN ('laboral', 'proyecto', 'voluntariado', 'certificacion')),
    CHECK (estado_verificacion IN ('declarada', 'verificada'))
);

CREATE INDEX idx_experiencia_estudiante ON experiencia (estudiante_id);

-- `competencia_estudiante` se crea antes que `evidencia` porque una
-- evidencia `de_competencia` referencia la competencia_estudiante que
-- acredita (ver `evidencia.competencia_estudiante_id`).
--
-- RN-04/RN-05: una fila `inferida` siempre tiene `estado_inferencia`,
-- `grado_confianza` y `explicacion`, y nunca `nivel` (muestra confianza,
-- no dominio); una fila no inferida (`declarada`/`acreditada`) nunca tiene
-- `estado_inferencia` ni `grado_confianza`. `UNIQUE(estudiante_id,
-- competencia_id, origen)` implementa la clave de upsert del motor
-- ("estudiante, competencia, origen='inferida'" en design.md) extendida a
-- los otros dos orígenes, que tampoco se duplican.
CREATE TABLE competencia_estudiante (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    competencia_id INTEGER NOT NULL REFERENCES competencia (id),
    origen TEXT NOT NULL,
    nivel TEXT,
    estado_inferencia TEXT,
    grado_confianza TEXT,
    score INTEGER,
    explicacion TEXT,
    regla_version INTEGER,
    nuevas_evidencias INTEGER NOT NULL DEFAULT 0,
    fecha_origen TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    modificado_en TEXT,
    CHECK (origen IN ('acreditada', 'declarada', 'inferida')),
    CHECK (nuevas_evidencias IN (0, 1)),
    -- La suma de puntos del motor se acota a un máximo de 8 (design.md).
    CHECK (score IS NULL OR score BETWEEN 0 AND 8),
    -- `estado_inferencia`/`grado_confianza` usan "columna IS NOT NULL AND
    -- columna IN (...)" en vez de solo "columna IN (...)": en SQLite, un
    -- `IN` sobre NULL evalua a NULL (no a 0), y un CHECK solo falla cuando
    -- el resultado es exactamente 0, por lo que un `IN` desnudo dejaria
    -- pasar silenciosamente un valor NULL donde se exige uno de la lista.
    CHECK (
        (
            origen = 'inferida'
            AND nivel IS NULL
            AND estado_inferencia IS NOT NULL
            AND estado_inferencia IN ('pendiente', 'confirmada', 'rechazada')
            AND grado_confianza IS NOT NULL
            AND grado_confianza IN ('alto', 'medio', 'bajo')
            AND explicacion IS NOT NULL
        )
        OR (
            origen <> 'inferida'
            AND estado_inferencia IS NULL
            AND grado_confianza IS NULL
        )
    ),
    UNIQUE (estudiante_id, competencia_id, origen)
);

CREATE INDEX idx_competencia_estudiante_estudiante ON competencia_estudiante (estudiante_id);

-- `tipo_evidencia` determina cuál de las tres referencias posibles debe
-- estar informada (y las otras dos NULL): `de_experiencia` -> `experiencia_id`,
-- `de_competencia` -> `competencia_estudiante_id` (la competencia que
-- acredita), `academica` -> `matricula_id` (la nota de una asignatura
-- aprobada, Evidencia_Académica de RN-24). Solo las `de_competencia`
-- llevan `subtipo` de la lista cerrada de design.md.
CREATE TABLE evidencia (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    tipo_evidencia TEXT NOT NULL,
    subtipo TEXT,
    titulo TEXT NOT NULL,
    fecha TEXT,
    -- Metadato local del fichero (evolución futura: S3); no se usa en el MVP.
    archivo_ref TEXT,
    experiencia_id INTEGER REFERENCES experiencia (id),
    competencia_estudiante_id INTEGER REFERENCES competencia_estudiante (id),
    matricula_id INTEGER REFERENCES matricula (id),
    creado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (tipo_evidencia IN ('de_experiencia', 'de_competencia', 'academica')),
    -- Mismo motivo que en `competencia_estudiante`: se exige `subtipo IS
    -- NOT NULL` explicitamente antes del `IN`, porque un `IN` sobre NULL
    -- evalua a NULL (no a 0) y dejaria pasar una evidencia `de_competencia`
    -- sin `subtipo`.
    CHECK (
        (tipo_evidencia = 'de_competencia' AND subtipo IS NOT NULL AND subtipo IN ('certificado_aprovechamiento_con_evaluacion', 'titulo', 'certificacion_externa_verificable'))
        OR (tipo_evidencia <> 'de_competencia' AND subtipo IS NULL)
    ),
    CHECK (
        (tipo_evidencia = 'de_experiencia' AND experiencia_id IS NOT NULL AND competencia_estudiante_id IS NULL AND matricula_id IS NULL)
        OR (tipo_evidencia = 'de_competencia' AND competencia_estudiante_id IS NOT NULL AND experiencia_id IS NULL AND matricula_id IS NULL)
        OR (tipo_evidencia = 'academica' AND matricula_id IS NOT NULL AND experiencia_id IS NULL AND competencia_estudiante_id IS NULL)
    )
);

CREATE INDEX idx_evidencia_estudiante ON evidencia (estudiante_id);

-- RN-20: conflicto solo entre una `declarada` y una `acreditada` con
-- `nivel` incompatible para la misma competencia; sin resolución
-- automática (revisión humana). Una inferida nunca genera conflicto.
CREATE TABLE conflicto_competencia (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    competencia_id INTEGER NOT NULL REFERENCES competencia (id),
    declarada_id INTEGER NOT NULL REFERENCES competencia_estudiante (id),
    acreditada_id INTEGER NOT NULL REFERENCES competencia_estudiante (id),
    estado TEXT NOT NULL DEFAULT 'pendiente',
    detectado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    revisado_en TEXT,
    CHECK (estado IN ('pendiente', 'revisado_por_estudiante')),
    CHECK (declarada_id <> acreditada_id)
);

CREATE INDEX idx_conflicto_competencia_estudiante ON conflicto_competencia (estudiante_id);

-- Evidencias sustentantes del motor de inferencia (design.md,
-- "Puntuación por evidencia sustentante"): a diferencia de
-- `inferencia_evento`, design.md no le da un `id` propio porque su clave
-- natural ya es la invariante que necesita: "cada evidencia cuenta una
-- sola vez por competencia". `fuente_id` es polimórfico (apunta a
-- `asignatura.id`, `experiencia.id` o `evidencia.id` según `tipo_fuente`),
-- por lo que no lleva una única `REFERENCES`.
CREATE TABLE inferencia_evidencia (
    competencia_estudiante_id INTEGER NOT NULL REFERENCES competencia_estudiante (id),
    tipo_fuente TEXT NOT NULL,
    fuente_id INTEGER NOT NULL,
    regla_id INTEGER NOT NULL REFERENCES regla_inferencia (id),
    puntos INTEGER NOT NULL,
    incorporada_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    revisada INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (competencia_estudiante_id, tipo_fuente, fuente_id),
    CHECK (tipo_fuente IN ('asignatura', 'experiencia', 'evidencia_experiencia')),
    CHECK (puntos >= 1),
    CHECK (revisada IN (0, 1))
);

CREATE INDEX idx_inferencia_evidencia_competencia_estudiante ON inferencia_evidencia (competencia_estudiante_id);

-- Trazabilidad de confirmar/rechazar (REQ-07 AC4).
CREATE TABLE inferencia_evento (
    id INTEGER PRIMARY KEY,
    competencia_estudiante_id INTEGER NOT NULL REFERENCES competencia_estudiante (id),
    accion TEXT NOT NULL,
    fecha TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    usuario_id INTEGER NOT NULL REFERENCES usuario (id),
    CHECK (accion IN ('confirmada', 'rechazada', 'reabierta_por_evidencia'))
);

CREATE INDEX idx_inferencia_evento_competencia_estudiante ON inferencia_evento (competencia_estudiante_id);

-- Fuente real de una acreditación (REQ-05 AC2, AC4). Igual que
-- `inferencia_evidencia`, design.md no le da un `id` propio; su clave
-- natural (competencia_estudiante_id, evidencia_id) ya impide duplicar la
-- misma acreditación. No referencia `matricula` ni
-- `autoevaluacion_resultado`: una asignatura superada o una
-- autoevaluación jamás acreditan (RN-24).
CREATE TABLE acreditacion (
    competencia_estudiante_id INTEGER NOT NULL REFERENCES competencia_estudiante (id),
    evidencia_id INTEGER NOT NULL REFERENCES evidencia (id),
    fecha_obtencion TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (competencia_estudiante_id, evidencia_id)
);

CREATE INDEX idx_acreditacion_competencia_estudiante ON acreditacion (competencia_estudiante_id);

-- RN-24: la evidencia de una acreditación debe ser `de_competencia`
-- (certificado de aprovechamiento con evaluación, título o certificación
-- externa verificable); nunca `de_experiencia` ni `academica`. No se
-- puede expresar con un CHECK de columna (requiere consultar
-- `evidencia`), por lo que se valida con un trigger al insertar y al
-- modificar `evidencia_id` (mismo patrón que `trg_relacion_*` en la
-- migración 002 y `trg_matricula_*` en la migración 004).
CREATE TRIGGER trg_acreditacion_insert_evidencia_de_competencia
BEFORE INSERT ON acreditacion
FOR EACH ROW
WHEN (SELECT tipo_evidencia FROM evidencia WHERE id = NEW.evidencia_id) IS NOT 'de_competencia'
BEGIN
    SELECT RAISE(ABORT, 'acreditacion.evidencia_id debe referenciar una evidencia con tipo_evidencia=de_competencia (RN-24)');
END;

CREATE TRIGGER trg_acreditacion_update_evidencia_de_competencia
BEFORE UPDATE OF evidencia_id ON acreditacion
FOR EACH ROW
WHEN (SELECT tipo_evidencia FROM evidencia WHERE id = NEW.evidencia_id) IS NOT 'de_competencia'
BEGIN
    SELECT RAISE(ABORT, 'acreditacion.evidencia_id debe referenciar una evidencia con tipo_evidencia=de_competencia (RN-24)');
END;

-- FK pendiente desde la migración 003 (tarea 1.7): `experiencia_tema.
-- experiencia_id` -> `experiencia(id)`. SQLite no admite `ALTER TABLE ...
-- ADD CONSTRAINT`, así que se recrea la tabla con la FK ya declarada y se
-- copian sus filas (patrón estándar de SQLite para añadir una FK a una
-- tabla existente). Se desactiva `foreign_keys` mientras se hace el
-- cambio porque, con la tabla a medio recrear, `experiencia_tema_nueva`
-- referenciaría una tabla que en ese instante del script conviven ambas
-- versiones; se reactiva al terminar.
PRAGMA foreign_keys = OFF;

CREATE TABLE experiencia_tema_nueva (
    experiencia_id INTEGER NOT NULL REFERENCES experiencia (id),
    tema TEXT NOT NULL,
    PRIMARY KEY (experiencia_id, tema)
);

INSERT INTO experiencia_tema_nueva (experiencia_id, tema)
SELECT experiencia_id, tema FROM experiencia_tema;

DROP TABLE experiencia_tema;

ALTER TABLE experiencia_tema_nueva RENAME TO experiencia_tema;

PRAGMA foreign_keys = ON;
