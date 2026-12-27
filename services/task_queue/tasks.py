"""Las tareas que ejecuta el worker.

Los argumentos son solo referencias (la semana, nunca sus datos): el mensaje viaja por
Redis, y la tarea lee lo que necesita de la base de datos.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from celery.utils.log import get_task_logger

from .celery_app import app

PIPELINE_SCRIPT = Path(__file__).resolve().parents[2] / "data" / "pipelines" / "pipeline.py"

# Lo que escribe `pipeline.py` antes del motivo, ya sin valores de las consultas.
FAILURE_PREFIX = "La corrida ha fallado. "

logger = get_task_logger(__name__)


class PipelineFailedError(RuntimeError):
    """El pipeline ha terminado mal. Su mensaje se puede enseñar a quien pidió el reporte."""


@app.task(bind=True, name="reporting.generate_weekly_report")
def generate_weekly_report(self, week_start: str | None = None) -> dict[str, str]:
    """Calcula y guarda el reporte semanal. Devuelve dónde mirar el resultado, no los datos."""
    # El id de la tarea es también el de la corrida: si el worker muere y Redis vuelve a
    # entregar el mensaje, el pipeline continúa su corrida en vez de chocar con ella.
    run_id = self.request.id
    run_pipeline(run_id, week_start)
    return {"run_id": run_id}


def run_pipeline(run_id: str, week_start: str | None) -> None:
    """Lanza el pipeline en un proceso aparte, que al acabar devuelve toda su memoria."""
    command = [sys.executable, str(PIPELINE_SCRIPT), "--run-id", run_id]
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
