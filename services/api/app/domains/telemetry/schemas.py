"""El sobre de los eventos de telemetría (*event envelope*) y la forma del informe.

El sobre es el contrato de `docs/telemetry/telemetry-plan.md` §5: los ocho campos que
lleva todo evento, sea cual sea.

Los campos conservan el nombre del contrato (`eventId`, `event_type`), aunque
mezcle dos estilos: un alias por campo obligaría a traducir al leer el log, el
esquema y el código a la vez.

Aquí no se comprueba qué lleva dentro `properties`: de eso se encarga
`allowlist.py`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

# Límite por petición del plan (§7). El backoffice envía de 20 en 20.
MAX_EVENTS_PER_BATCH = 50


class EventType(StrEnum):
    """Los 28 eventos del plan. Una prueba comprueba que coinciden con el JSON Schema."""

    # Negocio e inventario. Los cinco primeros son los obligatorios del BRIEFING.
    INBOUND_ORDER_CREATED = "inbound_order_created"
    OUTBOUND_ORDER_CREATED = "outbound_order_created"
    STOCK_THRESHOLD_TRIGGERED = "stock_threshold_triggered"
    DIRECT_STOCK_EDIT_REJECTED = "direct_stock_edit_rejected"
    KIT_COST_VARIANCE_DETECTED = "kit_cost_variance_detected"
    ORDER_VALIDATION_FAILED = "order_validation_failed"
    ORDER_REJECTED = "order_rejected"
    PRODUCT_CREATED = "product_created"
    SUPPLIER_RATE_UPDATED = "supplier_rate_updated"
    INCIDENT_FILE_ANALYZED = "incident_file_analyzed"
    INCIDENT_FILE_REJECTED = "incident_file_rejected"
    INCIDENT_STATUS_CHANGED = "incident_status_changed"
    # Autenticación
    LOGIN_SUCCEEDED = "login_succeeded"
    LOGIN_FAILED = "login_failed"
    SESSION_EXPIRED = "session_expired"
    ACCESS_DENIED = "access_denied"
    PASSWORD_RESET_REQUESTED = "password_reset_requested"
    # Rendimiento
    API_LATENCY_RECORDED = "api_latency_recorded"
    PAGE_LOAD_RECORDED = "page_load_recorded"
    CACHE_LOOKUP_RECORDED = "cache_lookup_recorded"
    WEB_VITAL_RECORDED = "web_vital_recorded"
    # Errores
    FRONTEND_ERROR_CAPTURED = "frontend_error_captured"
    API_ERROR_RECORDED = "api_error_recorded"
    API_REQUEST_FAILED = "api_request_failed"
    # Navegación
    PAGE_VIEWED = "page_viewed"
    FORM_STARTED = "form_started"
    FORM_ABANDONED = "form_abandoned"
    LIST_FILTERED = "list_filtered"


def _real_date(value: str) -> str:
    # El patrón deja pasar un 31 de febrero; `fromisoformat`, no.
    datetime.fromisoformat(value)
    return value


# Los dos patrones son los del JSON Schema. Se validan como texto, y no con los
# tipos `UUID` y `datetime` de Pydantic, porque estos aceptan más formas
# (mayúsculas, sin guiones, otra zona horaria) y el contrato fija una sola.
Uuid = Annotated[
    str,
    StringConstraints(
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
    ),
]
UtcTimestamp = Annotated[
    str,
    StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$"),
    AfterValidator(_real_date),
]


class TelemetryEvent(BaseModel):
    """Un evento. Los ocho campos van siempre; los que pueden faltar van a nulo."""

    model_config = ConfigDict(extra="forbid")

    eventId: Uuid = Field(description="UUID del evento. Un reintento repite el mismo")
    timestamp: UtcTimestamp = Field(
        description="Cuándo ocurrió, no cuándo se envió. ISO 8601 en UTC con milisegundos",
        examples=["2026-12-24T09:30:00.000Z"],
    )
    # Sin valor por defecto: nulo es «no había», y hay que decirlo. Si faltara
    # el campo, no se distinguiría de un cliente mal instrumentado.
    sessionId: Uuid | None = Field(description="UUID de la sesión en el backoffice, o nulo")
    userId: Uuid | None = Field(description="UUID de la cuenta, o nulo. Nunca el email ni el nombre")
    event_type: EventType
    schemaVersion: Literal["1.0.0"]
    requestId: Uuid | None = Field(description="UUID de la petición HTTP que lo causó, o nulo")
    properties: dict[str, Any] = Field(description="Solo las propiedades que el plan permite a ese evento")


class TelemetryBatch(BaseModel):
    """El cuerpo de `POST /telemetry/events`.

    Los eventos llegan sin validar a propósito. Con `list[TelemetryEvent]`,
    FastAPI rechazaría el lote entero por un solo evento mal formado; así los
    valida `service.py`, uno a uno.
    """

    events: list[Any]


class TelemetryReceipt(BaseModel):
    """La respuesta: qué ha pasado con los eventos del lote."""

    received: int = Field(description="Eventos que traía el lote")
    stored: int = Field(description="Guardados, incluidos los que ya lo estaban de un envío anterior")
    rejected: int = Field(description="Descartados por no cumplir el contrato")


def _parse_utc(value: str) -> datetime:
    """Una fecha ISO 8601, en UTC. Sin zona horaria se entiende que ya es UTC.

    No se deja a Pydantic porque también admite números: `2026` sería un
    instante de 1970, y el informe saldría de otro período sin avisar.
    """
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
    except (ValueError, OverflowError):
        raise ValueError("la fecha tiene que ser ISO 8601, por ejemplo 2026-12-24T09:30:00Z") from None


# Un parámetro de fecha de la URL.
UtcDate = Annotated[datetime, BeforeValidator(_parse_utc)]


class ReportPeriod(BaseModel):
    """El período del informe, en UTC: el inicio está incluido y el fin, no."""

    # `from` es una palabra reservada de Python: solo se llama así en el JSON.
    from_: datetime = Field(serialization_alias="from")
    to: datetime


class TelemetryReport(BaseModel):
    """La respuesta de `GET /telemetry/report`."""

    period: ReportPeriod
    metrics: dict[str, list[dict[str, Any]]] = Field(
        description="Una lista de filas por métrica. Qué mide cada una: services/telemetry/README.md"
    )
