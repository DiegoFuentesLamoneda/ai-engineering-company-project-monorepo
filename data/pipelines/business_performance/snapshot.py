"""Resumen de validación de una semana, en `data/eval/`.

Lleva recuentos y comprobaciones, nunca costos: las cifras del reporte solo viven en
la base de datos.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .transform import TransformedWeek

SNAPSHOT_DIR = Path(__file__).parents[2] / "eval" / "weekly_office_program_performance"


def write_snapshot(
    week_start: date,
    week: TransformedWeek,
    source_events_total: int,
    records_loaded: int,
    directory: Path = SNAPSHOT_DIR,
) -> Path:
    counted = sum(
        row.kits_delivered_count + row.shortage_events_count + row.cost_variance_events_count
        for row in week.rows
    )
    valid = week.records_extracted - week.records_rejected - week.records_duplicated
    snapshot = {
        "week_start": week_start.isoformat(),
        "source_events_total": source_events_total,
        "records_extracted": week.records_extracted,
        "records_rejected": week.records_rejected,
        "rejected_reasons": week.rejected_reasons,
        "records_duplicated": week.records_duplicated,
        "records_loaded": records_loaded,
        "checks": {
            "all_calculated_rows_loaded": records_loaded == len(week.rows),
            # Las entradas suman dinero, no un conteo: por eso «como mucho».
            "counts_fit_in_valid_events": counted <= valid,
            "rejected_under_5_percent": week.records_rejected <= 0.05 * week.records_extracted,
        },
    }
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{week_start.isoformat()}.json"
    path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
