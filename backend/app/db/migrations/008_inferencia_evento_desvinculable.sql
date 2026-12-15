-- Migracion 008: trazabilidad minima desvinculable de las inferencias
-- (Sistema 01, Saturno Academy UFV)
--
-- `inferencia_evento.competencia_estudiante_id` pasa a admitir NULL con
-- `ON DELETE SET NULL`.
--
-- Motivo: una inferida sin evidencia sustentante no es valida y se elimina
-- (REQ-06 AC4). Hasta ahora sus eventos de confirmacion/rechazo se borraban con
-- ella, lo que dejaba sin cumplir REQ-07 AC4 ("conservar la trazabilidad de
-- confirmaciones y rechazos con fecha y usuario"). Con este cambio, al eliminar
-- la inferencia el evento se conserva SOLO con su id, accion, fecha y usuario,
-- sin ninguna referencia a la competencia: es el mismo patron de trazabilidad
-- minima de `registro_eliminacion` (RN-12, RN-13, RN-26). No se guarda ninguna
-- copia de evidencias, explicaciones, puntuaciones ni contenido derivado.
--
-- Los eventos existentes se conservan tal cual (mismo `id`). Esta migracion no
-- intenta reconstruir eventos que se hubieran eliminado antes de aplicarla.
--
-- SQLite no admite `ALTER TABLE ... ALTER COLUMN`, asi que se recrea la tabla
-- (patron estandar: crear la nueva, copiar, borrar la antigua y renombrar). Nada
-- referencia a `inferencia_evento`, por lo que no hace falta desactivar las
-- claves foraneas. Todo va en una unica transaccion: si algo falla, el runner
-- hace rollback y la tabla original queda intacta.
--
-- Requisitos: REQ-06 (AC4), REQ-07 (AC4), RN-12, RN-13, RN-26.

BEGIN;

CREATE TABLE inferencia_evento_nueva (
    id INTEGER PRIMARY KEY,
    -- NULL cuando la inferencia asociada ya fue eliminada (trazabilidad desvinculada).
    competencia_estudiante_id INTEGER REFERENCES competencia_estudiante (id) ON DELETE SET NULL,
    accion TEXT NOT NULL,
    fecha TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    usuario_id INTEGER NOT NULL REFERENCES usuario (id),
    CHECK (accion IN ('confirmada', 'rechazada', 'reabierta_por_evidencia'))
);

INSERT INTO inferencia_evento_nueva (id, competencia_estudiante_id, accion, fecha, usuario_id)
SELECT id, competencia_estudiante_id, accion, fecha, usuario_id
FROM inferencia_evento;

DROP TABLE inferencia_evento;

ALTER TABLE inferencia_evento_nueva RENAME TO inferencia_evento;

CREATE INDEX idx_inferencia_evento_competencia_estudiante
    ON inferencia_evento (competencia_estudiante_id);

COMMIT;
