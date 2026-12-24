"""Pruebas HTTP del inventario: las 6 rutas de `/inventory` y las reglas del ticket NXV-0201.

La petición recorre la app entera (candado, validación, sesión por petición,
service y response_model) contra SQLite en memoria. Se ejecutan desde
services/api:
    uv run python -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pydantic import SecretStr
from sqlalchemy import event

from app.config import Settings
from app.domains.auth.security import create_access_token
from app.domains.profiles.database import ProfileRepository
from app.domains.users import service as users_service
from app.domains.users.database import UserRepository
from app.domains.users.schemas import UserCreate
from app.main import create_app
from http_client import request
from sql_db import sqlite_engine

SECRET = SecretStr("s" * 40)

LAPTOP_VLC = {"name": 'Portátil 14" Business', "sku": "NXV-IT-001", "category": "hardware", "office": "Valencia"}
PAPER_VLC = {"name": "Resma de papel A4", "sku": "NXV-OFF-001", "category": "office_supplies", "office": "Valencia"}
HUB_MIA = {"name": "Hub USB-C", "sku": "NXV-PER-002", "category": "peripherals", "office": "Miami"}

ROUTES = [
    ("GET", "/inventory/products", None),
    ("POST", "/inventory/products", LAPTOP_VLC),
    ("GET", "/inventory/products/1", None),
    ("POST", "/inventory/orders/inbound", {"asset_id": 1, "quantity": 1, "supplier": "X", "office": "Valencia"}),
    ("POST", "/inventory/orders/outbound",
     {"asset_id": 1, "quantity": 1, "exit_type": "consumption", "office": "Valencia"}),
    ("GET", "/inventory/orders", None),
]


class InventoryRoutesTestCase(unittest.TestCase):
    """Una app con la base de inventario vacía y una cuenta `user` (Ana)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        self.users = UserRepository(directory / "users.json")
        self.addCleanup(self.users.close)
        self.profiles = ProfileRepository(directory / "profiles.json")
        self.addCleanup(self.profiles.close)
        self.engine = sqlite_engine()
        self.addCleanup(self.engine.dispose)

        settings = Settings(cors_origins=["http://localhost:3000"], max_upload_mb=10, jwt_secret_key=SECRET)
        self.app = create_app(settings)
        # Las dos bases de datos: TinyDB para la cuenta, SQL para el inventario.
        self.app.state.users = self.users
        self.app.state.profiles = self.profiles
        self.app.state.db_engine = self.engine

        self.ana, _ = users_service.create_user(
            self.users, self.profiles, UserCreate(email="ana@nexova.es", password="contraseña-segura")
        )
        self.token = create_access_token(self.ana.id, SECRET, 30)

    def call(self, method, path, body=None):
        return request(self.app, method, path, json_body=body, token=self.token)

    def create(self, asset) -> int:
        response = self.call("POST", "/inventory/products", asset)
        self.assertEqual(response.status_code, 201, response.body)
        return response.json()["id"]

    def inbound(self, asset_id, quantity, office="Valencia", supplier="TechDistrib Valencia S.L."):
        return self.call("POST", "/inventory/orders/inbound",
                         {"asset_id": asset_id, "quantity": quantity, "supplier": supplier, "office": office})

    def outbound(self, asset_id, quantity, exit_type="consumption", assigned_to=None, office="Valencia"):
        body = {"asset_id": asset_id, "quantity": quantity, "exit_type": exit_type, "office": office}
        if assigned_to is not None:
            body["assigned_to"] = assigned_to
        return self.call("POST", "/inventory/orders/outbound", body)

    def stock(self, asset_id) -> int:
        return self.call("GET", f"/inventory/products/{asset_id}").json()["current_stock"]


class WithoutTokenTests(InventoryRoutesTestCase):
    def test_every_route_answers_401_and_writes_nothing(self):
        for method, path, body in ROUTES:
            with self.subTest(route=f"{method} {path}"):
                response = request(self.app, method, path, json_body=body)
                self.assertEqual(response.status_code, 401)
        self.assertEqual(self.call("GET", "/inventory/products").json(), [])


