-- Migracion 003: taxonomia del prototipo y reglas de inferencia (Sistema 01,
-- Saturno Academy UFV)
--
-- Tablas de la "Taxonomia del prototipo y relaciones de competencias"
-- (design.md, seccion "Modelo de datos SQLite"): la taxonomia de
-- competencias no oficiales del prototipo (`competencia`), sus relaciones
-- internas (`competencia_relacion`), la relacion inferida entre el
-- catalogo oficial y esa taxonomia (`asignatura_competencia`), las reglas
-- declarativas que alimenta el motor de inferencia (`regla_inferencia`) y
-- los temas de lista cerrada de cada experiencia (`experiencia_tema`).
--
-- `competencia` se rotula siempre "taxonomia del prototipo, no oficial" y
-- nunca se presenta como resultado de aprendizaje oficial (`ambito`
-- siempre 'prototipo').
--
-- RN-25: toda relacion entre asignaturas (o evidencias) y la taxonomia del
-- prototipo es `inferida`; nunca `documentada` (eso solo existe entre
-- asignaturas y resultados de aprendizaje oficiales, migracion 002). Por
-- eso `asignatura_competencia.origen` esta fijado a 'inferida'.
--
-- `experiencia_tema.experiencia_id` apunta conceptualmente a `experiencia`,
-- pero esa tabla no existe todavia (se crea en la migracion 005, tarea
-- 1.9): con `PRAGMA foreign_keys = ON`, SQLite exige que la tabla
-- referenciada exista ya al insertar, no solo al declarar la columna. Por
-- eso esta columna queda sin `REFERENCES` aqui; la migracion 005 añade la
-- clave foranea real una vez que `experiencia` existe.
--
-- Requisitos: REQ-30, RN-25.

CREATE TABLE competencia (
    id INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    descripcion TEXT,
    ambito TEXT NOT NULL DEFAULT 'prototipo',
    CHECK (ambito = 'prototipo')
);

-- Competencia -> Competencia: `prerrequisito` o `relacionada`.
CREATE TABLE competencia_relacion (
    id INTEGER PRIMARY KEY,
    origen_id INTEGER NOT NULL REFERENCES competencia (id),
    destino_id INTEGER NOT NULL REFERENCES competencia (id),
    tipo TEXT NOT NULL,
    CHECK (tipo IN ('prerrequisito', 'relacionada')),
    CHECK (origen_id <> destino_id),
    UNIQUE (origen_id, destino_id, tipo)
);

CREATE INDEX idx_competencia_relacion_destino ON competencia_relacion (destino_id);

-- RN-25 / REQ-30 AC5: toda relacion de una asignatura del catalogo oficial
-- con la taxonomia del prototipo es inferida por el sistema, nunca
-- documentada.
CREATE TABLE asignatura_competencia (
    id INTEGER PRIMARY KEY,
    asignatura_id INTEGER NOT NULL REFERENCES asignatura (id),
    competencia_id INTEGER NOT NULL REFERENCES competencia (id),
    origen TEXT NOT NULL DEFAULT 'inferida',
    peso INTEGER NOT NULL DEFAULT 1,
    CHECK (origen = 'inferida'),
    CHECK (peso >= 1),
    UNIQUE (asignatura_id, competencia_id)
);

CREATE INDEX idx_asignatura_competencia_competencia ON asignatura_competencia (competencia_id);

-- Reglas declarativas y versionadas del motor de inferencia (design.md,
-- seccion "Motor de inferencia determinista y explicable"): emparejan un
-- criterio (asignatura aprobada, experiencia con tema, evidencia de
-- experiencia) con una competencia candidata de la taxonomia del
-- prototipo, con un peso base entero >= 1.
CREATE TABLE regla_inferencia (
    id INTEGER PRIMARY KEY,
    version INTEGER NOT NULL DEFAULT 1,
    fuente_tipo TEXT NOT NULL,
    criterio_json TEXT NOT NULL,
    competencia_id INTEGER NOT NULL REFERENCES competencia (id),
    peso INTEGER NOT NULL,
    activa INTEGER NOT NULL DEFAULT 1,
    CHECK (fuente_tipo IN ('asignatura', 'experiencia', 'evidencia_experiencia')),
    CHECK (peso >= 1),
    CHECK (activa IN (0, 1))
);

CREATE INDEX idx_regla_inferencia_competencia_activa ON regla_inferencia (competencia_id, activa);

-- Temas de lista cerrada de cada experiencia (p. ej. `desarrollo_web`),
-- usados por `regla_inferencia.criterio_json` para emparejar experiencias
-- con competencias candidatas.
CREATE TABLE experiencia_tema (
    experiencia_id INTEGER NOT NULL,
    tema TEXT NOT NULL,
    PRIMARY KEY (experiencia_id, tema)
);
