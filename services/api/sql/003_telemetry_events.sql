-- 003 · Tabla de los eventos de telemetría
--
-- Crea la misma tabla que declara app/domains/telemetry/models.py. La API
-- también la crearía al arrancar si faltara (`create_all`); el script deja a la
-- vista qué se crea y permite hacerlo antes de desplegar.
--
-- Solo crea. No toca ninguna otra tabla y se puede repetir sin error.

BEGIN;

CREATE TABLE IF NOT EXISTS public.telemetry_events (
    -- El eventId del backoffice: un reintento lo repite y no se guarda dos veces.
    event_id UUID PRIMARY KEY,
    event_type VARCHAR NOT NULL,
    -- Cuándo ocurrió, según el reloj del navegador.
    "timestamp" TIMESTAMPTZ NOT NULL,
    -- Cuándo llegó, según la API. La diferencia delata un reloj mal puesto.
    received_at TIMESTAMPTZ NOT NULL,
    -- Qué aplicación lo emitió.
    service VARCHAR NOT NULL,
    user_id UUID,
    session_id UUID,
    -- Las properties del evento.
    tags JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_telemetry_events_timestamp ON public.telemetry_events ("timestamp");
CREATE INDEX IF NOT EXISTS ix_telemetry_events_event_type ON public.telemetry_events (event_type);
CREATE INDEX IF NOT EXISTS ix_telemetry_events_tags ON public.telemetry_events USING gin (tags);

-- Sin esto, Supabase publicaría la tabla en su API web (ver app/database.py).
ALTER TABLE public.telemetry_events ENABLE ROW LEVEL SECURITY;

COMMIT;
