"""Transformación: de los eventos de una semana a una fila por oficina y programa.

No toca la base de datos. `POST /telemetry/events` es pública y solo comprueba los
nombres de las propiedades, así que aquí cualquier valor puede venir mal, tipo incluido.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from .extract import COST_VARIANCE, INBOUND, OUTBOUND, SHORTAGE, Event

CURRENCY_BY_OFFICE = {"valencia": "EUR", "miami": "USD"}
MAX_CLOCK_AHEAD = timedelta(minutes=5)
MAX_DELAY = timedelta(days=7)

# Cada KPI se calcula para una pareja (office, programme_id).
OfficeProgramme = tuple[str, str]


@dataclass
class PerformanceRow:
    """Una fila del reporte. Los nombres son los de la tabla de destino."""

    office: str
    programme_id: str
    currency: str
    total_material_cost: Decimal = Decimal(0)
    kits_delivered_count: int = 0
    shortage_events_count: int = 0
    cost_variance_events_count: int = 0


@dataclass(frozen=True)
class ValidatedOrders:
    """Los eventos que cuentan para el reporte y el recuento de los que no."""

    orders: list[Event]
    records_extracted: int
    records_duplicated: int = 0
    rejected_reasons: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class TransformedWeek:
    rows: list[PerformanceRow]
    records_extracted: int
    records_duplicated: int = 0
    rejected_reasons: dict[str, int] = field(default_factory=dict)

    @property
    def records_rejected(self) -> int:
        return sum(self.rejected_reasons.values())


def validate_orders(events: list[Event]) -> ValidatedOrders:
    """Descarta los eventos que no cumplen las reglas y las órdenes repetidas."""
    rejected: Counter[str] = Counter()
    seen: set[tuple[str, int]] = set()
    orders: list[Event] = []
    duplicated = 0

    # Por orden de llegada: de una orden repetida se conserva la primera. El
    # `event_id` desempata, para que dos corridas elijan siempre la misma.
    for event in sorted(events, key=lambda e: (e.received_at, e.event_id)):
        reason = rejection_reason(event)
        if reason:
            rejected[reason] += 1
            continue

        order = (event.event_type, event.tags["order_id"])
        if order in seen:
            duplicated += 1
            continue
        seen.add(order)
        orders.append(event)

    return ValidatedOrders(orders, len(events), duplicated, dict(rejected))


def total_material_cost(orders: list[Event]) -> dict[OfficeProgramme, Decimal]:
    """Costo de material por oficina/programa, en la moneda de cada oficina."""
    costs: dict[OfficeProgramme, Decimal] = {}
    for order in orders:
        if order.event_type == INBOUND:
            key = _office_programme(order)
            # `str` antes de `Decimal`: Decimal(12.1) arrastraría el error del float.
            unit_cost = Decimal(str(order.tags["unit_cost"]))
            costs[key] = costs.get(key, Decimal(0)) + order.tags["quantity"] * unit_cost
    return costs


def kits_delivered_count(orders: list[Event]) -> dict[OfficeProgramme, int]:
    """Kits entregados: órdenes de salida, no unidades, como los define el BRIEFING."""
    return _count_by_office_programme(orders, OUTBOUND)


def shortage_events_count(orders: list[Event]) -> dict[OfficeProgramme, int]:
    """Frecuencia de escasez: veces que el stock cayó por debajo del mínimo."""
    return _count_by_office_programme(orders, SHORTAGE)


def cost_variance_events_count(orders: list[Event]) -> dict[OfficeProgramme, int]:
    """Frecuencia de variación de costo: entradas con un costo unitario fuera de lo normal."""
    return _count_by_office_programme(orders, COST_VARIANCE)


def build_rows(
    material_cost: dict[OfficeProgramme, Decimal],
    kits_delivered: dict[OfficeProgramme, int],
    shortages: dict[OfficeProgramme, int],
    cost_variances: dict[OfficeProgramme, int],
) -> list[PerformanceRow]:
    """Una fila por cada oficina y programa que aparezca en algún KPI. Lo que falta es 0."""
    keys = material_cost.keys() | kits_delivered.keys() | shortages.keys() | cost_variances.keys()
    return [
        PerformanceRow(
            office=office,
            programme_id=programme_id,
            currency=CURRENCY_BY_OFFICE[office],
            total_material_cost=material_cost.get((office, programme_id), Decimal(0)),
            kits_delivered_count=kits_delivered.get((office, programme_id), 0),
            shortage_events_count=shortages.get((office, programme_id), 0),
            cost_variance_events_count=cost_variances.get((office, programme_id), 0),
        )
        for office, programme_id in sorted(keys)
    ]


def rejection_reason(event: Event) -> str | None:
    """La primera regla que incumple el evento, o `None` si es válido."""
    tags = event.tags
    office = tags.get("office")
    if not isinstance(office, str) or office not in CURRENCY_BY_OFFICE:
        return "invalid_office"
    if tags.get("currency") != CURRENCY_BY_OFFICE[office]:
        return "currency_mismatch"
    programme_id = tags.get("programme_id")
    if not isinstance(programme_id, str) or not programme_id.strip():
        return "missing_programme_id"
    if not _is_positive_integer(tags.get("order_id")):
        return "invalid_order_id"
    if not _is_positive_integer(tags.get("quantity")):
        return "invalid_quantity"
    if event.event_type == INBOUND and not _is_positive_number(tags.get("unit_cost")):
        return "invalid_unit_cost"
    if not -MAX_CLOCK_AHEAD <= event.received_at - event.timestamp <= MAX_DELAY:
        return "timestamp_out_of_range"
    return None


def _office_programme(order: Event) -> OfficeProgramme:
    return order.tags["office"], order.tags["programme_id"]


def _count_by_office_programme(orders: list[Event], event_type: str) -> dict[OfficeProgramme, int]:
    return dict(Counter(_office_programme(o) for o in orders if o.event_type == event_type))


# En Python, `True` es un entero: hay que excluirlo a mano.
def _is_positive_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def _is_positive_number(value: object) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value > 0
    )
