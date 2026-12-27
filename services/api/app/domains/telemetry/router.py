"""Rutas de telemetría: guardar los eventos del backoffice y leer el informe técnico.

`POST /telemetry/events`:

| Código | Cuándo |
| --- | --- |
| 200 | El cuerpo trae una lista `events`, aunque algún evento (o todos) se rechace |
| 422 | El cuerpo no es JSON o no trae una lista `events` |
| 500 | No se ha podido guardar. No queda nada a medias y el backoffice reintenta |

La respuesta es `{"received": N, "stored": M, "rejected": R}`, y siempre
`N = M + R`. Un evento repetido cuenta en `stored`: ya está guardado, y así un
reintento recibe la misma respuesta que el primer envío.

**Es pública**: un fallo de login o una sesión caducada ocurren sin token.

`GET /telemetry/report`, **solo para administradores**:

| Código | Cuándo |
| --- | --- |
| 200 | El informe, aunque no haya eventos en el período |
| 401 | Sin token, o token no válido o caducado |
| 403 | La cuenta no es de un administrador |
| 422 | Una fecha no es ISO 8601, o el inicio no es anterior al fin |
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session

from ...cache import TTLCache
from ...database import get_db
from ...schemas import ErrorResponse
from ..auth.dependencies import FORBIDDEN, UNAUTHORIZED, require_admin
from .dependencies import get_report_cache
from .report import InvalidPeriodError, build_report, resolve_period
from .schemas import TelemetryBatch, TelemetryReceipt, TelemetryReport, UtcDate
from .service import parse_batch, store_events

logger = logging.getLogger("nexova.telemetry")

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("/events", response_model=TelemetryReceipt, summary="Guardar un lote de eventos")
def receive_events(
    batch: TelemetryBatch, session: Annotated[Session, Depends(get_db)]
) -> TelemetryReceipt:
    events = parse_batch(batch.events)
    store_events(session, events)
    received = len(batch.events)
    rejected = received - len(events)
    # Solo el tipo. `properties` y `userId` no van al log. De los rechazados,
    # solo cuántos son: su contenido no ha pasado ninguna validación.
    event_types = ", ".join(event.event_type for event in events) or "ninguno"
    logger.info("Eventos guardados: %d (%s). Rechazados: %d", len(events), event_types, rejected)
    return TelemetryReceipt(received=received, stored=len(events), rejected=rejected)


@router.get(
    "/report",
    response_model=TelemetryReport,
    summary="Informe técnico (solo administradores)",
    dependencies=[Depends(require_admin)],
    responses={
        **UNAUTHORIZED,
        **FORBIDDEN,
        422: {"model": ErrorResponse, "description": "Fecha no válida, o inicio posterior al fin"},
    },
)
def get_report(
    session: Annotated[Session, Depends(get_db)],
    cache: Annotated[TTLCache[TelemetryReport], Depends(get_report_cache)],
    start_date: Annotated[
        UtcDate | None, Query(description="Inicio, incluido. ISO 8601. Por defecto, hace 7 días")
    ] = None,
    end_date: Annotated[
        UtcDate | None, Query(description="Fin, no incluido. ISO 8601. Por defecto, ahora")
    ] = None,
) -> TelemetryReport:
    try:
        period = resolve_period(start_date, end_date)
    except InvalidPeriodError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    # La clave es lo que se pidió, no el período resuelto: sin fechas, «ahora»
    # cambia en cada petición y la caché no acertaría nunca.
    return cache.get_or_load((start_date, end_date), lambda: build_report(session, period))
