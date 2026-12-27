-- 002 · Clasificar los activos del ticket NXV-0201 para las métricas
--
-- Se ejecuta después del 001. Este SÍ escribe en filas que ya existen, pero solo
-- rellena huecos: `IS NULL` evita pisar un valor que alguien haya puesto.
--
-- El papel (NXV-OFF-001) no aparece: el material de oficina no tiene tipo en el
-- BRIEFING y no genera métricas.

BEGIN;

UPDATE public.asset SET product_category = 'training_kit'
WHERE sku = 'NXV-TRN-001' AND product_category IS NULL;

UPDATE public.asset SET programme_id = 'liderazgo-basico'
WHERE sku = 'NXV-TRN-001' AND programme_id IS NULL;

UPDATE public.asset SET product_category = 'onboarding_equipment'
WHERE sku IN ('NXV-IT-001', 'NXV-IT-002', 'NXV-PER-001', 'NXV-PER-002') AND product_category IS NULL;

-- El BRIEFING solo pone ejemplos de programas de formación. El área de los
-- equipos, `onboarding`, la decidió Diego (24/12/2026).
UPDATE public.asset SET programme_id = 'onboarding'
WHERE product_category = 'onboarding_equipment' AND programme_id IS NULL;

COMMIT;
