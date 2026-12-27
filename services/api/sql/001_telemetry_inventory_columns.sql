-- 001 · Columnas que piden las métricas obligatorias de inventario
-- (docs/telemetry/telemetry-plan.md, requisitos R1 a R4).
--
-- Se ejecuta UNA vez en el SQL Editor de Supabase, ANTES de arrancar la versión
-- de la API que las usa. `create_all` crea tablas que faltan, pero no añade
-- columnas a las que ya existen: sin este script, el inventario daría error.
--
-- Solo añade. No borra ni cambia ninguna fila:
--   · Las columnas nuevas aceptan nulos o traen un valor inicial, así que la
--     versión anterior de la API sigue funcionando con la base ya cambiada.
--   · IF NOT EXISTS: se puede repetir sin error.
--   · Todo va en una transacción: o entra entero o no entra nada.

BEGIN;

-- Si otra consulta tiene la tabla ocupada, abandona a los 5 segundos en vez de
-- dejar la aplicación esperando.
SET LOCAL lock_timeout = '5s';

ALTER TABLE public.asset
    -- R1. Tipo de material. Vacío en el material de oficina.
    ADD COLUMN IF NOT EXISTS product_category VARCHAR
        CONSTRAINT asset_product_category_valid
        CHECK (product_category IN ('training_kit', 'certification', 'onboarding_equipment')),
    -- R2. Programa o área del material, por ejemplo ventas-b2b.
    ADD COLUMN IF NOT EXISTS programme_id VARCHAR,
    -- R3. Por debajo de este número hay que reponer.
    ADD COLUMN IF NOT EXISTS min_stock INTEGER NOT NULL DEFAULT 6
        CONSTRAINT asset_min_stock_positive CHECK (min_stock >= 1);

ALTER TABLE public.asset_entry
    -- R4. Costo por unidad: euros en Valencia, dólares en Miami.
    ADD COLUMN IF NOT EXISTS unit_cost NUMERIC(10, 2)
        CONSTRAINT asset_entry_unit_cost_positive CHECK (unit_cost > 0);

COMMIT;
