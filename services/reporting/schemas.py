"""El contrato del reporte. Lo consume el dashboard: cambiar un nombre aquí lo rompe."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PerformanceEntry(BaseModel):
    office: str
    programme_id: str
    # Postgres lo guarda exacto. Sale como número, y no como texto, porque así es en el BRIEFING.
    total_material_cost: float
    kits_delivered_count: int
    shortage_events_count: int
    cost_variance_events_count: int
    currency: str


class WeeklyPerformanceResponse(BaseModel):
    week_start: date
    entries: list[PerformanceEntry]


class PipelineRunResponse(BaseModel):
    run_id: UUID
    trigger: Literal["schedule", "manual"]
    requested_week_start: date | None
    weeks: list[date]
    status: Literal["running", "completed", "failed"]
    phase: Literal["resolve_weeks", "extract", "transform", "load"]
    started_at: datetime
    finished_at: datetime | None
    source_events_total: int
    records_extracted: int
    records_rejected: int
    rejected_reasons: dict[str, int]
    records_duplicated: int
    records_loaded: int
    error_message: str | None


class ManualRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    week_start: date | None = None


class ManualRunResponse(BaseModel):
    run_id: UUID


class ReportingError(BaseModel):
    """La misma forma que los demás errores de la API."""

    detail: str
