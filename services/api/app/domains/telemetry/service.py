"""Validar un lote evento a evento y guardar los válidos de una vez.

Dos ideas:

- **Un evento inválido no cancela el lote.** Cada uno pasa por su propio
  `try/except`; el que falla se cuenta y se sigue con el siguiente.
- **Un solo INSERT por lote.** Con 20 eventos, un viaje a Supabase, no 20.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session

from .allowlist import ALLOWED_PROPERTIES
from .models import TelemetryEventRow
from .schemas import MAX_EVENTS_PER_BATCH, TelemetryEvent

# La ruta solo admite eventos del backoffice, así que el servicio es siempre este.
SERVICE = "backoffice"


def _can_be_stored(properties: dict[str, Any]) -> bool:
    """Si Postgres admite estas propiedades en una columna JSONB.

    El JSON de Python deja pasar `NaN`, el carácter nulo y medios emojis;
    JSONB, no. Uno solo haría fallar el INSERT y se perdería el lote entero.
    """
    try:
        text = json.dumps(properties, ensure_ascii=False, allow_nan=False)
        text.encode("utf-8")
    except ValueError:
        return False
    return "\\u0000" not in text


def parse_event(raw: Any) -> TelemetryEvent | None:
    """El evento, o `None` si no cumple el sobre o el allowlist de su tipo."""
    try:
        event = TelemetryEvent.model_validate(raw)
    except ValidationError:
        return None
    allowed = ALLOWED_PROPERTIES.get(event.event_type)
    if allowed is None or not allowed.accept(set(event.properties)):
        return None
    return event if _can_be_stored(event.properties) else None


def parse_batch(raw_events: list[Any]) -> list[TelemetryEvent]:
    """Los eventos válidos. Los que pasan del límite por petición no se miran."""
    parsed = (parse_event(raw) for raw in raw_events[:MAX_EVENTS_PER_BATCH])
    return [event for event in parsed if event is not None]


def _to_row(event: TelemetryEvent, received_at: datetime) -> dict[str, Any]:
    """Del sobre a las columnas de `telemetry_events` (ver `models.py`)."""
    return {
        "event_id": UUID(event.eventId),
        "event_type": event.event_type.value,
        "timestamp": datetime.fromisoformat(event.timestamp),
        "received_at": received_at,
        "service": SERVICE,
        "user_id": UUID(event.userId) if event.userId else None,
        "session_id": UUID(event.sessionId) if event.sessionId else None,
        "tags": event.properties,
    }


def store_events(session: Session, events: list[TelemetryEvent]) -> None:
    """Guarda todos los eventos con un único INSERT, o ninguno si falla.

    `ON CONFLICT DO NOTHING`: si el backoffice reintenta un lote que sí había
    llegado, los `event_id` ya están y Postgres los salta sin dar error.
    """
    if not events:
        return
    received_at = datetime.now(UTC)
    rows = [_to_row(event, received_at) for event in events]
    session.execute(
        insert(TelemetryEventRow).values(rows).on_conflict_do_nothing(index_elements=["event_id"])
    )
    session.commit()
