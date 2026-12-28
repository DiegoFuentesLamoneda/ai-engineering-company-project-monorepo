"""Pruebas HTTP del reporte de desempeño de negocio: el contrato que usará el dashboard.

Las consultas del pipeline usan esquemas y listas de Postgres, que SQLite no tiene. Aquí se
sustituyen: lo que se comprueba es qué responde cada ruta con lo que devuelven.
"""

from __future__ import annotations

import unittest
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID

from business_performance.queries import WeeklyPerformance
from nexova_task_queue.client import QueueUnavailableError
from nexova_task_queue.tasks import generate_weekly_report

from app.domains.users import service as users_service
from app.domains.users.schemas import Role
from sql_db import sqlite_engine
from test_protected_routes import ProtectedRoutesTestCase

PERFORMANCE = "/reporting/weekly-office-program-performance"
RUNS = "/reporting/pipeline-runs"
LATEST = f"{RUNS}/latest"
RUN_ID = UUID("5b0f0c55-4c57-4a53-8f0e-2d6e6f0c9a11")
TASK_ID = "0d9c2f6e-7a63-4a7e-9d5b-3c1f7f0b8e42"

RUN = {
    "run_id": RUN_ID,
    "trigger": "schedule",
    "requested_week_start": None,
    "weeks": [date(2026, 7, 13)],
    "status": "completed",
    "phase": "load",
    "started_at": datetime(2026, 7, 20, 5, 0, tzinfo=timezone.utc),
    "finished_at": datetime(2026, 7, 20, 5, 1, tzinfo=timezone.utc),
    "source_events_total": 40,
    "records_extracted": 12,
    "records_rejected": 1,
    "rejected_reasons": {"missing_office": 1},
    "records_duplicated": 0,
    "records_loaded": 1,
    "error_message": None,
}


class ReportingTestCase(ProtectedRoutesTestCase):
    def setUp(self):
        super().setUp()
        self.app.state.db_engine = sqlite_engine()
        self.addCleanup(self.app.state.db_engine.dispose)
        users_service.set_role(self.users, self.ana.id, Role.ADMIN)

    def stub(self, name, **behaviour):
        patcher = patch(f"nexova_reporting.router.{name}", **behaviour)
        self.addCleanup(patcher.stop)
        return patcher.start()


class AccessTests(ReportingTestCase):
    def test_only_an_admin_gets_in(self):
        launch = self.stub("enqueue")
        users_service.set_role(self.users, self.ana.id, Role.USER)
        for method, path in [("GET", PERFORMANCE), ("GET", LATEST), ("POST", RUNS)]:
            with self.subTest(route=f"{method} {path}"):
                self.assertEqual(self.call(method, path).status_code, 401)
                self.assertEqual(self.call(method, path, token=self.token).status_code, 403)
        launch.assert_not_called()


class WeeklyPerformanceTests(ReportingTestCase):
    def get(self, query=""):
        return self.call("GET", PERFORMANCE + query, token=self.token)

    def test_the_response_is_the_one_in_the_briefing(self):
        entry = {
            "office": "valencia",
            "programme_id": "PRG-001",
            "total_material_cost": Decimal("1240.50"),
            "kits_delivered_count": 18,
            "shortage_events_count": 1,
            "cost_variance_events_count": 0,
            "currency": "EUR",
        }
        query = self.stub(
            "get_weekly_performance", return_value=WeeklyPerformance(date(2026, 7, 13), [entry])
        )
        response = self.get("?week_start=2026-07-13")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"week_start": "2026-07-13", "entries": [{**entry, "total_material_cost": 1240.5}]},
        )
        self.assertEqual(query.call_args.args[1], date(2026, 7, 13))

    def test_a_week_without_activity_is_not_an_error(self):
        self.stub("get_weekly_performance", return_value=WeeklyPerformance(date(2026, 7, 13), []))
        response = self.get()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"week_start": "2026-07-13", "entries": []})

    def test_a_week_never_computed_is_404(self):
        self.stub("get_weekly_performance", return_value=None)
        self.assertEqual(self.get("?week_start=2026-07-13").status_code, 404)
        self.assertEqual(self.get().status_code, 404)

    def test_week_start_has_to_be_a_monday(self):
        response = self.get("?week_start=2026-07-14")
        self.assertEqual(response.status_code, 422)
        self.assertIn("no es lunes", response.json()["detail"])
        self.assertEqual(self.get("?week_start=ayer").status_code, 422)


class LatestRunTests(ReportingTestCase):
    def test_it_returns_the_run_with_its_counts(self):
        self.stub("get_latest_run", return_value=RUN)
        response = self.call("GET", LATEST, token=self.token)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body.keys(), RUN.keys())
        self.assertEqual(body["run_id"], str(RUN_ID))
        self.assertEqual(body["weeks"], ["2026-07-13"])
        self.assertEqual(body["rejected_reasons"], {"missing_office": 1})

    def test_without_runs_it_is_404(self):
        self.stub("get_latest_run", return_value=None)
        self.assertEqual(self.call("GET", LATEST, token=self.token).status_code, 404)


class ManualRunTests(ReportingTestCase):
    def post(self, body=None):
        return self.call("POST", RUNS, token=self.token, json_body=body)

    def test_it_answers_202_with_the_task_id(self):
        enqueue = self.stub("enqueue", return_value=TASK_ID)
        for body, week_start in [(None, None), ({"week_start": "2026-07-13"}, "2026-07-13")]:
            with self.subTest(body=body):
                response = self.post(body)
                self.assertEqual(response.status_code, 202)
                self.assertEqual(response.json(), {"task_id": TASK_ID})
                # El mensaje lleva solo la semana, nunca datos.
                enqueue.assert_called_with(generate_weekly_report, week_start=week_start)

    def test_it_does_not_touch_the_database(self):
        self.stub("enqueue", return_value=TASK_ID)
        self.app.state.db_engine = None
        self.assertEqual(self.post().status_code, 202)

    def test_queue_down_is_503(self):
        self.stub("enqueue", side_effect=QueueUnavailableError())
        self.assertEqual(self.post().status_code, 503)

    def test_a_week_that_cannot_be_computed_is_422(self):
        enqueue = self.stub("enqueue")
        for body in [
            {"week_start": "2026-07-14"},  # martes
            {"week_start": "2099-01-05"},  # sin terminar
            {"week_start": "2001-01-01"},  # demasiado antigua
            {"week_strat": "2026-07-13"},  # con una errata, no se calcula otra semana
        ]:
            with self.subTest(body=body):
                self.assertEqual(self.post(body).status_code, 422)
        enqueue.assert_not_called()


if __name__ == "__main__":
    unittest.main()