class AssetTests(InventoryRoutesTestCase):
    def test_a_new_asset_starts_with_zero_stock(self):
        response = self.call("POST", "/inventory/products", LAPTOP_VLC)
        self.assertEqual(response.status_code, 201)
        body = response.json()
        defaults = {"product_category": None, "programme_id": None, "min_stock": 6}
        self.assertEqual(body, {**LAPTOP_VLC, **defaults, "id": body["id"], "current_stock": 0})
        self.assertEqual(response.headers["location"], f"/inventory/products/{body['id']}")

    def test_stock_cannot_be_set_directly(self):
        response = self.call("POST", "/inventory/products", {**LAPTOP_VLC, "current_stock": 50})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.call("GET", "/inventory/products").json(), [])

    def test_no_route_can_change_an_asset(self):
        # Ni PUT ni PATCH: el stock solo cambia registrando órdenes.
        asset_id = self.create(LAPTOP_VLC)
        for method in ("PUT", "PATCH"):
            with self.subTest(method=method):
                response = self.call(method, f"/inventory/products/{asset_id}", {"current_stock": 50})
                self.assertEqual(response.status_code, 405)

    def test_duplicate_sku_is_409(self):
        self.create(LAPTOP_VLC)
        response = self.call("POST", "/inventory/products", {**LAPTOP_VLC, "name": "Otro"})
        self.assertEqual(response.status_code, 409)
        self.assertIn("NXV-IT-001", response.json()["detail"])

    def test_values_outside_the_ticket_are_422(self):
        for field, value in [("category", "furniture"), ("office", "Madrid"), ("name", "   ")]:
            with self.subTest(field=field):
                response = self.call("POST", "/inventory/products", {**LAPTOP_VLC, field: value})
                self.assertEqual(response.status_code, 422)

    def test_get_one_and_404(self):
        asset_id = self.create(LAPTOP_VLC)
        self.assertEqual(self.call("GET", f"/inventory/products/{asset_id}").json()["sku"], "NXV-IT-001")
        response = self.call("GET", "/inventory/products/999")
        self.assertEqual(response.status_code, 404)

    def test_list_can_be_filtered_by_office(self):
        self.create(LAPTOP_VLC)
        self.create(HUB_MIA)
        miami = self.call("GET", "/inventory/products?office=Miami").json()
        self.assertEqual([a["sku"] for a in miami], ["NXV-PER-002"])
        self.assertEqual(self.call("GET", "/inventory/products?office=Madrid").status_code, 422)


class StockTests(InventoryRoutesTestCase):
    def test_stock_is_entries_minus_exits(self):
        laptop = self.create(LAPTOP_VLC)
        paper = self.create(PAPER_VLC)
        self.inbound(laptop, 10)
        self.inbound(laptop, 5)
        self.inbound(paper, 20)
        self.outbound(laptop, 3, "allocation", "Lucía Ferrer")
        self.outbound(paper, 4)
        self.outbound(paper, 1)
        stocks = {a["sku"]: a["current_stock"] for a in self.call("GET", "/inventory/products").json()}
        # 2 entradas y 1 salida del portátil: un JOIN directo de las tres
        # tablas contaría las entradas dos veces por cada salida.
        self.assertEqual(stocks, {"NXV-IT-001": 12, "NXV-OFF-001": 15})

    def test_entry_records_who_registered_it(self):
        laptop = self.create(LAPTOP_VLC)
        response = self.inbound(laptop, 10)
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["user_uuid"], str(self.ana.id))
        self.assertEqual(body["asset_sku"], "NXV-IT-001")
        self.assertNotIn("asset", body)
        self.assertIsNotNone(body["created_at"])
        self.assertEqual(self.stock(laptop), 10)

    def test_the_author_cannot_be_sent_in_the_body(self):
        laptop = self.create(LAPTOP_VLC)
        body = {"asset_id": laptop, "quantity": 1, "supplier": "X", "office": "Valencia", "user_uuid": "otra-persona"}
        self.assertEqual(self.call("POST", "/inventory/orders/inbound", body).status_code, 422)

    def test_orders_of_unknown_assets_are_404(self):
        self.assertEqual(self.inbound(999, 1).status_code, 404)
        self.assertEqual(self.outbound(999, 1).status_code, 404)

    def test_quantity_must_be_positive(self):
        laptop = self.create(LAPTOP_VLC)
        for quantity in (0, -5):
            with self.subTest(quantity=quantity):
                self.assertEqual(self.inbound(laptop, quantity).status_code, 422)
                self.assertEqual(self.outbound(laptop, quantity).status_code, 422)

    def test_an_order_in_another_office_is_400(self):
        # Decisión A: cada activo es de una oficina, y sus órdenes también.
        laptop = self.create(LAPTOP_VLC)
        response = self.inbound(laptop, 10, office="Miami")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Valencia", response.json()["detail"])
        self.assertEqual(self.stock(laptop), 0)


