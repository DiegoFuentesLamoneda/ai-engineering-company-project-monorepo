"""El stub de telemetría: qué lotes acepta, qué responde y qué deja en el log."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from app.config import load_settings
from app.domains.telemetry.schemas import MAX_EVENTS_PER_BATCH, EventType, TelemetryEvent
from app.main import create_app
from http_client import request

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "docs" / "telemetry" / "event-schemas.json"
UUID = "3f2b8c1e-5d4a-4c6b-9e7f-1a2b3c4d5e6f"


def event(**changes) -> dict:
    return {
        "eventId": UUID,
        "timestamp": "2026-12-24T09:30:00.000Z",
        "sessionId": UUID,
        "userId": UUID,
        "event_type": "page_viewed",
        "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {},
    } | changes


class TelemetryRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(load_settings({}))

    def post(self, body):
        return request(self.app, "POST", "/telemetry/events", json_body=body)

    def test_answers_how_many_events_arrived_without_a_token(self) -> None:
        response = self.post({"events": [event(), event(event_type="list_filtered")]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"received": 2})

    def test_logs_the_count_and_each_type_but_no_other_data(self) -> None:
        sent = [event(), event(event_type="form_started", properties={"form": "dato-interno"})]
        with self.assertLogs("nexova.telemetry", level="INFO") as logs:
            self.post({"events": sent})
        self.assertEqual(
            [r.getMessage() for r in logs.records], ["Eventos recibidos: 2 (page_viewed, form_started)"]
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

    def test_an_empty_batch_is_valid(self) -> None:
        self.assertEqual(self.post({"events": []}).json(), {"received": 0})

    def test_session_user_and_request_can_be_null(self) -> None:
        response = self.post({"events": [event(sessionId=None, userId=None, requestId=None)]})
        self.assertEqual(response.status_code, 200)

    def test_every_field_of_the_envelope_is_required(self) -> None:
        for field in event():
            incomplete = event()
            del incomplete[field]
            with self.subTest(field=field):
                self.assertEqual(self.post({"events": [incomplete]}).status_code, 422)

    def test_rejects_what_breaks_the_contract(self) -> None:
        cases = {
            "tipo fuera del plan": event(event_type="click"),
            "uuid en mayúsculas": event(eventId=UUID.upper()),
            "email como userId": event(userId="ana@nexova.es"),
            "sin milisegundos": event(timestamp="2026-12-24T09:30:00Z"),
            "fecha imposible": event(timestamp="2026-02-31T09:30:00.000Z"),
            "otra versión": event(schemaVersion="2.0.0"),
            "properties no es un objeto": event(properties=[]),
            "campo de más": event(email="ana@nexova.es"),
        }
        for name, bad in cases.items():
            with self.subTest(name):
                self.assertEqual(self.post({"events": [event(), bad]}).status_code, 422)

    def test_limits_the_batch_size(self) -> None:
        full = [event()] * MAX_EVENTS_PER_BATCH
        self.assertEqual(self.post({"events": full}).status_code, 200)
        self.assertEqual(self.post({"events": [*full, event()]}).status_code, 422)


class ContractTests(unittest.TestCase):
    """El modelo y `event-schemas.json` dicen lo mismo: si uno cambia, esto falla."""

    def setUp(self) -> None:
        self.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_same_event_types(self) -> None:
        self.assertEqual([e.value for e in EventType], self.schema["properties"]["event_type"]["enum"])

    def test_same_envelope(self) -> None:
        self.assertEqual(list(TelemetryEvent.model_fields), self.schema["required"])


if __name__ == "__main__":
    unittest.main()
