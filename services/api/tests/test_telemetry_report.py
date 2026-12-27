"""`GET /telemetry/report`: quién lo ve, qué período cubre y cuándo sale de la caché.

Qué calcula cada métrica se prueba en `test_telemetry_analysis.py`.
"""

from __future__ import annotations

import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import event as sql_event
from sqlmodel import Session

from app.cache import TTLCache
from app.domains.auth.security import create_access_token
from app.domains.telemetry import router as telemetry_router
from app.domains.telemetry.models import TelemetryEventRow
from app.domains.telemetry.report import InvalidPeriodError, resolve_period
from app.domains.users import service as users_service
from app.domains.users.schemas import Role
from app.main import TELEMETRY_REPORT_TTL_SECONDS
from sql_db import sqlite_engine
from test_protected_routes import SECRET, ProtectedRoutesTestCase

METRICS = {"events_per_day", "error_rate_by_type", "page_load_by_route", "auth_failure_rate"}
DAY = "2026-12-24"
NEXT_DAY = "2026-12-25"
NOW = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)


class ReportTestCase(ProtectedRoutesTestCase):
    def setUp(self):
        super().setUp()
        self.engine = self.app.state.db_engine = sqlite_engine()
        self.addCleanup(self.engine.dispose)
        users_service.set_role(self.users, self.ana.id, Role.ADMIN)
        self.seconds = 0.0
        self.app.state.telemetry_report_cache = TTLCache(
            TELEMETRY_REPORT_TTL_SECONDS, clock=lambda: self.seconds
        )
        self.queries = 0

        def count(*_args):
            self.queries += 1

        sql_event.listen(self.engine, "before_cursor_execute", count)

    def add(self, when: datetime, event_type: str = "page_viewed") -> None:
        with Session(self.engine) as session:
            session.add(
                TelemetryEventRow(
                    event_id=uuid4(),
                    event_type=event_type,
                    timestamp=when,
                    received_at=when,
                    service="backoffice",
                    tags={},
                )
            )
            session.commit()

    def get(self, query: str = "", **kwargs):
        return self.call("GET", f"/telemetry/report{query}", **{"token": self.token, **kwargs})

    def report(self, query: str = "") -> dict:
        response = self.get(query)
        self.assertEqual(response.status_code, 200, response.body)
        return response.json()

    def total(self, query: str = "") -> int:
        return sum(row["events"] for row in self.report(query)["metrics"]["events_per_day"])


class AccessTests(ReportTestCase):
    def test_only_an_admin_sees_it_even_when_cached(self):
        self.report()
        self.assertEqual(self.get(token=None).status_code, 401)
        for role in (Role.USER, Role.MANAGER):
            users_service.set_role(self.users, self.ana.id, role)
            with self.subTest(role=role):
                self.assertEqual(self.get().status_code, 403)

    def test_someone_else_gets_the_403_before_any_hint_about_the_dates(self):
        users_service.set_role(self.users, self.ana.id, Role.USER)
        self.assertEqual(self.get("?start_date=ayer").status_code, 403)


