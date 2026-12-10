-- Migracion 001: usuarios y asignaciones (Sistema 01, Saturno Academy UFV)
--
-- Tablas base de autenticacion/autorizacion (design.md, seccion
-- "Usuarios y asignaciones"): usuarios demo sembrados, asignaciones
-- mentor-estudiante y la fila de control por estudiante en
-- `perfil_estudiante`.
--
-- Requisitos: REQ-01, REQ-20, REQ-23.

CREATE TABLE usuario (
    id INTEGER PRIMARY KEY,
    nombre_demo TEXT NOT NULL,
    rol TEXT NOT NULL,
    es_sintetico INTEGER NOT NULL DEFAULT 1,
    CHECK (rol IN ('estudiante', 'mentor')),
    CHECK (es_sintetico = 1)
);

CREATE TABLE asignacion (
    id INTEGER PRIMARY KEY,
    mentor_id INTEGER NOT NULL REFERENCES usuario (id),
    estudiante_id INTEGER NOT NULL REFERENCES usuario (id),
    activa INTEGER NOT NULL DEFAULT 1,
    desde TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    hasta TEXT,
    UNIQUE (mentor_id, estudiante_id),
    CHECK (activa IN (0, 1))
);

CREATE INDEX idx_asignacion_mentor_activa ON asignacion (mentor_id, activa);

-- El rol de mentor_id/estudiante_id no se puede expresar con un CHECK de
-- columna (requiere consultar otra tabla), por lo que se valida con
-- triggers tanto al insertar como al reasignar (design.md: "checks de rol
-- via trigger").
CREATE TRIGGER trg_asignacion_insert_rol_mentor
BEFORE INSERT ON asignacion
FOR EACH ROW
WHEN (SELECT rol FROM usuario WHERE id = NEW.mentor_id) IS NOT 'mentor'
BEGIN
    SELECT RAISE(ABORT, 'asignacion.mentor_id debe referenciar un usuario con rol=mentor');
END;

CREATE TRIGGER trg_asignacion_insert_rol_estudiante
BEFORE INSERT ON asignacion
FOR EACH ROW
WHEN (SELECT rol FROM usuario WHERE id = NEW.estudiante_id) IS NOT 'estudiante'
BEGIN
    SELECT RAISE(ABORT, 'asignacion.estudiante_id debe referenciar un usuario con rol=estudiante');
END;

CREATE TRIGGER trg_asignacion_update_rol_mentor
BEFORE UPDATE OF mentor_id ON asignacion
FOR EACH ROW
WHEN (SELECT rol FROM usuario WHERE id = NEW.mentor_id) IS NOT 'mentor'
BEGIN
    SELECT RAISE(ABORT, 'asignacion.mentor_id debe referenciar un usuario con rol=mentor');
END;

CREATE TRIGGER trg_asignacion_update_rol_estudiante
BEFORE UPDATE OF estudiante_id ON asignacion
FOR EACH ROW
WHEN (SELECT rol FROM usuario WHERE id = NEW.estudiante_id) IS NOT 'estudiante'
BEGIN
    SELECT RAISE(ABORT, 'asignacion.estudiante_id debe referenciar un usuario con rol=estudiante');
END;

CREATE TABLE perfil_estudiante (
    usuario_id INTEGER PRIMARY KEY REFERENCES usuario (id),
    expediente_actualizado_en TEXT,
    perfil_actualizado_en TEXT,
    graph_version INTEGER NOT NULL DEFAULT 0
);
