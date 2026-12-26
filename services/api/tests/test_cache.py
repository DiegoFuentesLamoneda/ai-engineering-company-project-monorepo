"""Pruebas de la caché: caducidad, invalidación, carreras y las dos rutas que la usan.

Se ejecutan desde services/api:
    uv run python -m unittest discover -s tests
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

from sqlalchemy import event
from sqlmodel import Session

from app.cache import TTLCache
from app.domains.incidents import service as incidents_service
from app.domains.inventory import service as inventory_service
from app.domains.inventory.schemas import AssetEntryCreate, AssetExitCreate
from http_client import request
from test_incident_routes import VALID
from test_incident_routes import IncidentRoutesTestCase as IncidentsApp
from test_inventory_routes import HUB_MIA, LAPTOP_VLC
from test_inventory_routes import InventoryRoutesTestCase as InventoryApp


class TTLCacheTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.loads = 0
        self.cache = TTLCache(30, clock=lambda: self.now)

    def load(self):
        self.loads += 1
        return self.loads

    def test_keeps_the_value_until_the_ttl(self):
        self.assertEqual(self.cache.get_or_load("a", self.load), 1)
        self.now = 29.9
        self.assertEqual(self.cache.get_or_load("a", self.load), 1)
        self.now = 30
        self.assertEqual(self.cache.get_or_load("a", self.load), 2)

    def test_each_key_has_its_own_value(self):
        self.cache.get_or_load("a", self.load)
        self.assertEqual(self.cache.get_or_load("b", self.load), 2)
        self.assertEqual(self.cache.get_or_load("a", self.load), 1)

    def test_expired_keys_are_forgotten(self):
        for key in range(100):
            self.cache.get_or_load(key, self.load)
        self.now = 30
        self.cache.get_or_load("a", self.load)
        self.assertEqual(list(self.cache._entries), ["a"])

    def test_an_empty_value_is_also_cached(self):
        self.cache.get_or_load("a", list)
        self.assertEqual(self.cache.get_or_load("a", self.load), [])

    def test_errors_are_not_cached(self):
        def broken():
            raise RuntimeError

        with self.assertRaises(RuntimeError):
            self.cache.get_or_load("a", broken)
        self.assertEqual(self.cache.get_or_load("a", self.load), 1)

    def test_a_read_that_overlaps_a_write_is_not_kept(self):
        def slow_read():
            self.cache.invalidate()  # otra petición escribe mientras esta lee
            return "de antes de escribir"

        self.assertEqual(self.cache.get_or_load("a", slow_read), "de antes de escribir")
        self.assertEqual(self.cache.get_or_load("a", self.load), 1)

    def test_a_failed_write_also_invalidates(self):
        self.cache.get_or_load("a", self.load)
        with self.assertRaises(RuntimeError), self.cache.invalidated_after():
            raise RuntimeError
        self.assertEqual(self.cache.get_or_load("a", self.load), 2)


class SummaryCacheTests(IncidentsApp):
    PATH = "/api/incidents/summary"

    def setUp(self):
        super().setUp()
        self.patcher = patch.object(
            incidents_service, "summarize", side_effect=incidents_service.summarize
        )
        self.summarize = self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def summary(self):
        response = self.call("GET", self.PATH)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_the_second_read_does_not_recalculate(self):
        self.assertEqual(self.summary(), self.summary())
        self.assertEqual(self.summarize.call_count, 1)

    def test_a_new_incident_and_a_status_change_show_at_once(self):
        self.assertEqual(self.summary()["total"], 0)
        incident = self.call("POST", "/api/incidents", json_body=VALID).json()
        self.assertEqual(self.summary()["by_status"]["open"], 1)
        changed = self.call(
            "PATCH", f"/api/incidents/{incident['id']}/status", json_body={"status": "in_progress"}
        )
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(self.summary()["by_status"]["open"], 0)
        self.assertEqual(self.summary()["by_status"]["in_progress"], 1)

    def test_a_cached_summary_still_needs_a_token(self):
        self.summary()
        self.assertEqual(request(self.app, "GET", self.PATH).status_code, 401)


class AssetsCacheTests(InventoryApp):
    PATH = "/inventory/products"

    def setUp(self):
        super().setUp()
        self.laptop = self.create(LAPTOP_VLC)
        self.hub = self.create(HUB_MIA)
        self.queries = 0

        def count(*_args):
            self.queries += 1

        event.listen(self.engine, "before_cursor_execute", count)

    def stock(self, office=""):
        response = self.call("GET", self.PATH + office)
        self.assertEqual(response.status_code, 200)
        return {asset["id"]: asset["current_stock"] for asset in response.json()}

    def order(self, kind, quantity, **extra):
        body = {"asset_id": self.laptop, "quantity": quantity, "office": "Valencia", **extra}
        return self.call("POST", f"/inventory/orders/{kind}", body).status_code

    def enter_outside_the_api(self, quantity):
        """Una entrada que no pasa por las rutas, como la del panel de Supabase."""
        data = AssetEntryCreate(asset_id=self.laptop, quantity=quantity, supplier="X", office="Valencia")
        with Session(self.engine) as db:
            inventory_service.register_entry(db, data, user_uuid=str(self.ana.id))

    def test_a_cached_list_does_not_touch_the_database(self):
        self.stock()
        self.queries = 0
        self.stock()
        self.assertEqual(self.queries, 0)

    def test_each_office_has_its_own_entry(self):
        self.assertEqual(set(self.stock()), {self.laptop, self.hub})
        self.assertEqual(set(self.stock("?office=Valencia")), {self.laptop})
        self.assertEqual(set(self.stock("?office=Miami")), {self.hub})

    def test_every_write_shows_at_once_in_every_list(self):
        lists = ("", "?office=Valencia")
        for office in lists:
            self.assertEqual(self.stock(office)[self.laptop], 0)
        self.assertEqual(self.order("inbound", 5, supplier="X"), 201)
        for office in lists:
            self.assertEqual(self.stock(office)[self.laptop], 5)
        self.assertEqual(self.order("outbound", 2, exit_type="consumption"), 201)
        for office in lists:
            self.assertEqual(self.stock(office)[self.laptop], 3)
        new = self.create({**LAPTOP_VLC, "sku": "NXV-IT-099"})
        for office in lists:
            self.assertEqual(self.stock(office)[new], 0)

    def test_an_outside_change_is_not_seen_in_the_list_but_is_in_the_asset(self):
        self.stock()
        self.enter_outside_the_api(5)
        self.assertEqual(self.stock()[self.laptop], 0)
        asset = self.call("GET", f"{self.PATH}/{self.laptop}").json()
        self.assertEqual(asset["current_stock"], 5)

    def test_an_exit_checks_the_real_stock_and_refreshes_the_list(self):
        self.assertEqual(self.order("inbound", 5, supplier="X"), 201)
        self.assertEqual(self.stock()[self.laptop], 5)
        outside = AssetExitCreate(
            asset_id=self.laptop, quantity=4, exit_type="consumption", office="Valencia"
        )
        with Session(self.engine) as db:
            inventory_service.register_exit(db, outside, user_uuid=str(self.ana.id))

        self.assertEqual(self.stock()[self.laptop], 5)  # la lista aún no lo sabe
        self.assertEqual(self.order("outbound", 2, exit_type="consumption"), 400)  # queda 1
        self.assertEqual(self.stock()[self.laptop], 1)

    def test_a_cached_list_still_needs_a_token(self):
        self.stock()
        self.assertEqual(request(self.app, "GET", self.PATH).status_code, 401)


if __name__ == "__main__":
    unittest.main()
