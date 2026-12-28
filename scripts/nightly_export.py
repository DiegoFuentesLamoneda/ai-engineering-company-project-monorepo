"""Proceso nocturno de telemetría (ticket DEV-53).

Exporta a CSV los eventos de un día, lanza el pipeline de negocio y lo anota en `job_runs`.
El CSV es una copia para auditoría: el pipeline lee de la base de datos.

Desde la raíz del repositorio:

    uv run --project data/pipelines python scripts/nightly_export.py

Procesa ayer, en UTC. Para otro día, la variable `TARGET_DATE` (AAAA-MM-DD).

Códigos de salida: 0 si va bien o no hay nada que hacer, 1 si falla y 2 si la fecha no vale.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import signal
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy import Connection, Engine, text

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "services"))

from business_performance.database import get_engine  # noqa: E402
from business_performance.runs import describe_error  # noqa: E402
from job_runner import job_runs  # noqa: E402  (va después de ajustar sys.path)

JOB_NAME = "nightly_export"
RAW_DIR = REPO_ROOT / "data" / "raw"
# Sin opciones calcula la última semana cerrada y las que tengan eventos tardíos.
PIPELINE_COMMAND = [sys.executable, str(REPO_ROOT / "data" / "pipelines" / "pipeline.py")]
# El pipeline se corta solo a los 20 minutos: a los 30, algo lo ha dejado colgado.
PIPELINE_TIMEOUT = timedelta(minutes=30)
# Pasado este tiempo, una fila `processing` es de un proceso que murió sin cerrarla.
MAX_DURATION = timedelta(hours=1)

CSV_COLUMNS = (
    "event_id",
    "event_type",
    "timestamp",
    "received_at",
    "service",
    "user_id",
    "session_id",
    "tags",
)

_SELECT_EVENTS = text(
    """
    select event_id, event_type, "timestamp", received_at, service, user_id, session_id, tags
    from public.telemetry_events
    where "timestamp" >= :day_start and "timestamp" < :day_end
    order by "timestamp", event_id
    """
)

logger = logging.getLogger(JOB_NAME)


class InvalidTargetDateError(ValueError):
    """`TARGET_DATE` no es una fecha o es de un día sin terminar."""


class PipelineFailedError(RuntimeError):
    """El pipeline terminó con un código distinto de 0."""


def configure_logging() -> None:
    formatter = logging.Formatter(
        "%(asctime)sZ %(levelname)s job=%(name)s status=%(status)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    formatter.converter = time.gmtime
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    # Prefect configura el registro raíz: sin esto, cada línea saldría dos veces.
    logger.propagate = False


def log(level: int, status: str, message: str, *, exc_info: bool = False) -> None:
    logger.log(level, message, extra={"status": status}, exc_info=exc_info)


def resolve_target_date(value: str | None, today: date) -> date:
    """El día que se procesa: el pedido o, sin él, ayer."""
    if not value:
        return today - timedelta(days=1)
    try:
        target_date = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as error:
        raise InvalidTargetDateError(f"TARGET_DATE no es una fecha AAAA-MM-DD: {value!r}") from error
    if target_date >= today:
        # Su CSV saldría a medias, y como ya existiría, nunca se completaría.
        raise InvalidTargetDateError(f"El día {target_date} todavía no ha terminado en UTC")
    return target_date


def export_events(connection: Connection, target_date: date, path: Path) -> int:
    """Escribe los eventos del día y devuelve cuántos son.

    Escribe en un archivo provisional y lo renombra al final: si se corta a mitad, no
    queda un CSV incompleto que la noche siguiente parezca bueno.
    """
    day_start = datetime(
        target_date.year, target_date.month, target_date.day, tzinfo=timezone.utc
    )
    events = connection.execute(
        _SELECT_EVENTS, {"day_start": day_start, "day_end": day_start + timedelta(days=1)}
    )
    partial = path.with_name(f"{path.name}.partial")
    count = 0
    try:
        with partial.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(CSV_COLUMNS)
            for event in events.mappings():
                writer.writerow(
                    {
                        **event,
                        "timestamp": event["timestamp"].astimezone(timezone.utc).isoformat(),
                        "received_at": event["received_at"].astimezone(timezone.utc).isoformat(),
                        "tags": json.dumps(event["tags"], ensure_ascii=False),
                    }[column]
                    for column in CSV_COLUMNS
                )
                count += 1
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    return count


def run_pipeline() -> None:
    """Lanza el pipeline en un proceso aparte. Su salida se mezcla con este log."""
    result = subprocess.run(PIPELINE_COMMAND, timeout=PIPELINE_TIMEOUT.total_seconds())
    if result.returncode != 0:
        raise PipelineFailedError(f"El pipeline terminó con código {result.returncode}")


def claim_run(engine: Engine, target_date: date) -> UUID | None:
    """Toma el cerrojo y crea la ejecución. `None` si no hay que hacer nada."""
    with engine.begin() as connection:
        abandoned = job_runs.fail_abandoned_runs(connection, JOB_NAME, MAX_DURATION)
    if abandoned:
        log(logging.ERROR, "failed", f"Cerradas {abandoned} ejecuciones que murieron a mitad")

    # Al salir sin `commit` se deshace todo: una copia que no trabaja no deja fila.
    with engine.connect() as connection:
        run_id = job_runs.create_run(connection, JOB_NAME, target_date)
        try:
            job_runs.start_run(connection, run_id)
        except job_runs.JobLockedError:
            log(logging.INFO, "cancelled", f"{target_date}: otra ejecución está en marcha")
            return None
        # Se mira con el cerrojo tomado: antes, otra copia podría terminar entre medias.
        if job_runs.has_completed_for_date(connection, JOB_NAME, target_date):
            log(logging.INFO, "skipped", f"{target_date}: ya estaba completado, no se repite")
            return None
        connection.commit()
    return run_id


def process(engine: Engine, target_date: date) -> None:
    path = RAW_DIR / f"telemetry_{target_date}.csv"
    if path.exists():
        log(logging.INFO, "processing", f"{path.name} ya existe, no se vuelve a exportar")
    else:
        with engine.connect() as connection:
            count = export_events(connection, target_date, path)
        log(logging.INFO, "processing", f"{path.name}: {count} eventos exportados")
    log(logging.INFO, "processing", "Lanzando el pipeline")
    run_pipeline()


def run(engine: Engine, target_date: date) -> int:
    """Procesa el día y devuelve el código de salida."""
    run_id = claim_run(engine, target_date)
    if run_id is None:
        return 0

    error_message: str | None = "interrupted"
    try:
        log(logging.INFO, "processing", f"{target_date}: inicio, ejecución {run_id}")
        process(engine, target_date)
        with engine.begin() as connection:
            job_runs.complete_run(connection, run_id)
        error_message = None
    except Exception as error:
        error_message = describe_error(error)
        log(logging.ERROR, "failed", f"{target_date}: {error_message}", exc_info=True)
        return 1
    finally:
        # También pasa por aquí si lo paran con Ctrl+C o al apagar el contenedor.
        if error_message is not None:
            with engine.begin() as connection:
                job_runs.fail_run(connection, run_id, error_message)
    log(logging.INFO, "completed", f"{target_date}: fin")
    return 0


def stop_on_sigterm(*_: object) -> None:
    """Convierte la orden de parar en una excepción, para que se ejecute el `finally`."""
    sys.exit(143)


def main() -> int:
    configure_logging()
    signal.signal(signal.SIGTERM, stop_on_sigterm)
    try:
        target_date = resolve_target_date(
            os.environ.get("TARGET_DATE"), datetime.now(timezone.utc).date()
        )
    except InvalidTargetDateError as error:
        log(logging.ERROR, "failed", str(error))
        return 2
    try:
        return run(get_engine(), target_date)
    except Exception as error:
        # Sin base de datos no hay dónde anotarlo: solo queda el log.
        log(logging.ERROR, "failed", f"{target_date}: {describe_error(error)}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
