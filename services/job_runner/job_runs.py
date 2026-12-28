"""Crear, actualizar y consultar `job_runs`, el registro de los procesos en segundo plano.

Los estados solo avanzan: pending → processing → completed | failed.

Ninguna función confirma la transacción: la abre y la cierra quien llama. Así puede
tomar el cerrojo y comprobar si el día ya está hecho en un solo paso.
"""

from __future__ import annotations

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

_INSERT_RUN = text(
    "insert into public.job_runs (job_name, target_date) values (:job_name, :target_date) returning id"
)

_START_RUN = text(
    """
    update public.job_runs set status = 'processing', started_at = now()
    where id = :run_id and status = 'pending'
    """
)

_COMPLETE_RUN = text(
    """
    update public.job_runs set status = 'completed', finished_at = now()
    where id = :run_id and status = 'processing'
    """
)

_FAIL_RUN = text(
    """
    update public.job_runs
    set status = 'failed', finished_at = now(), error_message = :error_message
    where id = :run_id and status in ('pending', 'processing')
    """
)

_FAIL_ABANDONED = text(
    """
    update public.job_runs
    set status = 'failed', finished_at = now(), error_message = 'abandoned'
    where job_name = :job_name and status = 'processing' and started_at < now() - :max_duration
    """
)

_HAS_PROCESSING = text(
    "select exists (select from public.job_runs where job_name = :job_name and status = 'processing')"
)

_HAS_COMPLETED = text(
    """
    select exists (
      select from public.job_runs
      where job_name = :job_name and target_date = :target_date and status = 'completed'
    )
    """
)


class JobLockedError(RuntimeError):
    """Otra copia del mismo proceso está en `processing`."""


class InvalidTransitionError(RuntimeError):
    """La ejecución no existe o no está en el estado desde el que se la quiere mover."""


def create_run(connection: Connection, job_name: str, target_date: date) -> UUID:
    """Registra una ejecución en `pending` y devuelve su `id`."""
    return connection.execute(
        _INSERT_RUN, {"job_name": job_name, "target_date": target_date}
    ).scalar_one()


def start_run(connection: Connection, run_id: UUID) -> None:
    """Pasa a `processing`, que es tomar el cerrojo.

    Si lo tiene otra copia lanza `JobLockedError`, y hay que deshacer la transacción.
    """
    try:
        started = connection.execute(_START_RUN, {"run_id": run_id})
    except IntegrityError as error:
        # Lo único que puede chocar en ese update es el índice `one_processing_per_job`.
        raise JobLockedError("Otra ejecución del mismo proceso está en marcha.") from error
    _require_one_row(started.rowcount, run_id, "processing")


def complete_run(connection: Connection, run_id: UUID) -> None:
    completed = connection.execute(_COMPLETE_RUN, {"run_id": run_id})
    _require_one_row(completed.rowcount, run_id, "completed")


def fail_run(connection: Connection, run_id: UUID, error_message: str) -> None:
    failed = connection.execute(_FAIL_RUN, {"run_id": run_id, "error_message": error_message})
    _require_one_row(failed.rowcount, run_id, "failed")


def fail_abandoned_runs(connection: Connection, job_name: str, max_duration: timedelta) -> int:
    """Cierra las que llevan en `processing` más de lo posible, y dice cuántas eran.

    Si el ordenador se apaga a mitad, nadie llega a escribir `failed`, y esa fila
    bloquearía todas las noches siguientes.
    """
    return connection.execute(
        _FAIL_ABANDONED, {"job_name": job_name, "max_duration": max_duration}
    ).rowcount


def has_processing_lock(connection: Connection, job_name: str) -> bool:
    """Si hay una ejecución en marcha, sea del día que sea.

    Solo informa. Quien impide que haya dos a la vez es `start_run`.
    """
    return connection.execute(_HAS_PROCESSING, {"job_name": job_name}).scalar_one()


def has_completed_for_date(connection: Connection, job_name: str, target_date: date) -> bool:
    """Si ese día ya se procesó bien. Un intento fallido no cuenta: se puede repetir."""
    return connection.execute(
        _HAS_COMPLETED, {"job_name": job_name, "target_date": target_date}
    ).scalar_one()


def _require_one_row(rowcount: int, run_id: UUID, status: str) -> None:
    if rowcount != 1:
        raise InvalidTransitionError(f"La ejecución {run_id} no puede pasar a {status}.")
