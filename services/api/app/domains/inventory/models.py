"""Las tablas del inventario en Supabase, declaradas con SQLModel.

Cada clase con `table=True` es una tabla de Postgres; cada atributo, una
columna. `SQLModel.metadata.create_all(engine)`, en el arranque de la API,
las crea si no existen. Los nombres son los del ticket NXV-0201
(`docs/contexts/05-backend-development.es.md`), literales.

| Clase | Tabla | Qué es una fila |
| --- | --- | --- |
| `Asset` | `asset` | Un equipo o material de una oficina: «Portátil 14" Business» de Valencia |
| `AssetEntry` | `asset_entry` | Una compra o entrega de proveedor recibida |
| `AssetExit` | `asset_exit` | Una asignación a un empleado o un consumo |

**El stock no es una columna.** `Asset` no tiene `current_stock`: se calcula
cada vez como entradas menos salidas (ver `service.py`). Si fuera una
columna, alguien podría cambiarla sin registrar una orden, que es justo lo
que el ticket prohíbe.

**No hay tabla de usuarios.** `user_uuid` es el `id` de la cuenta en TinyDB,
guardado como texto. No es una clave foránea: TinyDB está en otra base de
datos, y Postgres no puede comprobar lo que no tiene.

Estos modelos **nunca salen por la API**: las rutas responden con los
schemas de `schemas.py`. Así, añadir una columna interna aquí no la publica.

Aquí no va `from __future__ import annotations`, a diferencia del resto de
la API: SQLModel necesita ver los tipos de verdad para entender las
relaciones (`Relationship`), y esa línea los convierte en texto.
"""

from datetime import UTC, datetime
from decimal import Decimal

from sqlmodel import CheckConstraint, DateTime, Field, Numeric, Relationship, SQLModel

# Valores permitidos, literales del ticket. Se repiten en `schemas.py`, que
# es donde se validan las peticiones; aquí sirven para que Postgres también
# los compruebe (CheckConstraint), por si alguien escribe en la tabla sin
# pasar por la API.
CATEGORIES = ("hardware", "peripherals", "office_supplies", "training_materials")
OFFICES = ("Valencia", "Miami")
EXIT_TYPES = ("allocation", "consumption")
# Los tres tipos de material del BRIEFING de telemetría (CONTEXT.md). No
# sustituyen a CATEGORIES: aquella clasifica el activo, esta agrupa las métricas.
PRODUCT_CATEGORIES = ("training_kit", "certification", "onboarding_equipment")
# Equivale al «stock bajo» que enseña el backoffice: de 1 a 5 unidades.
DEFAULT_MIN_STOCK = 6


def _in(column: str, values: tuple[str, ...]) -> str:
    """Condición SQL «la columna vale uno de estos»: `office IN ('Valencia', 'Miami')`."""
    listed = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({listed})"


def _now_utc() -> datetime:
    # Con zona horaria: Valencia y Miami registran órdenes, y una hora sin
    # zona no dice de cuál de las dos es.
    return datetime.now(UTC)


class Asset(SQLModel, table=True):
    """Un activo: un equipo o material concreto de una oficina."""

    __tablename__ = "asset"
    __table_args__ = (
        CheckConstraint(_in("category", CATEGORIES), name="asset_category_valid"),
        CheckConstraint(_in("office", OFFICES), name="asset_office_valid"),
        # Un CHECK con NULL no falla: el material de oficina la deja vacía.
        CheckConstraint(_in("product_category", PRODUCT_CATEGORIES), name="asset_product_category_valid"),
        CheckConstraint("min_stock >= 1", name="asset_min_stock_positive"),
    )

    # `None` hasta que se guarda: el número lo pone Postgres (autoincremental).
    id: int | None = Field(default=None, primary_key=True)
    name: str
    # Código único: dos activos con el mismo SKU serían el mismo activo.
    sku: str = Field(unique=True, index=True)
    category: str
    office: str
    # Los tres datos que piden las métricas (docs/telemetry/telemetry-plan.md,
    # R1 a R3). `create_all` no añade columnas a una tabla que ya existe: en
    # Supabase las crea `sql/001_telemetry_inventory_columns.sql`.
    product_category: str | None = None
    programme_id: str | None = None
    min_stock: int = Field(
        default=DEFAULT_MIN_STOCK, sa_column_kwargs={"server_default": str(DEFAULT_MIN_STOCK)}
    )

    # Relaciones: `asset.entries` y `asset.exits` dan sus órdenes. No son
    # columnas; las rellena SQLModel con una consulta cuando se piden.
    entries: list["AssetEntry"] = Relationship(back_populates="asset")
    exits: list["AssetExit"] = Relationship(back_populates="asset")


class AssetEntry(SQLModel, table=True):
    """Una entrada de activos: una compra o entrega de proveedor recibida."""

    __tablename__ = "asset_entry"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="asset_entry_quantity_positive"),
        CheckConstraint(_in("office", OFFICES), name="asset_entry_office_valid"),
        CheckConstraint("unit_cost > 0", name="asset_entry_unit_cost_positive"),
    )

    id: int | None = Field(default=None, primary_key=True)
    # La clave foránea: Postgres rechaza una entrada de un activo que no
    # existe, y no deja borrar un activo que tenga entradas (RESTRICT): su
    # historial es lo que explica el stock.
    asset_id: int = Field(foreign_key="asset.id", ondelete="RESTRICT", index=True)
    quantity: int
    supplier: str
    office: str
    # Costo por unidad en la moneda de la oficina: euros en Valencia, dólares
    # en Miami (R4). Nulo en las entradas anteriores a esta columna.
    unit_cost: Decimal | None = Field(default=None, sa_type=Numeric(10, 2))
    created_at: datetime = Field(default_factory=_now_utc, sa_type=DateTime(timezone=True))
    # UUID de la cuenta de TinyDB que registró la entrada. Sin clave foránea.
    user_uuid: str = Field(index=True)

    asset: Asset = Relationship(back_populates="entries")


class AssetExit(SQLModel, table=True):
    """Una salida de activos: una asignación a un empleado o un consumo."""

    __tablename__ = "asset_exit"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="asset_exit_quantity_positive"),
        CheckConstraint(_in("office", OFFICES), name="asset_exit_office_valid"),
        CheckConstraint(_in("exit_type", EXIT_TYPES), name="asset_exit_type_valid"),
        # Regla 3 del ticket: una asignación dice a quién; un consumo, no.
        CheckConstraint(
            "(exit_type = 'allocation' AND assigned_to IS NOT NULL)"
            " OR (exit_type = 'consumption' AND assigned_to IS NULL)",
            name="asset_exit_assigned_to_matches_type",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    asset_id: int = Field(foreign_key="asset.id", ondelete="RESTRICT", index=True)
    quantity: int
    exit_type: str
    # Nombre o ID del empleado si es una asignación; nulo si es un consumo.
    assigned_to: str | None = None
    office: str
    created_at: datetime = Field(default_factory=_now_utc, sa_type=DateTime(timezone=True))
    user_uuid: str = Field(index=True)

    asset: Asset = Relationship(back_populates="exits")
