"""Reglas del inventario (ticket NXV-0201). No importa fastapi.

Recibe la sesión de Supabase y devuelve schemas, nunca filas de la base de
datos: así ninguna ruta puede responder con un objeto de SQLModel.

**El stock se calcula, nunca se guarda.** Para cada activo:

    current_stock = SUMA(AssetEntry.quantity) − SUMA(AssetExit.quantity)

Y se calcula **en la base de datos, con una sola consulta para todos los
activos**. La alternativa ingenua (traer los activos y, en un bucle, pedir las
órdenes de cada uno) hace 1 consulta más por activo: el problema N+1. Con 6
activos no se nota; con 6.000, la lista tarda segundos. Ver `_STOCK_QUERY`.
"""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from .exceptions import AssetNotFoundError, DuplicateSkuError, InsufficientStockError, OfficeMismatchError
from .models import Asset, AssetEntry, AssetExit
from .schemas import (
    AssetCreate,
    AssetEntryCreate,
    AssetEntryRead,
    AssetExitCreate,
    AssetExitRead,
    AssetRead,
    InventoryOrders,
    Office,
)

# --- El cálculo del stock ------------------------------------------------------
#
# Primero se suma cada tabla por separado, agrupando por activo:
#
#     asset_id | total            asset_id | total
#     ---------+------             ---------+------
#            1 |    15                    1 |     3
#            3 |    20
#
# Y luego se pegan a la tabla de activos con LEFT JOIN, que conserva los
# activos sin órdenes (su total sale NULL, y COALESCE lo convierte en 0).
#
# ¿Por qué no un JOIN directo de las tres tablas? Porque multiplica filas:
# un activo con 2 entradas y 3 salidas daría 2 × 3 = 6 filas, y la suma de
# las entradas saldría triplicada. Sumar antes de juntar lo evita.

_entry_totals = (
    select(AssetEntry.asset_id, func.sum(AssetEntry.quantity).label("total"))
    .group_by(AssetEntry.asset_id)
    .subquery()
)
_exit_totals = (
    select(AssetExit.asset_id, func.sum(AssetExit.quantity).label("total"))
    .group_by(AssetExit.asset_id)
    .subquery()
)
_current_stock = (
    func.coalesce(_entry_totals.c.total, 0) - func.coalesce(_exit_totals.c.total, 0)
).label("current_stock")

# Cada fila: (Asset, current_stock). Una sola ida a Supabase.
_STOCK_QUERY = (
    select(Asset, _current_stock)
    .outerjoin(_entry_totals, _entry_totals.c.asset_id == Asset.id)
    .outerjoin(_exit_totals, _exit_totals.c.asset_id == Asset.id)
    .order_by(Asset.id)
)


def _asset_read(asset: Asset, current_stock: int) -> AssetRead:
    return AssetRead(**asset.model_dump(), current_stock=current_stock)


# --- Activos -------------------------------------------------------------------


def list_assets(db: Session, office: Office | None = None) -> list[AssetRead]:
    query = _STOCK_QUERY if office is None else _STOCK_QUERY.where(Asset.office == office)
    return [_asset_read(asset, stock) for asset, stock in db.exec(query)]


def get_asset(db: Session, asset_id: int) -> AssetRead:
    row = db.exec(_STOCK_QUERY.where(Asset.id == asset_id)).first()
    if row is None:
        raise AssetNotFoundError(asset_id)
    asset, stock = row
    return _asset_read(asset, stock)


def create_asset(db: Session, data: AssetCreate) -> AssetRead:
    """Alta de un activo. Empieza con stock cero: solo una entrada lo sube."""
    if db.exec(select(Asset.id).where(Asset.sku == data.sku)).first() is not None:
        raise DuplicateSkuError(data.sku)
    asset = Asset(**data.model_dump(mode="json"))
    db.add(asset)
    try:
        db.commit()
    except IntegrityError as error:
        # Dos altas del mismo SKU a la vez pasan las dos la comprobación de
        # arriba; el índice único de Postgres solo deja guardar una.
        db.rollback()
        raise DuplicateSkuError(data.sku) from error
    db.refresh(asset)
    return _asset_read(asset, 0)


