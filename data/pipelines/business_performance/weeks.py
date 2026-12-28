"""Semanas ISO en UTC. Una semana se nombra por su lunes, `week_start`."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

ONE_WEEK = timedelta(weeks=1)
# Los eventos se conservan 24 meses. Recalcular una semana a medio borrar rebajaría sus cifras.
RETENTION = timedelta(days=730)


class InvalidWeekError(ValueError):
    """La semana pedida no se puede calcular."""


def current_week_start(now: datetime) -> date:
    """El lunes de la semana en curso, que todavía no se publica."""
    today = now.astimezone(UTC).date()
    return today - timedelta(days=today.weekday())


def last_closed_week(now: datetime) -> date:
    return current_week_start(now) - ONE_WEEK


def week_bounds(week_start: date) -> tuple[datetime, datetime]:
    """`[lunes 00:00, lunes siguiente 00:00)` en UTC."""
    start = datetime.combine(week_start, time.min, tzinfo=UTC)
    return start, start + ONE_WEEK


def check_monday(week_start: date) -> None:
    if week_start.weekday() != 0:
        raise InvalidWeekError(f"{week_start} no es lunes: una semana se pide por su lunes.")


def check_requested_week(week_start: date, now: datetime) -> None:
    check_monday(week_start)
    if week_start >= current_week_start(now):
        raise InvalidWeekError(f"La semana del {week_start} todavía no ha terminado.")
    if week_start < now.astimezone(UTC).date() - RETENTION:
        raise InvalidWeekError(f"La semana del {week_start} tiene más de 24 meses.")
