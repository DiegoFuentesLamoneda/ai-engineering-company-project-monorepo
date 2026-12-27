-- 001 · Esquema `reporting`: el destino del pipeline de desempeño de negocio
-- (data/pipelines/PIPELINE_DESIGN.md, sección 2.5).
--
-- Se ejecuta UNA vez en el SQL Editor de Supabase, antes de la primera corrida.
-- Solo crea: no toca telemetry_events ni ninguna otra tabla. Se puede repetir.

BEGIN;

CREATE SCHEMA IF NOT EXISTS reporting;

-- Definida en el BRIEFING (docs/contexts/06b-data-pipelines.es.md, sección 5).
CREATE TABLE IF NOT EXISTS reporting.weekly_office_program_performance (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    office TEXT NOT NULL,
    programme_id TEXT NOT NULL,
    week_start DATE NOT NULL,
    total_material_cost NUMERIC NOT NULL DEFAULT 0,
    kits_delivered_count INTEGER NOT NULL DEFAULT 0,
    shortage_events_count INTEGER NOT NULL DEFAULT 0,
    cost_variance_events_count INTEGER NOT NULL DEFAULT 0,
    currency TEXT NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- La base de la idempotencia: el upsert se apoya en este constraint.
    UNIQUE (office, programme_id, week_start)
);

-- La API web de Supabase no debe publicar los costos.
ALTER TABLE reporting.weekly_office_program_performance ENABLE ROW LEVEL SECURITY;

-- Una fila por corrida (PIPELINE_DESIGN.md, sección 3.3).
CREATE TABLE IF NOT EXISTS reporting.pipeline_runs (
    run_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pipeline_name TEXT NOT NULL,
    trigger TEXT NOT NULL CHECK (trigger IN ('schedule', 'manual')),
    requested_week_start DATE,
    weeks DATE[] NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'completed', 'failed')),
    phase TEXT NOT NULL DEFAULT 'resolve_weeks'
        CHECK (phase IN ('resolve_weeks', 'extract', 'transform', 'load')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    received_until TIMESTAMPTZ,
    source_events_total INTEGER NOT NULL DEFAULT 0,
    records_extracted INTEGER NOT NULL DEFAULT 0,
    records_rejected INTEGER NOT NULL DEFAULT 0,
    rejected_reasons JSONB NOT NULL DEFAULT '{}',
    records_duplicated INTEGER NOT NULL DEFAULT 0,
    records_loaded INTEGER NOT NULL DEFAULT 0,
    error_message TEXT
);

-- El cerrojo: como mucho una corrida en marcha por pipeline.
CREATE UNIQUE INDEX IF NOT EXISTS one_running_per_pipeline
    ON reporting.pipeline_runs (pipeline_name) WHERE status = 'running';

ALTER TABLE reporting.pipeline_runs ENABLE ROW LEVEL SECURITY;

COMMIT;
