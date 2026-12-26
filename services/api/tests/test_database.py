"""Pruebas de la conexión SQL: el driver y la sesión por petición."""

from __future__ import annotations

import unittest

from app.database import _with_psycopg2, build_engine


class DriverTests(unittest.TestCase):
    def test_supabase_urls_use_psycopg2(self):
        # SQLAlchemy 2.1 elegiría psycopg 3, que no está instalado.
        cases = {
            "postgresql://u:p@h:6543/postgres": "postgresql+psycopg2://u:p@h:6543/postgres",
            "postgres://u:p@h:6543/postgres": "postgresql+psycopg2://u:p@h:6543/postgres",
            "postgresql+psycopg2://u:p@h/db": "postgresql+psycopg2://u:p@h/db",
        }
        for url, expected in cases.items():
            with self.subTest(url=url):
                self.assertEqual(_with_psycopg2(url), expected)

    def test_engine_is_built_without_connecting(self):
        # Crear el motor no abre ninguna conexión: el host no existe y no falla.
        engine = build_engine("postgresql://u:p@host-que-no-existe.invalid:6543/postgres")
        self.assertEqual(engine.dialect.driver, "psycopg2")
        engine.dispose()

    def test_a_failed_query_does_not_log_its_values(self) -> None:
        engine = build_engine("postgresql://u:p@host-que-no-existe.invalid:6543/postgres")
        self.assertTrue(engine.hide_parameters)


if __name__ == "__main__":
    unittest.main()
