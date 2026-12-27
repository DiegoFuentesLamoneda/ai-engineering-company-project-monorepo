"""Pedir una corrida a mano: la ejecuta el proceso de `pipeline.py --serve`, no quien la pide."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from . import runs
from .weeks import check_requested_week

# `pipeline.py` publica el flow con este nombre.
DEPLOYMENT_NAME = "weekly"

logger = logging.getLogger("nexova.pipelines")


class OrchestratorUnavailableError(RuntimeError):
    """Prefect no ha aceptado la corrida."""


def request_manual_run(session: Session, week_start: date | None = None) -> UUID:
    """Crea la corrida, se la pasa a Prefect y devuelve su `run_id` sin esperar a que acabe."""
    if week_start is not None:
        check_requested_week(week_start, datetime.now(UTC))

    # La fila va antes que la llamada: el cerrojo actúa ya, y no cuando Prefect la recoja.
    run_id = uuid4()
    runs.start(session.connection(), run_id, "manual", week_start)
    session.commit()
    try:
        _launch(run_id, week_start)
    except Exception as error:
        # Cualquier fallo tiene que soltar el cerrojo. Si Prefect llegó a aceptarla y solo
        # se perdió la respuesta, la corrida se encontrará su fila cerrada y no escribirá.
        logger.exception("Prefect no ha aceptado la corrida %s", run_id)
        runs.fail(session.connection(), run_id, "orchestrator_unavailable")
        session.commit()
        raise OrchestratorUnavailableError from error
    return run_id


def _launch(run_id: UUID, week_start: date | None) -> None:
    # Aquí y no arriba: importar Prefect tarda segundos y ocupa memoria, y la API solo lo
    # necesita para esto.
    from prefect.deployments import run_deployment
    from prefect.settings import PREFECT_API_URL

    if not PREFECT_API_URL.value():
        # Sin él, Prefect arrancaría un servidor temporal dentro de la API.
        raise RuntimeError("Falta PREFECT_API_URL")
    run_deployment(
        f"{runs.PIPELINE_NAME}/{DEPLOYMENT_NAME}",
        parameters={
            "run_id": str(run_id),
            "week_start": week_start.isoformat() if week_start else None,
        },
        timeout=0,
        idempotency_key=str(run_id),
    )