class PeriodTests(ReportTestCase):
    def test_without_dates_it_covers_the_last_seven_days(self):
        now = datetime.now(UTC)
        self.add(now - timedelta(days=6, hours=23))
        self.add(now - timedelta(days=7, hours=1))
        report = self.report()
        self.assertEqual(set(report), {"period", "metrics"})
        self.assertEqual(set(report["metrics"]), METRICS)
        start, end = (datetime.fromisoformat(report["period"][key]) for key in ("from", "to"))
        self.assertEqual(end - start, timedelta(days=7))
        self.assertEqual(end.utcoffset(), timedelta(0))
        self.assertLess(abs(end - now), timedelta(minutes=1))
        self.assertEqual(self.total(), 1)

    def test_the_start_is_included_and_the_end_is_not(self):
        self.add(datetime(2026, 12, 24, tzinfo=UTC))
        self.add(datetime(2026, 12, 25, tzinfo=UTC))
        query = f"?start_date={DAY}&end_date={NEXT_DAY}"
        self.assertEqual(self.total(query), 1)
        self.assertEqual(
            self.report(query)["period"],
            {"from": "2026-12-24T00:00:00Z", "to": "2026-12-25T00:00:00Z"},
        )

    def test_another_time_zone_is_converted_to_utc(self):
        query = "?start_date=2026-12-24T01:00:00%2B01:00&end_date=2026-12-24T05:00:00-05:00"
        # El cliente de pruebas pasa la query tal cual, como llega por la red.
        self.assertEqual(
            self.report(query)["period"],
            {"from": "2026-12-24T00:00:00Z", "to": "2026-12-24T10:00:00Z"},
        )

    def test_a_period_without_events_is_an_empty_report(self):
        report = self.report(f"?start_date={DAY}&end_date={NEXT_DAY}")
        self.assertEqual(report["metrics"], {name: [] for name in METRICS})

    def test_a_wrong_period_is_a_422(self):
        queries = {
            "al revés": f"?start_date={NEXT_DAY}&end_date={DAY}",
            "vacío": f"?start_date={DAY}&end_date={DAY}",
            "empieza en el futuro": "?start_date=2999-01-01",
            "no es una fecha": "?start_date=ayer",
            "solo el año": "?start_date=2026",
            "un número": "?start_date=1766534400",
            "sin valor": "?start_date=",
            "no cabe en UTC": "?start_date=0001-01-01T00:00:00%2B14:00",
        }
        for name, query in queries.items():
            with self.subTest(name):
                self.assertEqual(self.get(query).status_code, 422)
        self.assertEqual(self.queries, 0)

    def test_with_only_one_date_the_other_is_the_default(self):
        start, end = NOW - timedelta(days=30), NOW - timedelta(days=1)
        only_start = resolve_period(start, None, NOW)
        self.assertEqual((only_start.from_, only_start.to), (start, NOW))
        only_end = resolve_period(None, end, NOW)
        self.assertEqual((only_end.from_, only_end.to), (NOW - timedelta(days=7), end))
        with self.assertRaises(InvalidPeriodError):
            resolve_period(None, NOW - timedelta(days=8), NOW)


class CacheTests(ReportTestCase):
    def setUp(self):
        super().setUp()
        patcher = patch.object(
            telemetry_router, "build_report", side_effect=telemetry_router.build_report
        )
        self.build = patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_same_request_is_not_recalculated_for_sixty_seconds(self):
        for query in ("", f"?start_date={DAY}&end_date={NEXT_DAY}"):
            with self.subTest(query=query):
                self.build.reset_mock()
                first = self.report(query)
                self.queries = 0
                self.seconds += 59.9
                # También el período: es el de los datos que se enseñan.
                self.assertEqual(self.report(query), first)
                self.assertEqual((self.build.call_count, self.queries), (1, 0))
                self.seconds += 0.1
                self.report(query)
                self.assertEqual(self.build.call_count, 2)

    def test_other_dates_are_another_report(self):
        self.add(datetime(2026, 12, 24, 12, tzinfo=UTC))
        self.assertEqual(self.total(f"?start_date={DAY}&end_date={NEXT_DAY}"), 1)
        self.assertEqual(self.total(f"?start_date={NEXT_DAY}&end_date=2026-12-26"), 0)

    def test_the_same_instant_written_differently_is_the_same_report(self):
        self.report(f"?start_date={DAY}&end_date={NEXT_DAY}")
        self.report("?start_date=2026-12-24T01:00:00%2B01:00&end_date=2026-12-25T00:00:00Z")
        self.assertEqual(self.build.call_count, 1)


class DefaultTtlTests(ProtectedRoutesTestCase):
    def test_the_ttl_is_sixty_seconds(self):
        self.assertEqual(self.app.state.telemetry_report_cache._ttl, 60)


if __name__ == "__main__":
    unittest.main()
