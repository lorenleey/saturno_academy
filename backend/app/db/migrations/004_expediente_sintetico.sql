-- Migracion 004: expediente sintetico (Sistema 01, Saturno Academy UFV)
--
-- Tablas de "Expediente sintetico - origen_dato = 'expediente_sintetico'"
-- (design.md, seccion "Modelo de datos SQLite"): las matriculas ficticias
-- de un estudiante contra el catalogo oficial (`matricula`) y las
-- autoevaluaciones de resultados de aprendizaje que el propio estudiante
-- declara haber alcanzado (`autoevaluacion_resultado`).
--
-- RN-23: los creditos de una matricula deben coincidir con los ECTS
-- verificados del catalogo cuando existan; si la asignatura todavia no
-- tiene ECTS verificados, los creditos quedan marcados como
-- "provisionales sinteticos". `matricula.origen_dato` queda fijo en
-- 'expediente_sintetico': el expediente referencia al catalogo oficial
-- (via `asignatura_id`), nunca lo duplica.
--
-- RN-24: aprobar una asignatura no equivale a dominar ni acreditar sus
-- competencias (la nota es Evidencia_Academica); la confirmacion de un
-- resultado de aprendizaje por el propio estudiante es una
-- autoevaluacion, no una acreditacion. Por eso `autoevaluacion_resultado`
-- se crea sin FK a `acreditacion` ni a `competencia_estudiante`: esas
-- tablas, ademas, todavia no existen en esta migracion (se crean en la
-- migracion 005, tarea 1.9).
--
-- Requisitos: REQ-02, REQ-30, RN-23, RN-24.

CREATE TABLE matricula (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    asignatura_id INTEGER NOT NULL REFERENCES asignatura (id),
    estado TEXT NOT NULL,
    nota REAL,
    creditos INTEGER NOT NULL,
    creditos_estado TEXT NOT NULL,
    fecha TEXT,
    origen_dato TEXT NOT NULL DEFAULT 'expediente_sintetico',
    CHECK (estado IN ('aprobada', 'suspensa', 'cursando')),
    CHECK (nota IS NULL OR (nota >= 0 AND nota <= 10)),
    CHECK (creditos > 0),
    CHECK (creditos_estado IN ('coincide_catalogo', 'provisional_sintetico')),
    CHECK (origen_dato = 'expediente_sintetico'),
    UNIQUE (estudiante_id, asignatura_id)
);

CREATE INDEX idx_matricula_estudiante ON matricula (estudiante_id);

-- RN-23: si la asignatura tiene ECTS verificados, la matricula debe
-- coincidir exactamente con esos ECTS y quedar marcada
-- 'coincide_catalogo'; si no, debe quedar 'provisional_sintetico'. No se
-- puede expresar con un CHECK de columna (requiere consultar
-- `asignatura`), por lo que se valida con triggers al insertar y al
-- modificar los campos relevantes (mismo patron que
-- `trg_relacion_*_fuente_guia_docente` en la migracion 002).
CREATE TRIGGER trg_matricula_insert_creditos_coherentes
BEFORE INSERT ON matricula
FOR EACH ROW
WHEN (
    SELECT ects_estado FROM asignatura WHERE id = NEW.asignatura_id
) = 'verificado'
    AND (
        NEW.creditos_estado <> 'coincide_catalogo'
        OR NEW.creditos <> (SELECT ects FROM asignatura WHERE id = NEW.asignatura_id)
    )
BEGIN
    SELECT RAISE(ABORT, 'matricula con asignatura de ECTS verificados debe tener creditos_estado=coincide_catalogo y creditos=asignatura.ects (RN-23)');
END;

CREATE TRIGGER trg_matricula_insert_creditos_provisional
BEFORE INSERT ON matricula
FOR EACH ROW
WHEN (
    SELECT ects_estado FROM asignatura WHERE id = NEW.asignatura_id
) <> 'verificado'
    AND NEW.creditos_estado <> 'provisional_sintetico'
BEGIN
    SELECT RAISE(ABORT, 'matricula con asignatura sin ECTS verificados debe tener creditos_estado=provisional_sintetico (RN-23)');
END;

CREATE TRIGGER trg_matricula_update_creditos_coherentes
BEFORE UPDATE OF asignatura_id, creditos, creditos_estado ON matricula
FOR EACH ROW
WHEN (
    SELECT ects_estado FROM asignatura WHERE id = NEW.asignatura_id
) = 'verificado'
    AND (
        NEW.creditos_estado <> 'coincide_catalogo'
        OR NEW.creditos <> (SELECT ects FROM asignatura WHERE id = NEW.asignatura_id)
    )
BEGIN
    SELECT RAISE(ABORT, 'matricula con asignatura de ECTS verificados debe tener creditos_estado=coincide_catalogo y creditos=asignatura.ects (RN-23)');
END;

CREATE TRIGGER trg_matricula_update_creditos_provisional
BEFORE UPDATE OF asignatura_id, creditos, creditos_estado ON matricula
FOR EACH ROW
WHEN (
    SELECT ects_estado FROM asignatura WHERE id = NEW.asignatura_id
) <> 'verificado'
    AND NEW.creditos_estado <> 'provisional_sintetico'
BEGIN
    SELECT RAISE(ABORT, 'matricula con asignatura sin ECTS verificados debe tener creditos_estado=provisional_sintetico (RN-23)');
END;

-- RN-24 / REQ-30 AC8: autoevaluacion del propio estudiante sobre un
-- resultado de aprendizaje (global o propio de asignatura). No acredita,
-- no confirma inferencias y no alimenta el motor; por eso no tiene FK
-- hacia `acreditacion` ni hacia `competencia_estudiante` (ninguna de las
-- dos existe todavia: se crean en la migracion 005).
CREATE TABLE autoevaluacion_resultado (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    matricula_id INTEGER NOT NULL REFERENCES matricula (id),
    resultado_id INTEGER REFERENCES resultado_aprendizaje (id),
    resultado_asignatura_id INTEGER REFERENCES resultado_asignatura (id),
    origen TEXT NOT NULL DEFAULT 'autoevaluado',
    autoevaluado_en TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (origen = 'autoevaluado'),
    -- Exactamente uno de resultado_id (global) y resultado_asignatura_id
    -- (propio de la asignatura), igual que en `relacion_asignatura_resultado`
    -- (migracion 002).
    CHECK (
        (resultado_id IS NOT NULL AND resultado_asignatura_id IS NULL)
        OR (resultado_id IS NULL AND resultado_asignatura_id IS NOT NULL)
    ),
    UNIQUE (estudiante_id, matricula_id, resultado_id, resultado_asignatura_id)
);

CREATE INDEX idx_autoevaluacion_resultado_matricula ON autoevaluacion_resultado (matricula_id);
