"""Pruebas de lo que sale por la API (docs/serialization-audit.md).

Vigilan la regla, no solo los endpoints de hoy: una ruta nueva sin
`response_model`, o que responda con el modelo que se guarda, falla aquí.
"""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from pydantic import SecretStr

from app.config import Settings
from app.domains.auth.dependencies import get_current_user
from app.domains.incidents.database import IncidentRepository
from app.domains.suppliers.database import SupplierRepository
from app.main import create_app
from http_client import request

API = Path(__file__).parents[1]
# Estos dos routers viven fuera de la API, pero se publican con ella.
ROUTERS = [
    *(API / "app" / "domains").glob("*/router.py"),
    API.parent / "reporting" / "router.py",
    API.parent / "task_queue" / "router.py",
]
METHODS = {"get", "post", "put", "patch", "delete"}

# Lo que se guarda: en TinyDB o en las tablas de Supabase. Nunca se publica.
STORAGE_MODELS = {
    "User", "Profile", "Incident", "Supplier", "ResetToken", "AuditEntry", "Asset", "AssetEntry", "AssetExit",
}
SECRET_FIELDS = {"hashed_password", "password_changed_at", "token_hash", "user_id"}


def route_decorators():
    """Cada `@router.get(...)` del código, con el nombre de su función."""
    for path in sorted(ROUTERS):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            for decorator in node.decorator_list:
                if (
                    isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Attribute)
                    and decorator.func.attr in METHODS
                ):
                    yield f"{path.parent.name}.{node.name}", decorator


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.openapi = create_app().openapi()
        cls.schemas = cls.openapi["components"]["schemas"]

    def operations(self):
        for path, methods in self.openapi["paths"].items():
            for method, operation in methods.items():
                yield f"{method.upper()} {path}", operation

    def response_schemas(self, operation) -> set[str]:
        """Los schemas a los que llega la respuesta 2xx, también los anidados."""
        found: set[str] = set()

        def walk(node):
            if isinstance(node, dict):
                ref = node.get("$ref")
                if ref and (name := ref.rsplit("/", 1)[-1]) not in found:
                    found.add(name)
                    walk(self.schemas[name])
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)

        walk({code: r for code, r in operation["responses"].items() if code.startswith("2")})
        return found

    def test_every_route_declares_its_response_model(self):
        # Se lee el código y no `route.response_model`: si falta, FastAPI lo
        # deduce de la anotación de la función y no se notaría.
        routes = list(route_decorators())
        self.assertEqual(len(routes), len(list(self.operations())))
        for name, decorator in routes:
            with self.subTest(route=name):
                self.assertIn("response_model", {k.arg for k in decorator.keywords})

    def test_no_route_answers_with_a_storage_model(self):
        for name, operation in self.operations():
            with self.subTest(route=name):
                self.assertEqual(self.response_schemas(operation) & STORAGE_MODELS, set())

    def test_no_response_has_secrets_or_internal_keys(self):
        for name, operation in self.operations():
            for schema in self.response_schemas(operation):
                with self.subTest(route=name, schema=schema):
                    fields = set(self.schemas[schema].get("properties", {}))
                    self.assertEqual(fields & SECRET_FIELDS, set())

    def test_routes_without_session_never_return_the_email(self):
        public = [(name, op) for name, op in self.operations() if "security" not in op]
        self.assertIn("POST /users", [name for name, _ in public])
        self.assertIn("POST /auth/forgot-password", [name for name, _ in public])
        for name, operation in public:
            for schema in self.response_schemas(operation):
                with self.subTest(route=name, schema=schema):
                    self.assertNotIn("email", self.schemas[schema].get("properties", {}))


class ListAndDetailTests(unittest.TestCase):
    """El listado trae menos campos que el detalle, comprobado en el JSON."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        self.app = create_app(
            Settings(cors_origins=["http://localhost:3000"], max_upload_mb=10, jwt_secret_key=SecretStr("s" * 40))
        )
        self.app.state.suppliers = SupplierRepository(directory / "suppliers.json")
        self.addCleanup(self.app.state.suppliers.close)
        self.app.state.incidents = IncidentRepository(directory / "incidents.json")
        self.addCleanup(self.app.state.incidents.close)
        # Aquí se prueba la forma de la respuesta; el candado tiene sus pruebas.
        self.app.dependency_overrides[get_current_user] = lambda: uuid4()

    def test_supplier_notes_only_in_the_detail(self):
        created = request(
            self.app, "POST", "/suppliers",
            json_body={
                "name": "InfoJobs", "country": "Spain", "categories": ["job_boards"], "monthly_rate": 450,
                "currency": "EUR", "status": "active", "notes": "Negociar en enero",
            },
        )
        self.assertEqual(created.status_code, 201, created.body)
        detail = created.json()
        self.assertEqual(detail["notes"], "Negociar en enero")
        path = f"/suppliers/{detail['id']}"
        self.assertEqual(request(self.app, "GET", path).json(), detail)
        [row] = request(self.app, "GET", "/suppliers").json()
        self.assertEqual(row, {k: v for k, v in detail.items() if k != "notes"})
        # Los PATCH y el borrado devuelven el detalle.
        for method, suffix, body in [
            ("PATCH", "/rate", {"monthly_rate": 500}), ("PATCH", "/status", {"status": "active"}), ("DELETE", "", None),
        ]:
            with self.subTest(route=f"{method} {suffix}"):
                response = request(self.app, method, path + suffix, json_body=body)
                self.assertEqual(set(response.json()), set(detail))

    def test_incident_updated_at_only_in_the_detail(self):
        created = request(
            self.app, "POST", "/api/incidents",
            json_body={
                "title": "VPN caída", "description": "Sin acceso", "category": "technical_failure",
                "origin": "internal", "branch": "remote",
            },
        )
        self.assertEqual(created.status_code, 201, created.body)
        detail = created.json()
        self.assertIn("updated_at", detail)
        [row] = request(self.app, "GET", "/api/incidents").json()
        self.assertEqual(row, {k: v for k, v in detail.items() if k != "updated_at"})


if __name__ == "__main__":
    unittest.main()
