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
class TransformedWeek:
    rows: list[PerformanceRow]
    records_extracted: int
    records_duplicated: int = 0
    rejected_reasons: dict[str, int] = field(default_factory=dict)

    @property
    def records_rejected(self) -> int:
        return sum(self.rejected_reasons.values())


def transform_week(events: list[Event]) -> TransformedWeek:
    rejected: Counter[str] = Counter()
    seen: set[tuple[str, int]] = set()
    duplicated = 0
    rows: dict[tuple[str, str], PerformanceRow] = {}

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

        office, programme_id = event.tags["office"], event.tags["programme_id"]
        row = rows.setdefault(
            (office, programme_id),
            PerformanceRow(office, programme_id, CURRENCY_BY_OFFICE[office]),
        )
        _add_to_row(row, event)

    return TransformedWeek(
        rows=[rows[key] for key in sorted(rows)],
        records_extracted=len(events),
        records_duplicated=duplicated,
        rejected_reasons=dict(rejected),
    )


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


def _add_to_row(row: PerformanceRow, event: Event) -> None:
    if event.event_type == INBOUND:
        # `str` antes de `Decimal`: Decimal(12.1) arrastraría el error del float.
        unit_cost = Decimal(str(event.tags["unit_cost"]))
        row.total_material_cost += event.tags["quantity"] * unit_cost
    elif event.event_type == OUTBOUND:
        # Órdenes de salida, no unidades: es la definición del campo en el BRIEFING.
        row.kits_delivered_count += 1
    elif event.event_type == SHORTAGE:
        row.shortage_events_count += 1
    elif event.event_type == COST_VARIANCE:
        row.cost_variance_events_count += 1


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
