"""Qué propiedades puede llevar cada evento que envía el backoffice (*allowlist*).

Copia de `docs/telemetry/event-schemas.json`: ese archivo no viaja en la imagen
Docker de la API. Una prueba compara los dos, así que no se pueden separar.

Solo están los eventos que emite el backoffice. Los que emite la propia API
(`product_created`, `api_error_recorded`…) no se admiten por esta ruta, que es
pública: cualquiera podría inventárselos (plan, §8).

Se comprueban los **nombres** de las propiedades, no sus valores.
"""

from __future__ import annotations

from dataclasses import dataclass

from .schemas import EventType


@dataclass(frozen=True)
class AllowedProperties:
    required: frozenset[str]
    optional: frozenset[str] = frozenset()

    def accept(self, names: set[str]) -> bool:
        """Están todas las obligatorias y no sobra ninguna."""
        return self.required <= names <= self.required | self.optional


# Las seis dimensiones mínimas que pide el BRIEFING en los eventos de inventario.
_INVENTORY = frozenset(
    {"office", "product_id", "product_category", "programme_id", "quantity", "currency"}
)

ALLOWED_PROPERTIES: dict[EventType, AllowedProperties] = {
    EventType.INBOUND_ORDER_CREATED: AllowedProperties(_INVENTORY | {"order_id", "unit_cost"}),
    EventType.OUTBOUND_ORDER_CREATED: AllowedProperties(_INVENTORY | {"order_id", "exit_type"}),
    EventType.STOCK_THRESHOLD_TRIGGERED: AllowedProperties(
        _INVENTORY | {"order_id", "stock_after", "min_stock"},
    ),
    EventType.DIRECT_STOCK_EDIT_REJECTED: AllowedProperties(_INVENTORY | {"method", "route", "status_code"}),
    EventType.KIT_COST_VARIANCE_DETECTED: AllowedProperties(
        _INVENTORY | {"order_id", "unit_cost", "baseline_unit_cost", "variance_pct", "threshold_pct", "baseline_orders"},
    ),
    EventType.ORDER_VALIDATION_FAILED: AllowedProperties(_INVENTORY | {"order_type", "source", "errors"}),
    EventType.ORDER_REJECTED: AllowedProperties(
        _INVENTORY | {"order_type", "reason"},
        frozenset({"available_stock"}),
    ),
    EventType.LOGIN_SUCCEEDED: AllowedProperties(frozenset({"route"})),
    EventType.LOGIN_FAILED: AllowedProperties(frozenset({"reason", "route"})),
    EventType.SESSION_EXPIRED: AllowedProperties(frozenset({"trigger", "route", "had_open_form"})),
    EventType.PAGE_LOAD_RECORDED: AllowedProperties(
        frozenset({"route", "lcp_ms"}),
        frozenset({"ttfb_ms", "fcp_ms"}),
    ),
    EventType.WEB_VITAL_RECORDED: AllowedProperties(frozenset({"route", "metric", "value", "metric_id"})),
    EventType.FRONTEND_ERROR_CAPTURED: AllowedProperties(
        frozenset({"source", "route", "error_name", "fingerprint"}),
        frozenset({"digest", "release"}),
    ),
    EventType.API_REQUEST_FAILED: AllowedProperties(frozenset({"target", "method", "route", "reason"})),
    EventType.PAGE_VIEWED: AllowedProperties(frozenset({"route", "section"}), frozenset({"previous_route"})),
    EventType.FORM_STARTED: AllowedProperties(frozenset({"form_id"})),
    EventType.FORM_ABANDONED: AllowedProperties(
        frozenset({"form_id", "reason", "duration_seconds", "failed_attempts"}),
    ),
    EventType.LIST_FILTERED: AllowedProperties(
        frozenset({"list_id", "filter_name"}),
        frozenset({"filter_value"}),
    ),
}
