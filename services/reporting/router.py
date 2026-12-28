"""Rutas del reporte de desempeño de negocio: leerlo, ver la última corrida y lanzar otra.

`GET /reporting/weekly-office-program-performance`:

| Código | Cuándo |
| --- | --- |
| 200 | La semana está calculada. `entries` va vacía si no hubo actividad |
| 404 | La semana no se ha calculado |
| 422 | `week_start` no es una fecha, o no es lunes |

`GET /reporting/pipeline-runs/latest`: 200, o 404 si no ha habido ninguna corrida.

`POST /reporting/pipeline-runs`:

| Código | Cuándo |
| --- | --- |
| 202 | Aceptada. Cómo acaba se consulta en `/latest` |
| 409 | Ya hay otra en marcha |
| 422 | `week_start` no es lunes, la semana no ha terminado o tiene más de 24 meses |
| 503 | Prefect no responde |

Aquí no hay SQL ni cálculos: son de `data/pipelines/business_performance/`. Tampoco se
comprueba quién llama: lo hace `services/api/` al montar el router.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import date
from typing import Annotated

from business_performance.queries import get_weekly_performance
from business_performance.runs import PipelineBusyError, get_latest_run
from business_performance.trigger import OrchestratorUnavailableError, request_manual_run
from business_performance.weeks import InvalidWeekError
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .schemas import (
    ManualRunRequest,
    ManualRunResponse,
    PipelineRunResponse,
    ReportingError,
    WeeklyPerformanceResponse,
)


def _error(description: str) -> dict[str, object]:
    return {"model": ReportingError, "description": description}


def build_router(get_session: Callable[..., Iterator[Session]]) -> APIRouter:
    """El router, con la dependencia de FastAPI que da la sesión SQL.

    La recibe porque es de la API, y este módulo no importa nada de ella.
    """
    router = APIRouter(prefix="/reporting", tags=["reporting"])

    @router.get(
        "/weekly-office-program-performance",
        response_model=WeeklyPerformanceResponse,
        summary="Desempeño semanal por oficina y programa (solo administradores)",
        responses={
            404: _error("La semana no se ha calculado"),
            422: _error("Fecha no válida, o que no es lunes"),
        },
    )
    def weekly_performance(
        session: Session = Depends(get_session),
        week_start: Annotated[
            date | None,
            Query(description="Lunes de la semana. Por defecto, la calculada más reciente"),
        ] = None,
    ):
        try:
            week = get_weekly_performance(session.connection(), week_start)
        except InvalidWeekError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
        if week is None:
            detail = (
                f"La semana del {week_start} no se ha calculado."
                if week_start
                else "Todavía no se ha calculado ninguna semana."
            )
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail)
        return {"week_start": week.week_start, "entries": [dict(row) for row in week.entries]}

    @router.get(
        "/pipeline-runs/latest",
        response_model=PipelineRunResponse,
        summary="Última corrida del pipeline (solo administradores)",
        responses={404: _error("No ha habido ninguna corrida")},
    )
    def latest_run(session: Session = Depends(get_session)):
        run = get_latest_run(session.connection())
        if run is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, "El pipeline no se ha ejecutado todavía."
            )
        return dict(run)

    @router.post(
        "/pipeline-runs",
        response_model=ManualRunResponse,
        status_code=status.HTTP_202_ACCEPTED,
        summary="Lanzar una corrida a mano (solo administradores)",
        responses={
            409: _error("Ya hay otra corrida en marcha"),
            422: _error("La semana no se puede calcular"),
            503: _error("Prefect no responde"),
        },
    )
    def create_run(session: Session = Depends(get_session), body: ManualRunRequest | None = None):
        try:
            run_id = request_manual_run(session, body.week_start if body else None)
        except InvalidWeekError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
        except PipelineBusyError as error:
            raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
        except OrchestratorUnavailableError as error:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "No se ha podido lanzar la corrida. Inténtalo de nuevo en unos minutos.",
            ) from error
        return ManualRunResponse(run_id=run_id)

    return router
