"""Qué semanas hay que calcular en una corrida."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import Connection, bindparam, text

from .extract import EVENT_TYPES
from .transform import MAX_DELAY
from .weeks import check_requested_week, current_week_start, last_closed_week, week_bounds

# Un evento puede recibir su hora antes de la corrida anterior y guardarse después.
# Releerlo no duplica nada: la semana se recalcula entera.
OVERLAP = timedelta(minutes=10)

# Los que llegan con más retraso del admitido no cuentan: la transformación los descarta,
# y `POST /telemetry/events` es pública. Sin este filtro, un evento con fecha de hace
# tres años haría recalcular una semana cuyos eventos ya se han borrado.
_WEEKS_WITH_NEW_EVENTS = text(
    """
    select distinct date_trunc('week', "timestamp" at time zone 'UTC')::date
    from public.telemetry_events
    where event_type in :event_types
      and received_at >  :received_after
      and received_at <= :received_until
      and received_at - "timestamp" <= :max_delay
      and "timestamp" <  :current_week_start
    """
).bindparams(bindparam("event_types", expanding=True))


def weeks_to_compute(
    connection: Connection,
    requested: date | None,
    received_until: datetime,
    last_received_until: datetime | None,
) -> list[date]:
    """La semana pedida o, sin pedir ninguna, la última cerrada y las que tengan eventos nuevos."""
    if requested is not None:
        check_requested_week(requested, received_until)
        return [requested]

    weeks = {last_closed_week(received_until)}
    # Sin corridas anteriores no hay marca desde la que mirar: el histórico se calcula
    # con `backfill_weekly_performance`.
    if last_received_until is not None:
        current_week, _ = week_bounds(current_week_start(received_until))
        weeks.update(
            connection.scalars(
                _WEEKS_WITH_NEW_EVENTS,
                {
                    "event_types": EVENT_TYPES,
                    "received_after": last_received_until - OVERLAP,
                    "received_until": received_until,
                    "max_delay": MAX_DELAY,
                    "current_week_start": current_week,
                },
            )
        )
    return sorted(weeks)
