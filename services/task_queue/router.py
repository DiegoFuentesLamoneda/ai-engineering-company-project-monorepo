"""`GET /tasks/{task_id}`: cómo va una tarea de la cola.

| Código | Cuándo |
| --- | --- |
| 200 | `status` es `pending`, `started`, `success` o `failure` |
| 404 | No existe, o acabó hace más de 24 horas |
| 422 | `task_id` no es un UUID |
| 503 | Redis no responde |

Quién puede preguntar lo decide `services/api/` al montar el router.
"""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from .client import QueueUnavailableError, get_status


class TaskAccepted(BaseModel):
    """Lo que responde una ruta que deja su trabajo en la cola."""

    task_id: UUID


class TaskStatusResponse(BaseModel):
    task_id: UUID
    status: Literal["pending", "started", "success", "failure"]
    # `null` hasta que acaba. Si falla, `{"error": "..."}`.
    result: Any


class TaskError(BaseModel):
    """La misma forma que los demás errores de la API."""

    detail: str


router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get(
    "/{task_id}",
    response_model=TaskStatusResponse,
    summary="Estado de una tarea asíncrona (solo administradores)",
    responses={
        404: {"model": TaskError, "description": "La tarea no existe o ha caducado"},
        503: {"model": TaskError, "description": "La cola no responde"},
    },
)
def read_task(task_id: UUID):
    try:
        task = get_status(str(task_id))
    except QueueUnavailableError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "No se puede consultar la tarea. Inténtalo de nuevo en unos minutos.",
        ) from error
    if task is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "La tarea no existe, o acabó hace más de 24 horas."
        )
    return task
