"""La cola de fallidas (DLQ): la tabla `public.failed_tasks`.

Ahí acaba una tarea cuando agota sus reintentos, para que alguien la revise.
"""

from __future__ import annotations

import json
import os
from typing import Any

from sqlalchemy import Engine, NullPool, create_engine, text
from sqlalchemy.engine import make_url

DATABASE_URL_VARIABLE = "NEXOVA_PIPELINE_DATABASE_URL"
CONNECT_TIMEOUT_SECONDS = 5

# Redis puede entregar dos veces una tarea: se queda el último fallo.
_UPSERT = text(
    """
    insert into public.failed_tasks
      (task_id, task_name, arguments, attempt, error_message, failed_at)
    values
      (:task_id, :task_name, cast(:arguments as jsonb), :attempt, :error_message, :failed_at)
    on conflict (task_id) do update set
      attempt = excluded.attempt,
      error_message = excluded.error_message,
      failed_at = excluded.failed_at
    """
)


def build_engine(database_url: str) -> Engine:
    return create_engine(
        # Sin indicar el driver, SQLAlchemy buscaría psycopg 3, que no está instalado.
        make_url(database_url).set(drivername="postgresql+psycopg2"),
        # Se usa muy de vez en cuando: no merece la pena mantener conexiones abiertas.
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )


def save(
    *,
    task_id: str,
    task_name: str,
    arguments: dict[str, Any],
    attempt: int,
    error_message: str,
    failed_at: str,
) -> None:
    """Guarda la tarea fallida. `failed_at`, en ISO 8601: también viaja en un mensaje."""
    with build_engine(os.environ[DATABASE_URL_VARIABLE]).begin() as connection:
        connection.execute(
            _UPSERT,
            {
                "task_id": task_id,
                "task_name": task_name,
                "arguments": json.dumps(arguments),
                "attempt": attempt,
                "error_message": error_message,
                "failed_at": failed_at,
            },
        )
