"""Dependencias del dominio de telemetría."""

from fastapi import Request

from ...cache import TTLCache
from .schemas import TelemetryReport


def get_report_cache(request: Request) -> TTLCache[TelemetryReport]:
    """Los informes en caché. Una por app: cada app de pruebas tiene la suya."""
    return request.app.state.telemetry_report_cache
