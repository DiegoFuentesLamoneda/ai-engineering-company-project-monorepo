"""Lo que usa la API: dejar una tarea en la cola y preguntar cómo va."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Literal

from celery import Task, states
from celery.utils import uuid
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError

from .celery_app import app
from .tasks import PipelineFailedError

# Estado propio. Celery llama `PENDING` a todo id que no conoce, exista o no: con esta
# marca se distingue una tarea que espera de una que nunca existió.
QUEUED = "QUEUED"

Status = Literal["pending", "started", "success", "failure"]

_STATUS: dict[str, Status] = {
    QUEUED: "pending",
    states.RETRY: "pending",  # Espera en la cola a su siguiente intento.
    states.STARTED: "started",
    states.SUCCESS: "success",
    states.FAILURE: "failure",
    states.REVOKED: "failure",
}


class QueueUnavailableError(RuntimeError):
    """Redis no responde, o no admite más mensajes."""


@dataclass(frozen=True)
class TaskStatus:
    task_id: str
    status: Status
    result: Any


@contextmanager
def _redis() -> Iterator[None]:
    try:
        # Celery insiste unos 20 s antes de rendirse. Una petición no puede esperar tanto.
        app.backend.client.ping()
        yield
    except (RedisError, OperationalError) as error:
        raise QueueUnavailableError from error


def enqueue(task: Task, **arguments: Any) -> str:
    """Deja la tarea en la cola y devuelve su `task_id`, sin esperar a que se ejecute."""
    task_id = uuid()
    with _redis():
        # Antes de publicar: después, pisaría el estado que ya hubiera puesto el worker.
        app.backend.store_result(task_id, None, QUEUED)
        task.apply_async(kwargs=arguments, task_id=task_id, retry=False)
    return task_id


def get_status(task_id: str) -> TaskStatus | None:
    """Cómo va una tarea. `None` si no existe o si su resultado ya ha caducado."""
    with _redis():
        meta = app.backend.get_task_meta(task_id)
    status = _STATUS.get(meta["status"])
    if status is None:
        return None
    result = None
    if status == "success":
        result = meta["result"]
    elif status == "failure":
        result = {"error": _describe(meta["result"])}
    return TaskStatus(task_id, status, result)


def _describe(error: object) -> str:
    # De un error imprevisto, solo el tipo: su mensaje puede llevar datos. Está en el log.
    return str(error) if isinstance(error, PipelineFailedError) else type(error).__name__
