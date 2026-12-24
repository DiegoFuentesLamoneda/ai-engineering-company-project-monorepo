"""Dependencias del dominio de incidencias."""

from fastapi import Request

from ...cache import TTLCache
from .database import IncidentRepository
from .schemas import IncidentSummary
from .service import ResultsStore


def get_results_store(request: Request) -> ResultsStore:
    """El almacén del último análisis. Uno por app: cada app de pruebas tiene el suyo."""
    return request.app.state.incident_results


def get_incident_repository(request: Request) -> IncidentRepository:
    """El repositorio del gestor que abrió la app al arrancar (ver `main.lifespan`)."""
    return request.app.state.incidents


def get_summary_cache(request: Request) -> TTLCache[IncidentSummary]:
    """El resumen en caché. Uno por app, como el almacén de análisis."""
    return request.app.state.incident_summary_cache
