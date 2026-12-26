"""La ruta de telemetría: qué guarda, qué rechaza y qué responde. No toca Supabase."""

from __future__ import annotations

import json
import math
import unittest
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import event as sql_event
from sqlmodel import Session, select

from app.config import load_settings
from app.domains.telemetry.allowlist import ALLOWED_PROPERTIES
from app.domains.telemetry.models import TelemetryEventRow
from app.domains.telemetry.schemas import MAX_EVENTS_PER_BATCH, EventType, TelemetryEvent
from app.main import create_app
from http_client import request
from sql_db import sqlite_engine

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "docs" / "telemetry" / "event-schemas.json"
USER = "3f2b8c1e-5d4a-4c6b-9e7f-1a2b3c4d5e6f"
SESSION = "7c1f4a90-2b6d-4e8a-9f11-5a6b7c8d9e0f"


def event(**changes) -> dict:
    """Un evento válido, con un `eventId` nuevo cada vez."""
    return {
        "eventId": str(uuid4()),
        "timestamp": "2026-12-24T09:30:00.000Z",
        "sessionId": SESSION,
        "userId": USER,
        "event_type": "form_started",
        "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {"form_id": "inbound_order"},
    } | changes


class TelemetryRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(load_settings({}))
        self.engine = self.app.state.db_engine = sqlite_engine()
        self.addCleanup(self.engine.dispose)

    def post(self, *events):
        return request(self.app, "POST", "/telemetry/events", json_body={"events": list(events)})

    def rows(self) -> list[TelemetryEventRow]:
        with Session(self.engine) as session:
            return list(session.exec(select(TelemetryEventRow)))

    def assert_receipt(self, response, *, received: int, stored: int, rejected: int) -> None:
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"received": received, "stored": stored, "rejected": rejected}
        )

    def test_each_field_lands_in_its_column(self) -> None:
        sent = event()
        self.assert_receipt(self.post(sent), received=1, stored=1, rejected=0)
        (row,) = self.rows()
        self.assertEqual(row.event_id, UUID(sent["eventId"]))
        self.assertEqual(row.event_type, "form_started")
        # SQLite pierde la zona horaria; Postgres la guarda.
        self.assertEqual(row.timestamp.replace(tzinfo=None), datetime(2026, 12, 24, 9, 30))
        self.assertIsNotNone(row.received_at)
        self.assertEqual(row.service, "backoffice")
        self.assertEqual((row.user_id, row.session_id), (UUID(USER), UUID(SESSION)))
        self.assertEqual(row.tags, {"form_id": "inbound_order"})

    def test_a_mixed_batch_keeps_the_valid_ones(self) -> None:
        good = [event(), event()]
        response = self.post(good[0], event(event_type="click"), "ni siquiera un objeto", good[1])
        self.assert_receipt(response, received=4, stored=2, rejected=2)
        self.assertEqual({str(row.event_id) for row in self.rows()}, {e["eventId"] for e in good})

    def test_a_batch_is_a_single_insert(self) -> None:
        inserts = []

        @sql_event.listens_for(self.engine, "before_cursor_execute")
        def spy(conn, cursor, statement, parameters, context, executemany):
            if statement.startswith("INSERT"):
                inserts.append(executemany)

        self.post(*[event() for _ in range(20)])
        self.assertEqual(inserts, [False])  # uno, y no repetido fila a fila
        self.assertEqual(len(self.rows()), 20)

    def test_a_retry_answers_the_same_and_stores_nothing_twice(self) -> None:
        batch = [event(), event()]
        for _ in range(2):
            self.assert_receipt(self.post(*batch), received=2, stored=2, rejected=0)
        self.assertEqual(len(self.rows()), 2)

    def test_an_event_twice_in_the_same_batch_is_stored_once(self) -> None:
        repeated = event()
        self.assert_receipt(self.post(repeated, repeated), received=2, stored=2, rejected=0)
        self.assertEqual(len(self.rows()), 1)

    def test_without_valid_events_the_database_is_not_touched(self) -> None:
        # Sin motor, cualquier consulta fallaría.
        self.app.state.db_engine = None
        self.assert_receipt(self.post(), received=0, stored=0, rejected=0)
        self.assert_receipt(self.post({}), received=1, stored=0, rejected=1)

    def test_a_database_failure_is_a_500_that_the_backoffice_retries(self) -> None:
        TelemetryEventRow.__table__.drop(self.engine)
        with self.assertLogs("nexova.errors", level="ERROR"):
            self.assertEqual(self.post(event()).status_code, 500)

    def test_logs_types_and_counts_but_no_other_data(self) -> None:
        with self.assertLogs("nexova.telemetry", level="INFO") as logs:
            self.post(event(), event(event_type="dato-interno"))
        self.assertEqual(
            [r.getMessage() for r in logs.records],
            ["Eventos guardados: 1 (form_started). Rechazados: 1"],
        )

    def test_the_browser_can_deliver_a_beacon_from_the_backoffice(self) -> None:
        # Lo que pregunta el navegador antes de un `sendBeacon` con JSON.
        response = request(
            self.app,
            "OPTIONS",
            "/telemetry/events",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["access-control-allow-origin"], "http://localhost:3000")
        self.assertEqual(response.headers["access-control-allow-credentials"], "true")

    def test_only_a_body_without_an_events_list_is_a_422(self) -> None:
        for body in ({}, [], {"events": None}, {"events": {}}, {"events": "x"}):
            with self.subTest(body=body):
                response = request(self.app, "POST", "/telemetry/events", json_body=body)
                self.assertEqual(response.status_code, 422)

    def test_session_and_user_can_be_null(self) -> None:
        self.assert_receipt(
            self.post(event(sessionId=None, userId=None)), received=1, stored=1, rejected=0
        )

    def test_every_field_of_the_envelope_is_required(self) -> None:
        for field in event():
            incomplete = event()
            del incomplete[field]
            with self.subTest(field=field):
                self.assert_receipt(self.post(incomplete), received=1, stored=0, rejected=1)

    def test_rejects_what_breaks_the_contract(self) -> None:
        cases = {
            "tipo fuera del plan": event(event_type="click"),
            "uuid en mayúsculas": event(eventId=USER.upper()),
            "email como userId": event(userId="ana@nexova.es"),
            "sin milisegundos": event(timestamp="2026-12-24T09:30:00Z"),
            "fecha imposible": event(timestamp="2026-02-31T09:30:00.000Z"),
            "otra versión": event(schemaVersion="2.0.0"),
            "properties no es un objeto": event(properties=[]),
            "campo de más": event(email="ana@nexova.es"),
            "propiedad fuera del allowlist": event(
                properties={"form_id": "inbound_order", "email": "ana@nexova.es"}
            ),
            "falta una propiedad obligatoria": event(properties={}),
            "evento que solo emite la API": event(
                event_type="cache_lookup_recorded", properties={"cache_name": "a", "result": "hit"}
            ),
            # Python los acepta; JSONB, no. Tumbarían el lote entero.
            "NaN": event(properties={"form_id": math.nan}),
            "carácter nulo": event(properties={"form_id": "a\0b"}),
            "medio emoji": event(properties={"form_id": "\ud83d"}),
        }
        for name, bad in cases.items():
            with self.subTest(name):
                self.assert_receipt(self.post(event(), bad), received=2, stored=1, rejected=1)

    def test_events_over_the_limit_are_rejected(self) -> None:
        batch = [event() for _ in range(MAX_EVENTS_PER_BATCH + 3)]
        self.assert_receipt(
            self.post(*batch), received=len(batch), stored=MAX_EVENTS_PER_BATCH, rejected=3
        )


class ContractTests(unittest.TestCase):
    """El modelo y `event-schemas.json` dicen lo mismo: si uno cambia, esto falla."""

    def setUp(self) -> None:
        self.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_same_event_types(self) -> None:
        self.assertEqual([e.value for e in EventType], self.schema["properties"]["event_type"]["enum"])

    def test_same_envelope(self) -> None:
        self.assertEqual(list(TelemetryEvent.model_fields), self.schema["required"])

    def test_same_properties_for_each_event_of_the_backoffice(self) -> None:
        expected = {}
        for name, definition in self.schema["definitions"].items():
            if "backoffice" in definition.get("x-emitted-by", []):
                required = set(definition["required"])
                expected[name] = (required, set(definition["properties"]) - required)
        actual = {
            name.value: (set(allowed.required), set(allowed.optional))
            for name, allowed in ALLOWED_PROPERTIES.items()
        }
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
