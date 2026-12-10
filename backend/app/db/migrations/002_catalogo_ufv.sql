-- Migracion 002: catalogo oficial UFV (Sistema 01, Saturno Academy UFV)
--
-- Tablas del catalogo oficial del grado (design.md, seccion "Catalogo
-- oficial UFV - marca origen_dato = 'catalogo_oficial'"): fuentes
-- documentales (F1..F4), el grado, sus asignaturas, los resultados de
-- aprendizaje globales y propios de asignatura, y las relaciones entre
-- asignaturas y resultados.
--
-- Cada campo de `asignatura` que puede no estar verificado todavia lleva
-- su propia columna `*_estado` (`verificado` / `pendiente_de_verificar`);
-- el valor solo puede ser NULL cuando su estado es `pendiente_de_verificar`.
--
-- RN-25: una relacion asignatura-resultado solo puede ser `documentada` si
-- su fuente es una `fuente_catalogo.tipo='guia_docente'` de esa misma
-- asignatura (ver trigger `trg_relacion_*_fuente_guia_docente`).
--
-- Requisitos: REQ-29, RN-22, RN-25.

CREATE TABLE fuente_catalogo (
    id INTEGER PRIMARY KEY,
    codigo_fuente TEXT NOT NULL,
    tipo TEXT NOT NULL,
    -- Solo se rellena cuando tipo='guia_docente' (fuente propia de una
    -- asignatura concreta); referencia hacia adelante a `asignatura`,
    -- resuelta en tiempo de insercion, no de creacion de la tabla.
    asignatura_id INTEGER REFERENCES asignatura (id),
    url TEXT NOT NULL,
    version_academica TEXT,
    fecha_documento TEXT,
    fecha_consulta TEXT,
    metodo_verificacion TEXT,
    CHECK (codigo_fuente IN ('F1', 'F2', 'F3', 'F4')),
    CHECK (tipo IN ('plan', 'resultados_grado', 'guia_docente', 'pagina_grado')),
    CHECK (tipo = 'guia_docente' OR asignatura_id IS NULL)
);

CREATE TABLE grado (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    institucion TEXT NOT NULL,
    ubicacion TEXT,
    url_oficial TEXT,
    ects_totales INTEGER NOT NULL,
    duracion_anios INTEGER NOT NULL,
    modalidad TEXT,
    idioma TEXT,
    fuente_id INTEGER NOT NULL REFERENCES fuente_catalogo (id)
);

CREATE TABLE asignatura (
    id INTEGER PRIMARY KEY,
    grado_id INTEGER NOT NULL REFERENCES grado (id),
    codigo TEXT,
    nombre TEXT NOT NULL,
    curso INTEGER,
    cuatrimestre TEXT,
    semestre_inicio INTEGER,
    semestre_fin INTEGER,
    ects INTEGER,
    tipologia TEXT,
    idioma TEXT,
    curso_atribucion TEXT,
    codigo_estado TEXT NOT NULL DEFAULT 'pendiente_de_verificar',
    curso_estado TEXT NOT NULL DEFAULT 'pendiente_de_verificar',
    cuatrimestre_estado TEXT NOT NULL DEFAULT 'pendiente_de_verificar',
    ects_estado TEXT NOT NULL DEFAULT 'pendiente_de_verificar',
    tipologia_estado TEXT NOT NULL DEFAULT 'pendiente_de_verificar',
    idioma_estado TEXT NOT NULL DEFAULT 'pendiente_de_verificar',
    fuente_id INTEGER NOT NULL REFERENCES fuente_catalogo (id),
    version_academica TEXT,
    -- Cada *_estado solo admite los dos valores del modelo de verificacion
    -- por campo de design.md.
    CHECK (codigo_estado IN ('verificado', 'pendiente_de_verificar')),
    CHECK (curso_estado IN ('verificado', 'pendiente_de_verificar')),
    CHECK (cuatrimestre_estado IN ('verificado', 'pendiente_de_verificar')),
    CHECK (ects_estado IN ('verificado', 'pendiente_de_verificar')),
    CHECK (tipologia_estado IN ('verificado', 'pendiente_de_verificar')),
    CHECK (idioma_estado IN ('verificado', 'pendiente_de_verificar')),
    -- NULL solo permitido mientras el campo este pendiente de verificar.
    CHECK (codigo_estado = 'pendiente_de_verificar' OR codigo IS NOT NULL),
    CHECK (curso_estado = 'pendiente_de_verificar' OR curso IS NOT NULL),
    CHECK (cuatrimestre_estado = 'pendiente_de_verificar' OR cuatrimestre IS NOT NULL),
    CHECK (ects_estado = 'pendiente_de_verificar' OR ects IS NOT NULL),
    CHECK (tipologia_estado = 'pendiente_de_verificar' OR tipologia IS NOT NULL),
    CHECK (idioma_estado = 'pendiente_de_verificar' OR idioma IS NOT NULL),
    CHECK (cuatrimestre IS NULL OR cuatrimestre IN ('1', '2', 'anual')),
    CHECK (tipologia IS NULL OR tipologia IN ('formacion_basica', 'obligatoria')),
    CHECK (idioma IS NULL OR idioma IN ('es', 'en')),
    CHECK (curso_atribucion IS NULL OR curso_atribucion IN ('guia_docente', 'maquetacion_plan')),
    CHECK (curso IS NULL OR curso BETWEEN 1 AND 4),
    CHECK (ects IS NULL OR ects > 0),
    -- Derivacion de semestre_inicio/semestre_fin a partir de curso y
    -- cuatrimestre (design.md): 1er/2o cuatrimestre -> un unico semestre;
    -- anual -> abarca los dos semestres del curso.
    CHECK (
        curso IS NULL OR cuatrimestre IS NULL
        OR (
            cuatrimestre = '1'
            AND semestre_inicio = (curso - 1) * 2 + 1
            AND semestre_fin = semestre_inicio
        )
        OR (
            cuatrimestre = '2'
            AND semestre_inicio = (curso - 1) * 2 + 2
            AND semestre_fin = semestre_inicio
        )
        OR (
            cuatrimestre = 'anual'
            AND semestre_inicio = (curso - 1) * 2 + 1
            AND semestre_fin = (curso - 1) * 2 + 2
        )
    )
);

CREATE INDEX idx_asignatura_grado_curso_cuatri_tipologia
    ON asignatura (grado_id, curso, cuatrimestre, tipologia);

CREATE TABLE resultado_aprendizaje (
    id INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL,
    texto TEXT,
    fuente_id INTEGER NOT NULL REFERENCES fuente_catalogo (id),
    fecha_documento TEXT,
    estado TEXT NOT NULL DEFAULT 'pendiente_de_verificar',
    CHECK (estado IN ('verificado', 'pendiente_de_verificar')),
    -- Un resultado 'verificado' siempre tiene texto (p. ej. COMP1 queda con
    -- texto NULL mientras su estado sea 'pendiente_de_verificar').
    CHECK (estado <> 'verificado' OR texto IS NOT NULL),
    -- codigo y tipo deben ser coherentes entre si: CONT1..CONT9, HAB1..HAB9,
    -- COMP1..COMP8.
    CHECK (
        (tipo = 'CONT' AND codigo GLOB 'CONT[1-9]')
        OR (tipo = 'HAB' AND codigo GLOB 'HAB[1-9]')
        OR (tipo = 'COMP' AND codigo GLOB 'COMP[1-8]')
    )
);

CREATE TABLE resultado_asignatura (
    id INTEGER PRIMARY KEY,
    asignatura_id INTEGER NOT NULL REFERENCES asignatura (id),
    texto TEXT NOT NULL,
    orden INTEGER,
    fuente_id INTEGER REFERENCES fuente_catalogo (id),
    revision_manual INTEGER NOT NULL DEFAULT 0,
    CHECK (revision_manual IN (0, 1))
);

CREATE TABLE relacion_asignatura_resultado (
    id INTEGER PRIMARY KEY,
    asignatura_id INTEGER NOT NULL REFERENCES asignatura (id),
    resultado_id INTEGER REFERENCES resultado_aprendizaje (id),
    resultado_asignatura_id INTEGER REFERENCES resultado_asignatura (id),
    origen TEXT NOT NULL,
    fuente_id INTEGER REFERENCES fuente_catalogo (id),
    metodo_vinculo TEXT,
    revision_manual INTEGER NOT NULL DEFAULT 0,
    CHECK (origen IN ('documentada', 'inferida')),
    CHECK (revision_manual IN (0, 1)),
    CHECK (metodo_vinculo IS NULL OR metodo_vinculo IN ('texto_identico')),
    -- Exactamente uno de resultado_id (global) y resultado_asignatura_id
    -- (propio de la asignatura) debe estar informado.
    CHECK (
        (resultado_id IS NOT NULL AND resultado_asignatura_id IS NULL)
        OR (resultado_id IS NULL AND resultado_asignatura_id IS NOT NULL)
    ),
    -- Una relacion 'documentada' siempre declara su fuente y su metodo de
    -- vinculo.
    CHECK (origen <> 'documentada' OR (fuente_id IS NOT NULL AND metodo_vinculo IS NOT NULL))
);

-- RN-25: una relacion 'documentada' solo es valida si su fuente es la guia
-- docente de esa misma asignatura. No se puede expresar con un CHECK de
-- columna (requiere consultar `fuente_catalogo`), por lo que se valida con
-- triggers al insertar y al modificar los campos relevantes.
CREATE TRIGGER trg_relacion_insert_fuente_guia_docente
BEFORE INSERT ON relacion_asignatura_resultado
FOR EACH ROW
WHEN NEW.origen = 'documentada'
    AND NOT EXISTS (
        SELECT 1 FROM fuente_catalogo
        WHERE id = NEW.fuente_id
            AND tipo = 'guia_docente'
            AND asignatura_id = NEW.asignatura_id
    )
BEGIN
    SELECT RAISE(ABORT, 'relacion_asignatura_resultado documentada requiere fuente_catalogo.tipo=guia_docente de la misma asignatura (RN-25)');
END;

CREATE TRIGGER trg_relacion_update_fuente_guia_docente
BEFORE UPDATE OF origen, fuente_id, asignatura_id ON relacion_asignatura_resultado
FOR EACH ROW
WHEN NEW.origen = 'documentada'
    AND NOT EXISTS (
        SELECT 1 FROM fuente_catalogo
        WHERE id = NEW.fuente_id
            AND tipo = 'guia_docente'
            AND asignatura_id = NEW.asignatura_id
    )
BEGIN
    SELECT RAISE(ABORT, 'relacion_asignatura_resultado documentada requiere fuente_catalogo.tipo=guia_docente de la misma asignatura (RN-25)');
END;
