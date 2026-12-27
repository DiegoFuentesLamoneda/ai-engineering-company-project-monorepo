"""La tabla `telemetry_events` en Supabase: una fila por evento.

**Solo se inserta.** Un evento cuenta algo que ya ha ocurrido, así que la API
no tiene ninguna función que modifique ni borre filas. El borrado por
antigüedad del plan (§8) será una tarea de administración, fuera de la API.

De dónde sale cada columna, a partir de `TelemetryEvent` (`schemas.py`):

| Columna | Sale de |
| --- | --- |
| `event_id` | `eventId` |
| `event_type` | `event_type` |
| `timestamp` | `timestamp`: cuándo ocurrió, según el reloj del navegador |
| `received_at` | Lo pone la API: cuándo llegó |
| `service` | Lo pone la API: qué aplicación lo emitió |
| `user_id` | `userId` |
| `session_id` | `sessionId` |
| `tags` | `properties` |

El enunciado pide ocho columnas y nombra `event_type`, `timestamp`, `service`
y `tags`; las otras cuatro son decisión nuestra. No se guardan
`schemaVersion`, que hoy siempre vale lo mismo, ni `requestId`.

Aquí no va `from __future__ import annotations`: SQLModel necesita ver los
tipos de verdad (igual que en `inventory/models.py`).
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import JSON, DateTime, Field, Index, SQLModel


class TelemetryEventRow(SQLModel, table=True):
    """Un evento guardado."""

    __tablename__ = "telemetry_events"
    __table_args__ = (
        # GIN indexa las claves y los valores de dentro del JSON. Un índice
        # normal solo serviría para comparar `tags` entero. SQLite, en las
        # pruebas, no tiene GIN y crea uno normal.
        Index("ix_telemetry_events_tags", "tags", postgresql_using="gin"),
    )

    # Clave primaria: un reintento repite el `eventId`, y Postgres no admite
    # dos filas con el mismo.
    event_id: UUID = Field(primary_key=True)
    event_type: str = Field(index=True)
    timestamp: datetime = Field(sa_type=DateTime(timezone=True), index=True)
    received_at: datetime = Field(sa_type=DateTime(timezone=True))
    service: str
    # Sin clave foránea: las cuentas están en TinyDB.
    user_id: UUID | None = None
    session_id: UUID | None = None
    # JSONB en Postgres; JSON corriente en el SQLite de las pruebas.
    tags: dict[str, Any] = Field(sa_type=JSON().with_variant(JSONB(), "postgresql"))
