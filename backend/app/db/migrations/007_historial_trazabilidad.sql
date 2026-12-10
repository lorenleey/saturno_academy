-- Migracion 007: historial, trazabilidad y auditoria (Sistema 01,
-- Saturno Academy UFV)
--
-- Tablas de "Historial, trazabilidad y auditoria" (design.md, seccion
-- "Modelo de datos SQLite"): versiones anteriores de informacion temporal
-- (`historial_version`), traza minima sin contenido de ediciones de datos
-- declarados estables y de eliminaciones de datos opcionales
-- (`registro_modificacion`, `registro_eliminacion`), auditoria de acceso
-- del mentor (`acceso_mentor_log`) y control de la proyeccion a Neo4j
-- (`grafo_proyeccion_estado`).
--
-- Estas cinco tablas son deliberadamente genericas/polimorficas: no
-- llevan `REFERENCES` obligatorias hacia las tablas de informacion
-- temporal y opcional de la migracion 006 (`interes`, `objetivo`,
-- `disponibilidad`, `preferencia_aprendizaje`, `necesidad_funcional`),
-- que se crea en paralelo. En su lugar usan `categoria` (texto libre
-- documentado en el servicio, sin catalogo cerrado en esta migracion) y
-- `entidad_id` (identificador numerico sin FK, polimorfico segun
-- `categoria`) para no depender de su existencia ni de su orden de
-- aplicacion.
--
-- RN-12/RN-13: `registro_modificacion` y `registro_eliminacion` nunca
-- guardan contenido ni referencia a la entidad concreta (solo fecha,
-- categoria y usuario): no se puede reconstruir el valor anterior ni la
-- fila afectada a partir de ellas.
-- RN-16/REQ-20 AC4/REQ-23 AC3: `acceso_mentor_log` registra todo intento
-- de acceso de un mentor (permitido o denegado), incluido el caso de un
-- `estudiante_id_solicitado` que no existe (respuesta uniforme de la
-- tarea 3.5); por eso esa columna no lleva `REFERENCES` (el id solicitado
-- puede no corresponder a ningun usuario real).
-- RN-26: `historial_version` se purga por completo al eliminar el dato
-- (ver "Politica de historial y eliminacion" en design.md); esta
-- migracion solo crea la tabla, la purga la implementa el servicio.
--
-- Requisitos: REQ-08, REQ-14, REQ-17, REQ-18, REQ-20, RN-12, RN-13,
-- RN-16, RN-26.

-- Versiones anteriores de informacion temporal (intereses, objetivos,
-- disponibilidad/contexto, preferencias de aprendizaje). Las necesidades
-- funcionales quedan fuera de `categoria` a proposito: design.md indica
-- que no tienen historial de valores. `UNIQUE(categoria, entidad_id,
-- version_n)` impide registrar dos veces la misma version de la misma
-- entidad.
CREATE TABLE historial_version (
    id INTEGER PRIMARY KEY,
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    categoria TEXT NOT NULL,
    entidad_id INTEGER NOT NULL,
    version_n INTEGER NOT NULL,
    snapshot_json TEXT NOT NULL,
    valido_desde TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    valido_hasta TEXT,
    CHECK (categoria IN ('intereses', 'objetivos', 'contexto_disponibilidad', 'preferencias_aprendizaje')),
    CHECK (version_n >= 1),
    UNIQUE (categoria, entidad_id, version_n)
);

CREATE INDEX idx_historial_version_entidad ON historial_version (categoria, entidad_id);
CREATE INDEX idx_historial_version_estudiante ON historial_version (estudiante_id);

-- Traza minima de una edicion de un dato declarado estable (experiencias,
-- competencias declaradas): solo fecha y categoria, sin el valor anterior
-- ni cual fila cambio (REQ-08 AC1, RN-12).
CREATE TABLE registro_modificacion (
    id INTEGER PRIMARY KEY,
    fecha TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    categoria TEXT NOT NULL,
    usuario_id INTEGER NOT NULL REFERENCES usuario (id)
);

CREATE INDEX idx_registro_modificacion_usuario ON registro_modificacion (usuario_id);

-- Traza minima de la eliminacion de un dato opcional: solo fecha,
-- categoria y usuario, sin contenido ni referencia a la entidad borrada
-- (REQ-08 AC4, REQ-18 AC5, RN-12, RN-13).
CREATE TABLE registro_eliminacion (
    id INTEGER PRIMARY KEY,
    fecha TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    categoria TEXT NOT NULL,
    usuario_id INTEGER NOT NULL REFERENCES usuario (id)
);

CREATE INDEX idx_registro_eliminacion_usuario ON registro_eliminacion (usuario_id);

-- Auditoria de acceso del mentor (REQ-20 AC4, REQ-23 AC3). `mentor_id`
-- siempre es un usuario autenticado real, pero `estudiante_id_solicitado`
-- no lleva `REFERENCES`: debe poder registrar tambien el intento de
-- acceder a un `student_id` que no existe, con la misma forma de fila
-- que uno sin asignacion activa (respuesta uniforme de la tarea 3.5).
CREATE TABLE acceso_mentor_log (
    id INTEGER PRIMARY KEY,
    mentor_id INTEGER NOT NULL REFERENCES usuario (id),
    estudiante_id_solicitado INTEGER NOT NULL,
    recurso TEXT NOT NULL,
    resultado TEXT NOT NULL,
    fecha TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (resultado IN ('permitido', 'denegado'))
);

CREATE INDEX idx_acceso_mentor_log_mentor ON acceso_mentor_log (mentor_id);
CREATE INDEX idx_acceso_mentor_log_estudiante_solicitado ON acceso_mentor_log (estudiante_id_solicitado);

-- Control de la proyeccion a Neo4j (evolucion futura, opcional segun
-- design.md): una fila por estudiante con la version proyectada y si la
-- ultima proyeccion quedo sincronizada u obsoleta. Un fallo del proyector
-- nunca falla la operacion de usuario: solo marca `estado='obsoleto'`.
CREATE TABLE grafo_proyeccion_estado (
    estudiante_id INTEGER PRIMARY KEY REFERENCES usuario (id),
    version_proyectada INTEGER NOT NULL DEFAULT 0,
    sincronizado_en TEXT,
    estado TEXT NOT NULL DEFAULT 'pendiente',
    CHECK (estado IN ('pendiente', 'sincronizado', 'obsoleto'))
);
