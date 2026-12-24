"""Ruta que recibe los eventos de telemetría del backoffice. **Stub temporal.**

Valida el formato, apunta en el log qué ha llegado y responde. No guarda nada:
existe para ver los eventos fluir antes de construir el almacén. Cuando llegue,
cambia lo que hace la ruta, no su dirección ni su contrato, y el backoffice no
se entera.

| Código | Cuándo |
| --- | --- |
| 200 | Todos los eventos cumplen el sobre. `{"received": N}` |
| 422 | Alguno no lo cumple: se rechaza el lote entero |

- **Es pública**: un fallo de login o una sesión caducada ocurren sin token.
- **El lote entero cae por un solo evento mal formado.** Mientras se
  instrumenta, interesa que se vea. La ruta definitiva rechazará solo el
  evento inválido (plan, §7).
"""

from __future__ import annotations

import logging

from fastapi import APIRouter

from .schemas import TelemetryBatch, TelemetryReceipt

logger = logging.getLogger("nexova.telemetry")

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("/events", response_model=TelemetryReceipt, summary="Recibir un lote de eventos (stub)")
def receive_events(batch: TelemetryBatch) -> TelemetryReceipt:
    # Solo el tipo. `properties` y `userId` no van al log: el log no es el almacén.
    event_types = ", ".join(event.event_type for event in batch.events) or "ninguno"
    logger.info("Eventos recibidos: %d (%s)", len(batch.events), event_types)
    return TelemetryReceipt(received=len(batch.events))
