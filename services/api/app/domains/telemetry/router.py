"""Ruta que recibe los eventos de telemetría del backoffice y los guarda en Supabase.

| Código | Cuándo |
| --- | --- |
| 200 | El cuerpo trae una lista `events`, aunque algún evento (o todos) se rechace |
| 422 | El cuerpo no es JSON o no trae una lista `events` |
| 500 | No se ha podido guardar. No queda nada a medias y el backoffice reintenta |

La respuesta es `{"received": N, "stored": M, "rejected": R}`, y siempre
`N = M + R`. Un evento repetido cuenta en `stored`: ya está guardado, y así un
reintento recibe la misma respuesta que el primer envío.

**Es pública**: un fallo de login o una sesión caducada ocurren sin token.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from ...database import get_db
from .schemas import TelemetryBatch, TelemetryReceipt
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
