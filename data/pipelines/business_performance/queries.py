"""Lectura del reporte ya calculado, para quien lo publica. Aquí no se calcula nada."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import Connection, RowMapping, text

from .runs import PIPELINE_NAME
from .weeks import check_monday

# Una semana está calculada si alguna corrida la guardó, aunque no dejara ninguna fila:
# así «sin actividad» no se confunde con «sin calcular».
_COMPUTED_WEEK = text(
    """
    select max(week) from reporting.pipeline_runs, unnest(weeks) as week
    where pipeline_name = :pipeline_name
      and (cast(:week_start as date) is null or week = :week_start)
    """
)

_SELECT_ENTRIES = text(
    """
    select office, programme_id, total_material_cost, kits_delivered_count,
           shortage_events_count, cost_variance_events_count, currency
    from reporting.weekly_office_program_performance
    where week_start = :week_start
    order by office, programme_id
    """
)


@dataclass(frozen=True)
class WeeklyPerformance:
    week_start: date
    entries: Sequence[RowMapping]


def get_weekly_performance(
    connection: Connection, week_start: date | None = None
) -> WeeklyPerformance | None:
    """La semana pedida, o la calculada más reciente. `None` si no se ha calculado."""
    if week_start is not None:
        check_monday(week_start)
    parameters: dict[str, Any] = {"pipeline_name": PIPELINE_NAME, "week_start": week_start}
    computed = connection.execute(_COMPUTED_WEEK, parameters).scalar_one()
    if computed is None:
        return None
    entries = connection.execute(_SELECT_ENTRIES, {"week_start": computed}).mappings().all()
    return WeeklyPerformance(computed, entries)
