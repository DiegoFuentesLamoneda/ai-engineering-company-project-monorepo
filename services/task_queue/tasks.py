"""Las tareas que ejecuta el worker.

Los argumentos son solo referencias (la semana, nunca sus datos): el mensaje viaja por
Redis, y la tarea lee lo que necesita de la base de datos.

Si una falla, se reintenta sola con esperas cada vez más largas. Si agota los reintentos,
queda anotada en la cola de fallidas (`dead_letter.py`).
"""

from __future__ import annotations

import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid5

from celery import Task
from celery.exceptions import SoftTimeLimitExceeded
from celery.utils.log import get_task_logger

from . import dead_letter
from .celery_app import app

PIPELINE_SCRIPT = Path(__file__).resolve().parents[2] / "data" / "pipelines" / "pipeline.py"

# Lo que escribe `pipeline.py` antes del motivo, ya sin valores de las consultas.
FAILURE_PREFIX = "La corrida ha fallado. "

MAX_RETRIES = 3

# Se multiplica por 4 en cada reintento: 30 s, 2 min y 8 min. El primero cubre un parpadeo
# de la conexión y el último, un reinicio de la base de datos. La espera tiene que quedar
# muy por debajo de `visibility_timeout`: cuenta como tiempo sin confirmar el mensaje.
RETRY_BASE_SECONDS = 30
RETRY_FACTOR = 4

# Con la base de datos caída tampoco se puede anotar el fallo: se insiste durante un día.
RECORD_RETRY_SECONDS = 5 * 60
RECORD_MAX_RETRIES = 24 * 60 * 60 // RECORD_RETRY_SECONDS

logger = get_task_logger(__name__)


class PipelineFailedError(RuntimeError):
    """El pipeline ha terminado mal. Su mensaje se puede enseñar a quien pidió el reporte."""


class RetryingTask(Task):
    """Una tarea que se reintenta, deja una línea de log por intento y acaba en la DLQ."""

    max_retries = MAX_RETRIES

    def __call__(self, *args, **kwargs):
        started = time.monotonic()

        def report(status: str) -> str:
            attempt = f"intento {self.request.retries + 1} de {self.max_retries + 1}"
            seconds = time.monotonic() - started
            return f"Tarea {self.request.id} | {attempt} | {status} | {seconds:.1f} s"

        try:
            result = self.run(*args, **kwargs)
        except Exception as error:
            if self.request.retries >= self.max_retries:
                logger.error("%s | %s", report("failure"), describe(error))
                raise
            wait = retry_delay(self.request.retries)
            logger.warning(
                "%s | %s | siguiente intento en %d s", report("retry"), describe(error), wait
            )
            raise self.retry(exc=error, countdown=wait) from error
        logger.info(report("success"))
        return result

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Lo llama Celery cuando la tarea ya no se va a reintentar."""
        failure = {
            "task_id": task_id,
            "task_name": self.name,
            "arguments": kwargs,
            "attempt": self.request.retries + 1,
            "error_message": describe(exc),
            "failed_at": datetime.now(UTC).isoformat(),
        }
        try:
            dead_letter.save(**failure)
        except Exception as error:
            # Lo más probable es que la tarea haya fallado por lo mismo: la base de datos no
            # responde. El fallo espera en Redis hasta que vuelva.
            logger.error(
                "Tarea %s sin guardar en failed_tasks, se intentará más tarde: %s",
                task_id,
                describe(error),
            )
            record_failed_task.apply_async(kwargs=failure, countdown=RECORD_RETRY_SECONDS)
        else:
            logger.error("Tarea %s guardada en failed_tasks", task_id)


def retry_delay(retries: int) -> int:
    """Segundos hasta el siguiente intento, cuando ya se han hecho `retries` reintentos."""
    return RETRY_BASE_SECONDS * RETRY_FACTOR**retries


def describe(error: BaseException) -> str:
    # El del pipeline ya trae dentro el tipo del error original.
    if isinstance(error, PipelineFailedError):
        return str(error)
    if isinstance(error, SoftTimeLimitExceeded):
        return "SoftTimeLimitExceeded: la tarea ha superado su tiempo límite"
    return f"{type(error).__name__}: {error}"


@app.task(
    name="task_queue.record_failed_task",
    autoretry_for=(Exception,),
    default_retry_delay=RECORD_RETRY_SECONDS,
    max_retries=RECORD_MAX_RETRIES,
)
def record_failed_task(**failure) -> None:
    """Anota en la DLQ un fallo que no se pudo guardar en su momento."""
    dead_letter.save(**failure)


@app.task(bind=True, base=RetryingTask, name="reporting.generate_weekly_report")
def generate_weekly_report(self, week_start: str | None = None) -> dict[str, str]:
    """Calcula y guarda el reporte semanal. Devuelve dónde mirar el resultado, no los datos."""
    run_id = run_id_for(self.request.id, self.request.retries)
    run_pipeline(run_id, week_start)
    return {"run_id": run_id}


def run_id_for(task_id: str, retries: int) -> str:
    """La corrida de cada intento, siempre la misma para el mismo intento.

    Si el worker muere y Redis vuelve a entregar el mensaje, el pipeline continúa su corrida
    en vez de chocar con ella. Un reintento necesita otra: la que falló ya está cerrada.
    """
    return task_id if retries == 0 else str(uuid5(UUID(task_id), str(retries)))


def run_pipeline(run_id: str, week_start: str | None) -> None:
    """Lanza el pipeline en un proceso aparte, que al acabar devuelve toda su memoria."""
    # Sin los reintentos de Prefect: ya los hace la cola, y juntos se multiplicarían.
    command = [sys.executable, str(PIPELINE_SCRIPT), "--run-id", run_id, "--no-retries"]
    if week_start:
        command += ["--week", week_start]

    reason = None
    with subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8"
    ) as process:
        try:
            for line in process.stdout:
                line = line.rstrip()
                if line:
                    logger.info(line)
                if line.startswith(FAILURE_PREFIX):
                    reason = line.removeprefix(FAILURE_PREFIX)
        except BaseException:
            # También el límite de tiempo de Celery: sin esto, el pipeline seguiría solo.
            process.kill()
            raise
    if process.returncode != 0:
        raise PipelineFailedError(reason or f"El pipeline terminó con código {process.returncode}")
