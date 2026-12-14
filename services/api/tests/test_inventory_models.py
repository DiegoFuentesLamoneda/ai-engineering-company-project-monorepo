"""Pruebas de las tablas del inventario: lo que la base de datos rechaza sola.

Corren sobre SQLite en memoria, no sobre Supabase: son rápidas, no
necesitan red ni contraseña y no ensucian la base de datos de verdad. Las
reglas que se prueban (clave foránea, CHECK, UNIQUE) son SQL estándar y
Postgres las aplica igual.
"""

from __future__ import annotations

import unittest

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, StaticPool, create_engine, text

from app.domains.inventory.models import Asset, AssetEntry, AssetExit


def sqlite_engine():
    """Base de datos en memoria con las tablas del inventario creadas.

    StaticPool: una sola conexión para toda la prueba. Con SQLite en memoria,
    cada conexión nueva sería una base de datos vacía distinta.
    """
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.connect() as connection:
        # SQLite no comprueba las claves foráneas si no se le pide. Postgres, siempre.
        connection.execute(text("PRAGMA foreign_keys=ON"))
        connection.commit()
    SQLModel.metadata.create_all(engine)
    return engine


def laptop() -> Asset:
    return Asset(name='Portátil 14" Business', sku="NXV-IT-001", category="hardware", office="Valencia")


class InventoryTablesTests(unittest.TestCase):
    def setUp(self):
        self.engine = sqlite_engine()
        self.db = Session(self.engine)
        self.asset = laptop()
        self.db.add(self.asset)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def assert_rejected(self, row):
        self.db.add(row)
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    def test_the_three_tables_exist_without_a_stock_column(self):
        tables = SQLModel.metadata.tables
        self.assertTrue({"asset", "asset_entry", "asset_exit"} <= set(tables))
        # El stock se calcula, nunca se guarda: no puede haber columna que editar.
        self.assertNotIn("current_stock", tables["asset"].columns)

    def test_orders_point_to_the_asset_table(self):
        for table in ("asset_entry", "asset_exit"):
            with self.subTest(table=table):
                (fk,) = SQLModel.metadata.tables[table].foreign_keys
                self.assertEqual(fk.target_fullname, "asset.id")

    def test_the_database_assigns_ids_and_timestamps(self):
        entry = AssetEntry(
            asset_id=self.asset.id, quantity=10, supplier="TechDistrib Valencia S.L.",
            office="Valencia", user_uuid="uuid-de-tinydb",
        )
        self.db.add(entry)
        self.db.commit()
        self.assertIsNotNone(self.asset.id)
        self.assertIsNotNone(entry.id)
        self.assertIsNotNone(entry.created_at)
        self.assertEqual(self.asset.entries, [entry])

    def test_an_order_of_an_asset_that_does_not_exist_is_rejected(self):
        self.assert_rejected(
            AssetEntry(asset_id=999, quantity=1, supplier="X", office="Valencia", user_uuid="u")
        )

    def test_an_asset_with_orders_cannot_be_deleted(self):
        self.db.add(AssetEntry(asset_id=self.asset.id, quantity=1, supplier="X", office="Valencia", user_uuid="u"))
        self.db.commit()
        self.db.delete(self.asset)
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    def test_sku_is_unique(self):
        self.assert_rejected(laptop())

    def test_values_outside_the_ticket_are_rejected(self):
        cases = [
            Asset(name="X", sku="NXV-X-1", category="furniture", office="Valencia"),
            Asset(name="X", sku="NXV-X-2", category="hardware", office="Madrid"),
            AssetEntry(asset_id=self.asset.id, quantity=0, supplier="X", office="Valencia", user_uuid="u"),
            AssetExit(asset_id=self.asset.id, quantity=1, exit_type="loan", office="Valencia", user_uuid="u"),
        ]
        for row in cases:
            with self.subTest(row=row):
                self.assert_rejected(row)

    def test_assigned_to_must_match_the_exit_type(self):
        # Regla 3 del ticket: una asignación dice a quién; un consumo, no.
        cases = [
            AssetExit(asset_id=self.asset.id, quantity=1, exit_type="allocation", assigned_to=None,
                      office="Valencia", user_uuid="u"),
            AssetExit(asset_id=self.asset.id, quantity=1, exit_type="consumption", assigned_to="Ana Ruiz",
                      office="Valencia", user_uuid="u"),
        ]
        for row in cases:
            with self.subTest(exit_type=row.exit_type):
                self.assert_rejected(row)


if __name__ == "__main__":
    unittest.main()
