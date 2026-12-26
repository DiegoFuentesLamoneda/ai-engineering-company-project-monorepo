"""Las métricas de `services/telemetry/analysis.py`, sobre la tabla de verdad en SQLite.

Están aquí, y no junto al paquete, para usar el modelo `TelemetryEventRow`: si
cambia una columna, estas pruebas fallan.
"""

from __future__ import annotations

import json
import unittest
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from nexova_telemetry.analysis import (
    auth_failure_rate,
    error_rate_by_type,
    events_per_day,
    page_load_by_route,
)
from sqlmodel import Session

from app.domains.telemetry.models import TelemetryEventRow
from sql_db import sqlite_engine

START = datetime(2026, 12, 24, tzinfo=UTC)
END = datetime(2026, 12, 27, tzinfo=UTC)
METRICS = (events_per_day, error_rate_by_type, page_load_by_route, auth_failure_rate)


class AnalysisTestCase(unittest.TestCase):
    def setUp(self):
        engine = sqlite_engine()
        self.addCleanup(engine.dispose)
        self.session = Session(engine)
        self.addCleanup(self.session.close)

    def add(self, event_type: str, when: datetime, **tags) -> None:
        self.session.add(
            TelemetryEventRow(
                event_id=uuid4(),
                event_type=event_type,
                timestamp=when,
                received_at=when,
                service="backoffice",
                tags=tags,
            )
        )
        self.session.commit()

    def run_metric(self, metric):
        return metric(self.session.connection(), START, END)


class CommonRulesTests(AnalysisTestCase):
    def test_without_events_every_metric_is_an_empty_list(self):
        for metric in METRICS:
            with self.subTest(metric.__name__):
                self.assertEqual(self.run_metric(metric), [])

    def test_twice_gives_the_same_and_it_is_valid_json(self):
        self.add("page_load_recorded", START, route="/login", lcp_ms=200)
        self.add("api_request_failed", START, route="/")
        self.add("login_failed", START, route="/login", reason="invalid_credentials")
        for metric in METRICS:
            with self.subTest(metric.__name__):
                first = self.run_metric(metric)
                self.assertTrue(first)
                self.assertEqual(first, self.run_metric(metric))
                json.dumps(first, allow_nan=False)


class EventsPerDayTests(AnalysisTestCase):
    def test_counts_by_day_and_type(self):
        self.add("page_viewed", START + timedelta(hours=1))
        self.add("page_viewed", START + timedelta(hours=23, minutes=59))
        self.add("form_started", START + timedelta(hours=2))
        self.add("page_viewed", START + timedelta(days=1))
        self.assertEqual(
            self.run_metric(events_per_day),
            [
                {"date": "2026-12-24", "event_type": "form_started", "events": 1},
                {"date": "2026-12-24", "event_type": "page_viewed", "events": 2},
                {"date": "2026-12-25", "event_type": "page_viewed", "events": 1},
            ],
        )

    def test_start_is_included_and_end_is_not(self):
        self.add("page_viewed", START - timedelta(milliseconds=1))
        self.add("page_viewed", START)
        self.add("page_viewed", END)
        self.assertEqual(
            self.run_metric(events_per_day),
            [{"date": "2026-12-24", "event_type": "page_viewed", "events": 1}],
        )


class ErrorRateTests(AnalysisTestCase):
    def test_divides_by_all_the_events_of_that_day(self):
        self.add("api_request_failed", START)
        self.add("page_viewed", START)
        self.add("page_viewed", START)
        self.add("order_rejected", START)
        self.add("page_viewed", START + timedelta(days=1))
        rows = {(r["date"], r["event_type"]): r for r in self.run_metric(error_rate_by_type)}
        self.assertEqual(
            rows["2026-12-24", "api_request_failed"],
            {
                "date": "2026-12-24",
                "event_type": "api_request_failed",
                "errors": 1,
                "total_events": 4,
                "error_rate": 0.25,
            },
        )
        # Un día sin fallos sale con 0, y una orden rechazada no es un fallo técnico.
        self.assertEqual(rows["2026-12-25", "api_request_failed"]["error_rate"], 0)
        self.assertEqual(
            {event_type for _, event_type in rows},
            {"api_request_failed", "frontend_error_captured"},
        )


class PageLoadTests(AnalysisTestCase):
    def test_average_and_p95_by_route(self):
        self.add("page_load_recorded", START, route="/login", lcp_ms=100, ttfb_ms=40)
        self.add("page_load_recorded", START, route="/login", lcp_ms=300)
        self.add("page_load_recorded", START, route="/", lcp_ms=80.5)
        self.assertEqual(
            self.run_metric(page_load_by_route),
            [
                {
                    "date": "2026-12-24",
                    "route": "/",
                    "loads": 1,
                    "lcp_ms_avg": 80.5,
                    "ttfb_ms_avg": None,
                    "lcp_ms_p95": 80.5,
                },
                {
                    "date": "2026-12-24",
                    "route": "/login",
                    "loads": 2,
                    "lcp_ms_avg": 200.0,
                    "ttfb_ms_avg": 40.0,
                    "lcp_ms_p95": 290.0,
                },
            ],
        )

    def test_malformed_values_are_left_out_without_breaking_the_report(self):
        self.add("page_load_recorded", START, route="/login", lcp_ms=100, ttfb_ms={"a": 1})
        for route, lcp in [
            (None, 1),
            (["/x"], 1),
            ({"x": 1}, 1),
            ("/login", None),
            ("/login", "inf"),
            ("/login", [1]),
            ("/login", -5),
            ("/login", True),
            ("/login", 10**400),
        ]:
            self.add("page_load_recorded", START, route=route, lcp_ms=lcp)
        rows = self.run_metric(page_load_by_route)
        self.assertEqual([(r["route"], r["loads"], r["lcp_ms_avg"]) for r in rows], [("/login", 1, 100.0)])
        self.assertIsNone(rows[0]["ttfb_ms_avg"])


class AuthFailureRateTests(AnalysisTestCase):
    def test_failed_attempts_divided_by_all_the_attempts_of_each_day(self):
        self.add("login_failed", START)
        for _ in range(3):
            self.add("login_succeeded", START)
        # Los demás eventos del día no son intentos de entrar.
        self.add("page_viewed", START)
        self.add("session_expired", START)
        self.add("login_succeeded", START + timedelta(days=2))
        self.assertEqual(
            self.run_metric(auth_failure_rate),
            [
                {"date": "2026-12-24", "failed": 1, "attempts": 4, "failure_rate": 0.25},
                {"date": "2026-12-26", "failed": 0, "attempts": 1, "failure_rate": 0.0},
            ],
        )

    def test_a_period_with_only_failures_is_a_rate_of_1(self):
        self.add("login_failed", START)
        self.assertEqual(
            self.run_metric(auth_failure_rate),
            [{"date": "2026-12-24", "failed": 1, "attempts": 1, "failure_rate": 1.0}],
        )

    def test_a_day_without_attempts_is_not_in_the_list(self):
        self.add("page_viewed", START)
        self.assertEqual(self.run_metric(auth_failure_rate), [])


if __name__ == "__main__":
    unittest.main()
