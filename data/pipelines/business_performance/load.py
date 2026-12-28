"""Carga: deja la semana en `reporting` exactamente como salió de la transformación."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date

from sqlalchemy import Connection, text

from .transform import TransformedWeek

_UPSERT = text(
    """
    insert into reporting.weekly_office_program_performance as destination (
      office, programme_id, week_start, total_material_cost, kits_delivered_count,
      shortage_events_count, cost_variance_events_count, currency
    )
    values (
      :office, :programme_id, :week_start, :total_material_cost, :kits_delivered_count,
      :shortage_events_count, :cost_variance_events_count, :currency
    )
    on conflict (office, programme_id, week_start) do update set
      total_material_cost        = excluded.total_material_cost,
      kits_delivered_count       = excluded.kits_delivered_count,
      shortage_events_count      = excluded.shortage_events_count,
      cost_variance_events_count = excluded.cost_variance_events_count,
      currency                   = excluded.currency,
      computed_at                = now()
    """
)

# `now()` vale lo mismo durante toda la transacción: las filas recién escritas la
# llevan en `computed_at`, y las demás de la semana son las que ya no tienen eventos.
_DELETE_LEFTOVERS = text(
    """
    delete from reporting.weekly_office_program_performance
    where week_start = :week_start and computed_at <> now()
    """
)

_WEEK_HAS_ROWS = text(
    """
    select exists (
      select from reporting.weekly_office_program_performance where week_start = :week_start
    )
    """
)


class SourceVanishedError(RuntimeError):
    """No hay ningún evento donde antes los había: es una avería, no una semana tranquila."""


def load_week(connection: Connection, week_start: date, week: TransformedWeek) -> int:
    """Guarda la semana y devuelve cuántas filas ha escrito.

    Quien llama abre la transacción (`engine.begin()`): el upsert y el borrado de las
    sobrantes entran juntos o no entra nada.
    """
    parameters = {"week_start": week_start}
    if week.records_extracted == 0 and connection.execute(_WEEK_HAS_ROWS, parameters).scalar_one():
        raise SourceVanishedError(
            f"La semana del {week_start} ya tenía filas y ahora no hay eventos. No se toca."
        )
    if week.rows:
        connection.execute(_UPSERT, [{**asdict(row), **parameters} for row in week.rows])
    connection.execute(_DELETE_LEFTOVERS, parameters)
    return len(week.rows)
