"""Pruebas de la semilla del inventario: los mínimos del ticket y que se pueda repetir.

Se ejecutan desde services/api:
    uv run python -m unittest discover -s tests
"""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from sqlmodel import Session, select

from app import seed_inventory as command
from app.config import Settings
from app.domains.inventory import service
from app.domains.inventory.models import Asset, AssetEntry, AssetExit
from app.domains.inventory.seed import InvalidSeedError, seed_inventory
from app.domains.inventory.seed_data import ASSETS_SEED, ENTRIES_SEED, EXITS_SEED
from sql_db import sqlite_engine

AUTHOR = "6f1c2a9e-3b4d-4e5f-8a7b-9c0d1e2f3a4b"

# Lo que el evaluador verá en GET /inventory/products tras sembrar.
EXPECTED_STOCK = {
    "NXV-IT-001": 13,
    "NXV-IT-002": 6,
    "NXV-PER-001": 0,
    "NXV-PER-002": 9,
    "NXV-OFF-001": 25,
    "NXV-TRN-001": 0,
}


class SeedDataTests(unittest.TestCase):
    """Los mínimos de «Datos Semilla» del ticket."""

    def test_the_six_assets_of_the_ticket(self):
        self.assertEqual([a["sku"] for a in ASSETS_SEED], list(EXPECTED_STOCK))

    def test_entries_minimums(self):
        self.assertGreaterEqual(len(ENTRIES_SEED), 4)
        laptop = sorted(e["quantity"] for e in ENTRIES_SEED if e["sku"] == "NXV-IT-001")
        self.assertEqual(laptop, [5, 10])
        others = {e["sku"] for e in ENTRIES_SEED} - {"NXV-IT-001"}
        self.assertGreaterEqual(len(others), 2)

    def test_exits_minimums(self):
        self.assertGreaterEqual(len(EXITS_SEED), 3)
        self.assertTrue(any(x["exit_type"] == "allocation" and x["assigned_to"] for x in EXITS_SEED))
        self.assertTrue(any(x["exit_type"] == "consumption" and x["assigned_to"] is None for x in EXITS_SEED))


class SeedInventoryTests(unittest.TestCase):
    def setUp(self):
        self.engine = sqlite_engine()
        self.addCleanup(self.engine.dispose)
        self.db = Session(self.engine)
        self.addCleanup(self.db.close)

    def stock(self) -> dict[str, int]:
        return {a.sku: a.current_stock for a in service.list_assets(self.db)}

    def test_seeded_stock_is_entries_minus_exits(self):
        result = seed_inventory(self.db, AUTHOR)
        self.assertEqual((result.assets_inserted, result.entries_inserted, result.exits_inserted), (6, 5, 3))
        self.assertEqual(self.stock(), EXPECTED_STOCK)
        authors = {o.user_uuid for o in self.db.exec(select(AssetEntry)).all() + self.db.exec(select(AssetExit)).all()}
        self.assertEqual(authors, {AUTHOR})

    def test_running_it_twice_changes_nothing(self):
        seed_inventory(self.db, AUTHOR)
        again = seed_inventory(self.db, AUTHOR)
        self.assertEqual((again.assets_inserted, again.assets_skipped), (0, 6))
        self.assertEqual((again.entries_inserted, again.exits_inserted), (0, 0))
        self.assertEqual(self.stock(), EXPECTED_STOCK)

    def test_orders_of_an_existing_asset_are_not_repeated(self):
        self.db.add(Asset(**ASSETS_SEED[0]))
        self.db.commit()
        result = seed_inventory(self.db, AUTHOR)
        self.assertEqual(result.assets_inserted, 5)
        # Las dos entradas y la salida del NXV-IT-001 no entran: ya existía.
        self.assertEqual((result.entries_inserted, result.exits_inserted), (3, 2))
        self.assertEqual(self.stock()["NXV-IT-001"], 0)

    def test_a_seed_that_would_go_negative_writes_nothing(self):
        too_much = [{**EXITS_SEED[0], "quantity": 99}]
        with self.assertRaises(InvalidSeedError):
            seed_inventory(self.db, AUTHOR, exits=too_much)
        self.assertEqual(self.db.exec(select(Asset)).all(), [])


class SeedCommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        self.settings = Settings(
            cors_origins=["http://localhost:3000"],
            max_upload_mb=10,
            users_db_path=directory / "users.json",
            database_url="postgresql://u:p@host-que-no-existe.invalid:6543/postgres",
        )

    def run_main(self, *argv):
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        code = 0
        with (
            redirect_stdout(out),
            redirect_stderr(err),
            mock.patch("sys.argv", ["seed-inventory", *argv]),
            mock.patch.object(command, "load_settings", return_value=self.settings),
        ):
            try:
                command.main()
            except SystemExit as exit_:
                code = exit_.code
        err.flush()
        return code, err.buffer.getvalue().decode("utf-8")

    def test_an_unknown_email_exits_with_1_before_touching_supabase(self):
        code, err = self.run_main("nadie@nexova.es")
        self.assertEqual(code, 1)
        self.assertIn("No hay ninguna cuenta con el email nadie@nexova.es", err)
        self.assertNotIn("Traceback", err)

    def test_without_database_url_exits_with_1(self):
        self.settings = Settings(cors_origins=["http://localhost:3000"], max_upload_mb=10)
        code, err = self.run_main("ana@nexova.es")
        self.assertEqual(code, 1)
        self.assertIn("NEXOVA_API_DATABASE_URL", err)


if __name__ == "__main__":
    unittest.main()
