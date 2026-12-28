"""Extracción: los eventos crudos de una semana, sin filtrar valores ni calcular."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, bindparam, text

from .weeks import week_bounds

INBOUND = "inbound_order_created"
OUTBOUND = "outbound_order_created"
SHORTAGE = "stock_threshold_triggered"
COST_VARIANCE = "kit_cost_variance_detected"
EVENT_TYPES = (INBOUND, OUTBOUND, SHORTAGE, COST_VARIANCE)

# Sin `user_id` ni `session_id`: el reporte no habla de personas.
_SELECT_EVENTS = text(
    """
    select event_id, event_type, "timestamp", received_at, tags
    from public.telemetry_events
    where event_type in :event_types
      and "timestamp" >= :week_start
      and "timestamp" <  :week_end
      and received_at <= :received_until
    """
).bindparams(bindparam("event_types", expanding=True))

_COUNT_ALL_EVENTS = text(
    """
    select count(*)
    from public.telemetry_events
    where "timestamp" >= :week_start
      and "timestamp" <  :week_end
      and received_at <= :received_until
    """
)


@dataclass(frozen=True)
class Event:
    event_id: UUID
    event_type: str
    timestamp: datetime
    received_at: datetime
    tags: dict[str, Any]


@dataclass(frozen=True)
class ExtractedWeek:
    events: list[Event]
    # Eventos de cualquier tipo. Separa «no hubo órdenes» de «la telemetría no funcionaba».
    source_events_total: int


def extract_week(
    connection: Connection, week_start: date, received_until: datetime
) -> ExtractedWeek:
    start, end = week_bounds(week_start)
    period = {"week_start": start, "week_end": end, "received_until": received_until}
    rows = connection.execute(_SELECT_EVENTS, {**period, "event_types": EVENT_TYPES})
    return ExtractedWeek(
        events=[Event(**row) for row in rows.mappings()],
        source_events_total=connection.execute(_COUNT_ALL_EVENTS, period).scalar_one(),
    )
