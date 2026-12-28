-- 001 · Tabla `failed_tasks`: las tareas de la cola que han agotado sus reintentos, la
-- «dead letter queue» (ticket DEV-55, services/task_queue/README.md).
--
-- Se ejecuta UNA vez en el SQL Editor de Supabase. Solo crea: no toca ninguna otra
-- tabla. Se puede repetir sin error.

BEGIN;

CREATE TABLE IF NOT EXISTS public.failed_tasks (
    -- El mismo que devolvió la API. Una tarea tiene como mucho una fila.
    task_id UUID PRIMARY KEY,
    task_name TEXT NOT NULL,
    -- Con qué se llamó, para poder lanzarla otra vez. Solo referencias, nunca datos.
    arguments JSONB NOT NULL DEFAULT '{}'::jsonb,
    -- En qué intento se rindió. El primero es el 1.
    attempt SMALLINT NOT NULL CHECK (attempt >= 1),
    error_message TEXT NOT NULL,
    -- Cuándo falló, que puede ser antes de guardar la fila.
    failed_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_failed_tasks_failed_at ON public.failed_tasks (failed_at);

-- Sin esto, Supabase publicaría la tabla en su API web.
ALTER TABLE public.failed_tasks ENABLE ROW LEVEL SECURITY;

COMMIT;