# --- Órdenes -------------------------------------------------------------------


def _asset_for_order(db: Session, asset_id: int, office: Office, *, lock: bool = False) -> Asset:
    """El activo de una orden, comprobando que la orden es de su oficina.

    `lock=True` bloquea la fila del activo hasta el `commit` (SELECT … FOR
    UPDATE): si llegan dos salidas del mismo activo a la vez, la segunda
    espera a que la primera termine y ve ya su stock descontado. Sin el
    bloqueo, las dos podrían ver 5 unidades, sacar 5 cada una y dejar el
    stock en −5.
    """
    query = select(Asset).where(Asset.id == asset_id)
    if lock:
        query = query.with_for_update()
    asset = db.exec(query).first()
    if asset is None:
        raise AssetNotFoundError(asset_id)
    if asset.office != office:
        raise OfficeMismatchError(asset.sku, asset.office, office)
    return asset


def _stock_of(db: Session, asset_id: int) -> int:
    entries = db.exec(
        select(func.coalesce(func.sum(AssetEntry.quantity), 0)).where(AssetEntry.asset_id == asset_id)
    ).one()
    exits = db.exec(
        select(func.coalesce(func.sum(AssetExit.quantity), 0)).where(AssetExit.asset_id == asset_id)
    ).one()
    return entries - exits


def register_entry(db: Session, data: AssetEntryCreate, user_uuid: str) -> AssetEntryRead:
    """Registra una entrada. `user_uuid` es el de la cuenta del token (TinyDB)."""
    asset = _asset_for_order(db, data.asset_id, data.office)
    entry = AssetEntry(**data.model_dump(mode="json"), user_uuid=user_uuid)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    db.refresh(asset)
    return AssetEntryRead(**entry.model_dump(), asset_name=asset.name, asset_sku=asset.sku)


def register_exit(db: Session, data: AssetExitCreate, user_uuid: str) -> AssetExitRead:
    """Registra una salida si hay stock. Si no, la rechaza **antes de escribir**."""
    asset = _asset_for_order(db, data.asset_id, data.office, lock=True)
    available = _stock_of(db, asset.id)
    if data.quantity > available:
        # Nada se ha escrito todavía. Al salir, la sesión se cierra sin
        # commit y se libera el bloqueo.
        raise InsufficientStockError(asset.name, available, data.quantity)
    exit_ = AssetExit(**data.model_dump(mode="json"), user_uuid=user_uuid)
    db.add(exit_)
    db.commit()
    db.refresh(exit_)
    db.refresh(asset)
    return AssetExitRead(**exit_.model_dump(), asset_name=asset.name, asset_sku=asset.sku)


def list_orders(db: Session, office: Office | None = None) -> InventoryOrders:
    """Todas las entradas y salidas con el nombre y el SKU de su activo.

    Dos consultas en total, una por tabla, cada una con JOIN al activo: el
    activo llega en la misma fila que la orden. Si se leyera `entry.asset` en
    un bucle, SQLModel haría una consulta por orden (otra vez N+1).
    """
    entries = select(AssetEntry, Asset.name, Asset.sku).join(Asset, col(AssetEntry.asset_id) == col(Asset.id))
    exits = select(AssetExit, Asset.name, Asset.sku).join(Asset, col(AssetExit.asset_id) == col(Asset.id))
    if office is not None:
        entries = entries.where(AssetEntry.office == office)
        exits = exits.where(AssetExit.office == office)
    entries = entries.order_by(col(AssetEntry.created_at).desc(), col(AssetEntry.id).desc())
    exits = exits.order_by(col(AssetExit.created_at).desc(), col(AssetExit.id).desc())
    return InventoryOrders(
        entries=[
            AssetEntryRead(**entry.model_dump(), asset_name=name, asset_sku=sku)
            for entry, name, sku in db.exec(entries)
        ],
        exits=[
            AssetExitRead(**exit_.model_dump(), asset_name=name, asset_sku=sku)
            for exit_, name, sku in db.exec(exits)
        ],
    )
