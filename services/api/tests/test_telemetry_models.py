"""La tabla `telemetry_events`: columnas, índices y tipos. No toca Supabase."""

from __future__ import annotations

import unittest
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateIndex, CreateTable
from sqlmodel import Session, select

from app.domains.telemetry.models import TelemetryEventRow
from sql_db import sqlite_engine

TABLE = TelemetryEventRow.__table__
EVENT_ID = UUID("0b9d1c52-7a1e-4c3f-8d20-000000000002")


def make_row(**changes) -> TelemetryEventRow:
    now = datetime(2026, 12, 24, 9, 30, tzinfo=UTC)
    values = {
        "event_id": EVENT_ID,
        "event_type": "page_viewed",
        "timestamp": now,
        "received_at": now,
        "service": "backoffice",
        "tags": {"page": "/inventory", "programme_id": None},
    }
    return TelemetryEventRow(**(values | changes))


class TableTests(unittest.TestCase):
    def test_has_the_eight_agreed_columns(self):
        self.assertEqual(
            [column.name for column in TABLE.columns],
            [
                "event_id",
                "event_type",
                "timestamp",
                "received_at",
                "service",
                "user_id",
                "session_id",
                "tags",
            ],
        )

    def test_only_user_and_session_may_be_null(self):
        nullable = {column.name for column in TABLE.columns if column.nullable}
        self.assertEqual(nullable, {"user_id", "session_id"})

    def test_postgres_gets_jsonb_and_dates_with_time_zone(self):
        ddl = str(CreateTable(TABLE).compile(dialect=postgresql.dialect()))
        self.assertIn("tags JSONB NOT NULL", ddl)
        self.assertIn("timestamp TIMESTAMP WITH TIME ZONE NOT NULL", ddl)

    def test_has_the_three_indexes_of_the_ticket(self):
        indexes = {
            index.name: str(CreateIndex(index).compile(dialect=postgresql.dialect()))
            for index in TABLE.indexes
        }
        self.assertEqual(
            set(indexes),
            {
                "ix_telemetry_events_timestamp",
                "ix_telemetry_events_event_type",
                "ix_telemetry_events_tags",
            },
        )
        self.assertIn("USING gin (tags)", indexes["ix_telemetry_events_tags"])


class RowTests(unittest.TestCase):
    def setUp(self):
        self.engine = sqlite_engine()
        self.addCleanup(self.engine.dispose)

    def test_tags_come_back_as_they_went_in(self):
        with Session(self.engine) as session:
            session.add(make_row())
            session.commit()
        with Session(self.engine) as session:
            row = session.exec(select(TelemetryEventRow)).one()
        self.assertEqual(row.tags, {"page": "/inventory", "programme_id": None})
        self.assertIsNone(row.user_id)

    def test_the_same_event_does_not_fit_twice(self):
        with Session(self.engine) as session:
            session.add(make_row())
            session.commit()
        with Session(self.engine) as session:
            session.add(make_row())
            with self.assertRaises(IntegrityError):
                session.commit()


if __name__ == "__main__":
    unittest.main()