class OutboundRulesTests(InventoryRoutesTestCase):
    """Lo que el ticket dice que comprobará el evaluador."""

    def setUp(self):
        super().setUp()
        self.laptop = self.create(LAPTOP_VLC)
        self.inbound(self.laptop, 5)

    def test_more_than_the_stock_is_400_with_the_ticket_message(self):
        response = self.outbound(self.laptop, 6, "allocation", "Lucía Ferrer")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["detail"],
            "Insufficient stock for asset 'Portátil 14\" Business'. Available: 5, requested: 6.",
        )
        # Rechazada antes de escribir: ni stock negativo ni salida registrada.
        self.assertEqual(self.stock(self.laptop), 5)
        self.assertEqual(self.call("GET", "/inventory/orders").json()["exits"], [])

    def test_exactly_the_stock_is_allowed(self):
        self.assertEqual(self.outbound(self.laptop, 5).status_code, 201)
        self.assertEqual(self.stock(self.laptop), 0)
        self.assertEqual(self.outbound(self.laptop, 1).status_code, 400)

    def test_allocation_without_assigned_to_is_422(self):
        response = self.outbound(self.laptop, 1, "allocation")
        self.assertEqual(response.status_code, 422)
        self.assertIn("assigned_to", str(response.json()["detail"]))

    def test_consumption_with_assigned_to_is_422(self):
        response = self.outbound(self.laptop, 1, "consumption", "Lucía Ferrer")
        self.assertEqual(response.status_code, 422)

    def test_allocation_records_the_employee_and_the_author(self):
        response = self.outbound(self.laptop, 2, "allocation", "Lucía Ferrer")
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["assigned_to"], "Lucía Ferrer")
        self.assertEqual(body["user_uuid"], str(self.ana.id))
        self.assertEqual(self.stock(self.laptop), 3)


class CostVarianceTests(InventoryRoutesTestCase):
    """`cost_variance`: lo que el backoffice convierte en `kit_cost_variance_detected`."""

    def setUp(self):
        super().setUp()
        self.laptop = self.create(LAPTOP_VLC)

    def buy(self, unit_cost, supplier="TechDistrib", asset_id=None):
        response = self.call("POST", "/inventory/orders/inbound", {
            "asset_id": asset_id or self.laptop, "quantity": 1, "supplier": supplier,
            "office": "Valencia", "unit_cost": unit_cost,
        })
        self.assertEqual(response.status_code, 201)
        return response.json()

    def test_the_first_purchase_has_nothing_to_compare_with(self):
        body = self.buy(100)
        self.assertEqual(body["unit_cost"], 100)
        self.assertIsNone(body["cost_variance"])

    def test_compares_with_the_mean_of_previous_purchases(self):
        self.buy(100)
        self.buy(110)
        self.assertEqual(
            self.buy(126)["cost_variance"],
            {"baseline_unit_cost": 105, "variance_pct": 20, "threshold_pct": 10, "baseline_orders": 2},
        )

    def test_a_cheaper_purchase_is_negative(self):
        self.buy(100)
        self.assertEqual(self.buy(80)["cost_variance"]["variance_pct"], -20)

    def test_exactly_the_threshold_does_not_count(self):
        self.buy(100)
        self.assertIsNone(self.buy(110)["cost_variance"])

    def test_the_supplier_ignores_case_and_spaces(self):
        self.buy(100, "Tech  Distrib")
        self.assertIsNotNone(self.buy(150, "tech distrib")["cost_variance"])

    def test_other_suppliers_and_assets_do_not_count(self):
        self.buy(100, "Otro proveedor")
        mouse = self.create({**LAPTOP_VLC, "sku": "NXV-PER-001"})
        self.buy(10, asset_id=mouse)
        self.assertIsNone(self.buy(500)["cost_variance"])

    def test_purchases_without_cost_do_not_count(self):
        self.inbound(self.laptop, 1, supplier="TechDistrib")
        self.assertIsNone(self.buy(500)["cost_variance"])

    def test_an_invalid_cost_is_422(self):
        for unit_cost in (0, -1, 1.234, "caro"):
            with self.subTest(unit_cost=unit_cost):
                response = self.call("POST", "/inventory/orders/inbound", {
                    "asset_id": self.laptop, "quantity": 1, "supplier": "X",
                    "office": "Valencia", "unit_cost": unit_cost,
                })
                self.assertEqual(response.status_code, 422)


