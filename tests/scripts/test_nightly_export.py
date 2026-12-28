"""Pruebas del proceso nocturno: qué día procesa y qué escribe en el CSV.

No usan la base de datos. Desde la raíz del repositorio:

    uv run --project data/pipelines python -m pytest tests/scripts/test_nightly_export.py
"""

import csv
import json
import sys
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import nightly_export  # noqa: E402  (va después de ajustar sys.path)

TODAY = date(2026, 3, 1)
DAY = date(2026, 2, 28)
EVENT = {
    "event_id": UUID(int=1),
    "event_type": "inbound_order_created",
    # Las 00:30 del 1 de marzo en Valencia: en UTC todavía es 28 de febrero.
    "timestamp": datetime(2026, 3, 1, 0, 30, tzinfo=timezone(timedelta(hours=1))),
    "received_at": datetime(2026, 2, 28, 23, 30, 2, tzinfo=UTC),
    "service": "backoffice",
    "user_id": UUID(int=2),
    "session_id": None,
    "tags": {"office": "valencia", "nota": 'Diseño, "básico"\ny más'},
}


class FakeConnection:
    """Devuelve unos eventos y guarda con qué fechas se pidieron."""

    def __init__(self, events):
        self.events = events

    def execute(self, _statement, parameters):
        self.parameters = parameters
        return self

    def mappings(self):
        return self.events


@pytest.mark.parametrize("value", [None, ""])
def test_target_date_is_yesterday_by_default(value):
    assert nightly_export.resolve_target_date(value, TODAY) == DAY


def test_target_date_can_be_any_past_day():
    assert nightly_export.resolve_target_date("2025-07-14", TODAY) == date(2025, 7, 14)


@pytest.mark.parametrize("value", ["14/07/2025", "2026-02-30", "ayer", "2026-03-01", "2026-03-02"])
def test_target_date_rejects_invalid_and_unfinished_days(value):
    with pytest.raises(nightly_export.InvalidTargetDateError):
        nightly_export.resolve_target_date(value, TODAY)


def test_export_asks_for_the_whole_day_in_utc_and_writes_every_column(tmp_path):
    path = tmp_path / "telemetry_2026-02-28.csv"
    connection = FakeConnection([EVENT])

    assert nightly_export.export_events(connection, DAY, path) == 1

    assert connection.parameters == {
        "day_start": datetime(2026, 2, 28, tzinfo=UTC),
        "day_end": datetime(2026, 3, 1, tzinfo=UTC),
    }
    with path.open(encoding="utf-8", newline="") as file:
        (row,) = csv.DictReader(file)
    assert tuple(row) == nightly_export.CSV_COLUMNS
    assert row["timestamp"] == "2026-02-28T23:30:00+00:00"
    assert row["user_id"] == str(UUID(int=2)) and row["session_id"] == ""
    assert json.loads(row["tags"]) == EVENT["tags"]


def test_day_without_events_leaves_a_csv_with_only_the_header(tmp_path):
    path = tmp_path / "telemetry_2026-02-28.csv"
    assert nightly_export.export_events(FakeConnection([]), DAY, path) == 0
    assert path.read_text(encoding="utf-8").strip() == ",".join(nightly_export.CSV_COLUMNS)


def test_export_that_breaks_halfway_leaves_no_file(tmp_path):
    with pytest.raises(AttributeError):
        nightly_export.export_events(
            FakeConnection([EVENT, EVENT | {"timestamp": None}]), DAY, tmp_path / "telemetry.csv"
        )
    assert list(tmp_path.iterdir()) == []
