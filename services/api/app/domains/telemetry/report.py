"""El informe técnico: qué período cubre y qué métricas lleva. No importa `fastapi`.

Los cálculos no están aquí, están en `services/telemetry/analysis.py`. Este
archivo solo decide el período, una vez, y se lo pasa igual a cada función.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from nexova_telemetry.analysis import (
    auth_failure_rate,
    error_rate_by_type,
    events_per_day,
    page_load_by_route,
)
from sqlmodel import Session

from .schemas import ReportPeriod, TelemetryReport

DEFAULT_PERIOD = timedelta(days=7)

# Añadir una métrica al informe es añadirla aquí. La clave del JSON es el nombre de la función.
METRICS = (events_per_day, error_rate_by_type, page_load_by_route, auth_failure_rate)


class InvalidPeriodError(Exception):
    def __init__(self) -> None:
        super().__init__(
            "El inicio del período tiene que ser anterior al fin. "
            "Sin start_date se usan los últimos 7 días; sin end_date, ahora."
        )


def resolve_period(
    start_date: datetime | None, end_date: datetime | None, now: datetime | None = None
) -> ReportPeriod:
    """El período `[inicio, fin)` en UTC. Lo que no se pide sale de `now`."""
    now = now or datetime.now(UTC)
    start = start_date or now - DEFAULT_PERIOD
    end = end_date or now
    if start >= end:
        raise InvalidPeriodError()
    return ReportPeriod(from_=start, to=end)


def build_report(session: Session, period: ReportPeriod) -> TelemetryReport:
    connection = session.connection()
    return TelemetryReport(
        period=period,
        metrics={metric.__name__: metric(connection, period.from_, period.to) for metric in METRICS},
    )
