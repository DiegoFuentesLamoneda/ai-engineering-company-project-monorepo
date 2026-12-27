"""Datos semilla del inventario: los del ticket NXV-0201 («Datos Semilla»).

Los 6 activos son literales del ticket. Las órdenes cumplen sus mínimos:

- Entradas (mínimo 4): 2 de `NXV-IT-001` (10 y 5 unidades) y al menos 1 de
  otros dos activos. Proveedores con los nombres de ejemplo del ticket.
- Salidas (mínimo 3): al menos una `allocation` con `assigned_to` y un
  `consumption` sin él, sin superar nunca lo que entró.

Las órdenes apuntan al activo por su SKU, porque el `id` lo pone Postgres al
insertarlo. Cada orden es de la oficina de su activo (decisión A).

Lo que el ticket no trae y hace falta para las métricas:

- `product_category` y `programme_id`, con valores del BRIEFING de telemetría
  (`CONTEXT.md`). El papel no tiene tipo de material. El `onboarding` de los
  equipos no está en el BRIEFING: lo decidió Diego (24/12/2026).
- `unit_cost`: costos de ejemplo, en la moneda de la oficina.

Stock resultante, entradas menos salidas:

| SKU | Activo | Oficina | Entradas | Salidas | Stock |
| --- | --- | --- | --- | --- | --- |
| NXV-IT-001 | Portátil 14" Business | Valencia | 10 + 5 | 2 | 13 |
| NXV-IT-002 | Portátil 14" Business | Miami | 6 | 0 | 6 |
| NXV-PER-001 | Ratón ergonómico | Valencia | 0 | 0 | 0 |
| NXV-PER-002 | Hub USB-C | Miami | 12 | 3 | 9 |
| NXV-OFF-001 | Resma de papel A4 | Valencia | 40 | 15 | 25 |
| NXV-TRN-001 | Cuaderno de formación en liderazgo | Valencia | 0 | 0 | 0 |
"""

from __future__ import annotations

ASSETS_SEED: list[dict] = [
    {
        "name": 'Portátil 14" Business',
        "sku": "NXV-IT-001",
        "category": "hardware",
        "office": "Valencia",
        "product_category": "onboarding_equipment",
        "programme_id": "onboarding",
    },
    {
        "name": 'Portátil 14" Business',
        "sku": "NXV-IT-002",
        "category": "hardware",
        "office": "Miami",
        "product_category": "onboarding_equipment",
        "programme_id": "onboarding",
    },
    {
        "name": "Ratón ergonómico",
        "sku": "NXV-PER-001",
        "category": "peripherals",
        "office": "Valencia",
        "product_category": "onboarding_equipment",
        "programme_id": "onboarding",
    },
    {
        "name": "Hub USB-C",
        "sku": "NXV-PER-002",
        "category": "peripherals",
        "office": "Miami",
        "product_category": "onboarding_equipment",
        "programme_id": "onboarding",
    },
    {"name": "Resma de papel A4", "sku": "NXV-OFF-001", "category": "office_supplies", "office": "Valencia"},
    {
        "name": "Cuaderno de formación en liderazgo",
        "sku": "NXV-TRN-001",
        "category": "training_materials",
        "office": "Valencia",
        "product_category": "training_kit",
        "programme_id": "liderazgo-basico",
    },
]

ENTRIES_SEED: list[dict] = [
    {
        "sku": "NXV-IT-001",
        "quantity": 10,
        "supplier": "TechDistrib Valencia S.L.",
        "office": "Valencia",
        "unit_cost": "890.00",
    },
    {
        "sku": "NXV-IT-001",
        "quantity": 5,
        "supplier": "TechDistrib Valencia S.L.",
        "office": "Valencia",
        "unit_cost": "905.00",
    },
    {
        "sku": "NXV-IT-002",
        "quantity": 6,
        "supplier": "Office Depot Miami",
        "office": "Miami",
        "unit_cost": "940.00",
    },
    {
        "sku": "NXV-PER-002",
        "quantity": 12,
        "supplier": "Office Depot Miami",
        "office": "Miami",
        "unit_cost": "32.50",
    },
    {
        "sku": "NXV-OFF-001",
        "quantity": 40,
        "supplier": "TechDistrib Valencia S.L.",
        "office": "Valencia",
        "unit_cost": "4.20",
    },
]

EXITS_SEED: list[dict] = [
    {
        "sku": "NXV-IT-001",
        "quantity": 2,
        "exit_type": "allocation",
        "assigned_to": "Lucía Ferrer",
        "office": "Valencia",
    },
    {
        "sku": "NXV-PER-002",
        "quantity": 3,
        "exit_type": "allocation",
        "assigned_to": "Daniel Ortiz",
        "office": "Miami",
    },
    {"sku": "NXV-OFF-001", "quantity": 15, "exit_type": "consumption", "assigned_to": None, "office": "Valencia"},
]