class StockAlertTests(InventoryRoutesTestCase):
    """`stock_alert`: lo que el backoffice convierte en `stock_threshold_triggered`."""

    def test_only_the_exit_that_crosses_the_minimum_alerts(self):
        laptop = self.create({**LAPTOP_VLC, "min_stock": 3})
        self.inbound(laptop, 5)
        # 5 → 3 no baja del mínimo; 3 → 2 lo cruza; 2 → 1 ya estaba por debajo.
        alerts = [self.outbound(laptop, units).json()["stock_alert"] for units in (2, 1, 1)]
        self.assertEqual(alerts, [None, {"stock_after": 2, "min_stock": 3}, None])


class OrdersListTests(InventoryRoutesTestCase):
    def test_lists_entries_and_exits_with_asset_data_newest_first(self):
        laptop = self.create(LAPTOP_VLC)
        hub = self.create(HUB_MIA)
        self.inbound(laptop, 10)
        self.inbound(hub, 4, office="Miami", supplier="Office Depot Miami")
        self.outbound(laptop, 1, "allocation", "Lucía Ferrer")
        orders = self.call("GET", "/inventory/orders").json()
        self.assertEqual([e["asset_sku"] for e in orders["entries"]], ["NXV-PER-002", "NXV-IT-001"])
        self.assertEqual(orders["exits"][0]["asset_name"], 'Portátil 14" Business')
        # El activo va en plano: ni objeto anidado ni datos repetidos.
        common = {"id", "asset_id", "asset_name", "asset_sku", "quantity", "office", "created_at", "user_uuid"}
        self.assertEqual(set(orders["entries"][0]), common | {"supplier"})
        self.assertEqual(set(orders["exits"][0]), common | {"exit_type", "assigned_to"})
        self.assertEqual({o["user_uuid"] for o in orders["entries"] + orders["exits"]}, {str(self.ana.id)})

        miami = self.call("GET", "/inventory/orders?office=Miami").json()
        self.assertEqual((len(miami["entries"]), len(miami["exits"])), (1, 0))


class QueryCountTests(InventoryRoutesTestCase):
    """Sin N+1: el número de consultas no crece con el número de activos u órdenes."""

    def count_queries(self, path) -> int:
        statements = []

        def record(conn, cursor, statement, *args):
            statements.append(statement)

        event.listen(self.engine, "before_cursor_execute", record)
        try:
            self.assertEqual(self.call("GET", path).status_code, 200)
        finally:
            event.remove(self.engine, "before_cursor_execute", record)
        return len(statements)

    def test_lists_cost_the_same_with_1_or_10_assets(self):
        first = self.create(LAPTOP_VLC)
        self.inbound(first, 3)
        self.outbound(first, 1)
        with_one = {p: self.count_queries(p) for p in ("/inventory/products", "/inventory/orders")}
        for n in range(2, 11):
            asset_id = self.create({**PAPER_VLC, "sku": f"NXV-OFF-{n:03}"})
            self.inbound(asset_id, 3)
            self.outbound(asset_id, 1)
        with_ten = {p: self.count_queries(p) for p in ("/inventory/products", "/inventory/orders")}
        self.assertEqual(with_one, with_ten)
        self.assertEqual(with_ten["/inventory/products"], 1)
        self.assertEqual(with_ten["/inventory/orders"], 2)


if __name__ == "__main__":
    unittest.main()
