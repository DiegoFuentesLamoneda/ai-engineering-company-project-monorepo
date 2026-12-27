"""El registro de corridas, `reporting.pipeline_runs`, que hace también de cerrojo.

Todas las funciones se pueden repetir con el mismo `run_id` sin cambiar el resultado:
una conexión que se corta justo tras guardar hace que Prefect las llame otra vez.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import Connection, RowMapping, text
from sqlalchemy.exc import DBAPIError

from .transform import TransformedWeek

PIPELINE_NAME = "weekly_office_program_performance"
MAX_ERROR_LENGTH = 500

Trigger = Literal["schedule", "manual"]
Phase = Literal["resolve_weeks", "extract", "transform", "load"]

# El pipeline se corta solo a los 20 minutos: a los 30, quien la ejecutaba ya no existe.
_CLOSE_ABANDONED = text(
    """
    update reporting.pipeline_runs
    set status = 'failed', finished_at = now(), error_message = 'abandoned'
    where pipeline_name = :pipeline_name and status = 'running'
      and started_at < now() - interval '30 minutes'
    """
)

# El `on conflict` apunta al índice `one_running_per_pipeline`: si hay otra corrida en
# marcha no inserta nada, y no hay hueco entre mirar y escribir.
_INSERT_RUN = text(
    """
    insert into reporting.pipeline_runs (run_id, pipeline_name, trigger, requested_week_start)
    values (:run_id, :pipeline_name, :trigger, :requested_week_start)
    on conflict (pipeline_name) where status = 'running' do nothing
    returning started_at
    """
)

_SELECT_RUNNING_ID = text(
    """
    select run_id from reporting.pipeline_runs
    where pipeline_name = :pipeline_name and status = 'running'
    """
)

_SELECT_RUN = text("select status, started_at from reporting.pipeline_runs where run_id = :run_id")

_SELECT_LATEST_RUN = text(
    """
    select run_id, trigger, requested_week_start, weeks, status, phase, started_at, finished_at,
           source_events_total, records_extracted, records_rejected, rejected_reasons,
           records_duplicated, records_loaded, error_message
    from reporting.pipeline_runs
    where pipeline_name = :pipeline_name
    order by started_at desc
    limit 1
    """
)

_LAST_RECEIVED_UNTIL = text(
    """
    select max(received_until) from reporting.pipeline_runs
    where pipeline_name = :pipeline_name and status = 'completed'
    """
)

_SET_PHASE = text(
    """
    update reporting.pipeline_runs set phase = :phase
    where run_id = :run_id and status = 'running'
    """
)

_LOCK_RUNNING_RUN = text(
    """
    select weeks, rejected_reasons from reporting.pipeline_runs
    where run_id = :run_id and status = 'running'
    for update
    """
)

_RECORD_WEEK = text(
    """
    update reporting.pipeline_runs set
      weeks               = array_append(weeks, cast(:week_start as date)),
      source_events_total = source_events_total + :source_events_total,
      records_extracted   = records_extracted + :records_extracted,
      records_rejected    = records_rejected + :records_rejected,
      rejected_reasons    = cast(:rejected_reasons as jsonb),
      records_duplicated  = records_duplicated + :records_duplicated,
      records_loaded      = records_loaded + :records_loaded
    where run_id = :run_id
    """
)

# La marca de avance es el inicio de la corrida, su corte de lectura. Una corrida que
# pidió una semana concreta no la mueve: no ha mirado las demás.
_COMPLETE_RUN = text(
    """
    update reporting.pipeline_runs set
      status = 'completed',
      finished_at = now(),
      received_until = case when requested_week_start is null then started_at end
    where run_id = :run_id and status = 'running'
    """
)

_FAIL_RUN = text(
    """
    update reporting.pipeline_runs
    set status = 'failed', finished_at = now(), error_message = :error_message
    where run_id = :run_id and status = 'running'
    """
)


class PipelineBusyError(RuntimeError):
    """Ya hay otra corrida en marcha."""

    def __init__(self, running_run_id: UUID | None) -> None:
        super().__init__(f"Ya hay una corrida en marcha: {running_run_id}.")
        self.running_run_id = running_run_id


class RunClosedError(RuntimeError):
    """La corrida ya no está en marcha, por ejemplo porque se dio por abandonada."""

    def __init__(self, run_id: UUID) -> None:
        super().__init__(f"La corrida {run_id} ya está cerrada: no puede seguir escribiendo.")


@dataclass(frozen=True)
class Run:
    run_id: UUID
    # También es el corte de lectura: todas las semanas ven los eventos recibidos hasta aquí.
    started_at: datetime


def start(
    connection: Connection, run_id: UUID, trigger: Trigger, requested_week_start: date | None
) -> Run:
    """Crea la corrida, o continúa la que ya existe con ese `run_id`."""
    existing = connection.execute(_SELECT_RUN, {"run_id": run_id}).one_or_none()
    if existing:
        if existing.status != "running":
            raise RunClosedError(run_id)
        return Run(run_id, existing.started_at)

    pipeline = {"pipeline_name": PIPELINE_NAME}
    connection.execute(_CLOSE_ABANDONED, pipeline)
    started_at = connection.execute(
        _INSERT_RUN,
        {
            **pipeline,
            "run_id": run_id,
            "trigger": trigger,
            "requested_week_start": requested_week_start,
        },
    ).scalar_one_or_none()
    if started_at is None:
        raise PipelineBusyError(
            connection.execute(_SELECT_RUNNING_ID, pipeline).scalar_one_or_none()
        )
    return Run(run_id, started_at)


def get_latest_run(connection: Connection) -> RowMapping | None:
    """La última corrida, en marcha o acabada. `None` si no hubo ninguna."""
    parameters = {"pipeline_name": PIPELINE_NAME}
    return connection.execute(_SELECT_LATEST_RUN, parameters).mappings().one_or_none()


def last_received_until(connection: Connection) -> datetime | None:
    """Hasta qué evento leyó la última corrida completada. `None` si no hubo ninguna."""
    return connection.execute(_LAST_RECEIVED_UNTIL, {"pipeline_name": PIPELINE_NAME}).scalar_one()


def set_phase(connection: Connection, run_id: UUID, phase: Phase) -> None:
    updated = connection.execute(_SET_PHASE, {"run_id": run_id, "phase": phase})
    if updated.rowcount == 0:
        raise RunClosedError(run_id)


def record_week(
    connection: Connection,
    run_id: UUID,
    week_start: date,
    week: TransformedWeek,
    source_events_total: int,
    records_loaded: int,
) -> None:
    """Suma una semana ya cargada. Va en la misma transacción que su carga.

    Si la corrida se cerró mientras tanto, falla y deshace también la carga: así no
    escriben dos corridas a la vez.
    """
    run = connection.execute(_LOCK_RUNNING_RUN, {"run_id": run_id}).one_or_none()
    if run is None:
        raise RunClosedError(run_id)
    if week_start in run.weeks:
        return
    reasons = Counter(run.rejected_reasons) + Counter(week.rejected_reasons)
    connection.execute(
        _RECORD_WEEK,
        {
            "run_id": run_id,
            "week_start": week_start,
            "source_events_total": source_events_total,
            "records_extracted": week.records_extracted,
            "records_rejected": week.records_rejected,
            "rejected_reasons": json.dumps(reasons),
            "records_duplicated": week.records_duplicated,
            "records_loaded": records_loaded,
        },
    )


def complete(connection: Connection, run_id: UUID) -> None:
    if connection.execute(_COMPLETE_RUN, {"run_id": run_id}).rowcount:
        return
    run = connection.execute(_SELECT_RUN, {"run_id": run_id}).one_or_none()
    if run is None or run.status != "completed":
        raise RunClosedError(run_id)


def fail(connection: Connection, run_id: UUID, error_message: str) -> None:
    """Anota el fallo. No hace nada si la corrida no existe o ya está cerrada."""
    connection.execute(_FAIL_RUN, {"run_id": run_id, "error_message": error_message})


def describe_error(error: object) -> str:
    """El error, para guardarlo: sin valores de las consultas ni credenciales.

    Los mensajes de Postgres pueden traer la fila entera, costos incluidos, así que de
    ellos solo queda el tipo y el código. El mensaje completo está en los logs de Prefect.
    """
    if isinstance(error, DBAPIError):
        code = getattr(error.orig, "pgcode", None) or "sin código"
        return f"{type(error).__name__}: {type(error.orig).__name__} ({code})"
    return f"{type(error).__name__}: {error}"[:MAX_ERROR_LENGTH]
