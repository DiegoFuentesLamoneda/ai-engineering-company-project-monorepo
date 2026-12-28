-- 001 · Tabla `job_runs`: qué procesos en segundo plano se han ejecutado y cómo acabaron
-- (ticket DEV-53, services/job_runner/README.md).
--
-- Se ejecuta UNA vez en el SQL Editor de Supabase, antes de la primera ejecución.
-- Solo crea: no toca ninguna otra tabla. Se puede repetir sin error.
--
-- No sustituye a `reporting.pipeline_runs`: esa cuenta qué hizo el pipeline por dentro
-- (fases, semanas, registros). Esta, si el proceso nocturno que lo lanza se ejecutó.

BEGIN;

CREATE TABLE IF NOT EXISTS public.job_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_name TEXT NOT NULL,
    -- El día que se procesa, no el día en que se ejecuta.
    target_date DATE NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_job_runs_job_name_target_date
    ON public.job_runs (job_name, target_date);

-- El cerrojo es el propio estado: Postgres no admite dos filas `processing` del mismo
-- proceso, ni aunque dos copias lo intenten en el mismo instante.
CREATE UNIQUE INDEX IF NOT EXISTS one_processing_per_job
    ON public.job_runs (job_name) WHERE status = 'processing';

-- Sin esto, Supabase publicaría la tabla en su API web.
ALTER TABLE public.job_runs ENABLE ROW LEVEL SECURITY;

COMMIT;
