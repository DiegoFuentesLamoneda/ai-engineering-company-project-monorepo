"""Carga en Supabase los activos y las órdenes del ticket. Lo lanza `uv run seed-inventory`.

Se puede repetir sin miedo: un activo cuyo SKU ya existe se salta, **y sus
órdenes también**. Las órdenes de la semilla solo entran junto con su
activo; si no, cada ejecución volvería a sumar las mismas entradas y el stock
crecería solo.

Todo entra en una sola transacción: o la semilla entera o nada. Antes de
escribir se valida cada fila con los mismos schemas que la API, y se
comprueba que ninguna salida deje un activo en negativo.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from sqlmodel import Session, select

from .models import Asset, AssetEntry, AssetExit
from .schemas import AssetCreate, AssetEntryCreate, AssetExitCreate
from .seed_data import ASSETS_SEED, ENTRIES_SEED, EXITS_SEED


@dataclass(frozen=True)
class SeedResult:
    assets_inserted: int
    assets_skipped: int
    entries_inserted: int
    exits_inserted: int


class InvalidSeedError(ValueError):
    """La semilla rompe una regla del ticket. No se ha escrito nada."""


def _validated(assets: list[dict], entries: list[dict], exits: list[dict]):
    """Valida la semilla entera con los schemas de la API, sin tocar la base de datos.

    Las órdenes se validan con un `asset_id` provisional (0): el real lo pone
    Postgres al insertar el activo.
    """
    asset_rows = [AssetCreate.model_validate(row) for row in assets]
    by_sku = {asset.sku: asset for asset in asset_rows}
    entry_rows, exit_rows = [], []
    for rows, schema, out in ((entries, AssetEntryCreate, entry_rows), (exits, AssetExitCreate, exit_rows)):
        for row in rows:
            fields = {key: value for key, value in row.items() if key != "sku"}
            order = schema.model_validate({**fields, "asset_id": 0})
            asset = by_sku.get(row["sku"])
            if asset is None:
                raise InvalidSeedError(f"La orden del SKU {row['sku']} no corresponde a ningún activo de la semilla.")
            if order.office != asset.office:
                raise InvalidSeedError(f"La orden del SKU {row['sku']} no es de la oficina de su activo.")
            out.append((row["sku"], order))

    stock = Counter()
    for sku, order in entry_rows:
        stock[sku] += order.quantity
    for sku, order in exit_rows:
        stock[sku] -= order.quantity
    negative = sorted(sku for sku, units in stock.items() if units < 0)
    if negative:
        raise InvalidSeedError(f"Las salidas de la semilla superan las entradas en: {', '.join(negative)}.")
    return asset_rows, entry_rows, exit_rows


def seed_inventory(
    db: Session,
    user_uuid: str,
    assets: list[dict] = ASSETS_SEED,
    entries: list[dict] = ENTRIES_SEED,
    exits: list[dict] = EXITS_SEED,
) -> SeedResult:
    """Inserta los activos que faltan y, solo para esos, sus órdenes.

    `user_uuid` es el `id` de la cuenta de TinyDB que figura como autora de
    las órdenes sembradas.
    """
    asset_rows, entry_rows, exit_rows = _validated(assets, entries, exits)

    existing = set(db.exec(select(Asset.sku)).all())
    new_assets: dict[str, Asset] = {}
    for data in asset_rows:
        if data.sku not in existing:
            new_assets[data.sku] = Asset(**data.model_dump(mode="json"))
    db.add_all(new_assets.values())
    # flush: envía los INSERT sin confirmar la transacción. Así Postgres
    # asigna los `id` de los activos, que las órdenes necesitan.
    db.flush()

    entries_inserted = exits_inserted = 0
    for sku, data in entry_rows:
        if sku in new_assets:
            fields = data.model_dump(mode="json", exclude={"asset_id", "unit_cost"})
            db.add(
                AssetEntry(
                    **fields, unit_cost=data.unit_cost, asset_id=new_assets[sku].id, user_uuid=user_uuid
                )
            )
            entries_inserted += 1
    for sku, data in exit_rows:
        if sku in new_assets:
            fields = data.model_dump(mode="json", exclude={"asset_id"})
            db.add(AssetExit(**fields, asset_id=new_assets[sku].id, user_uuid=user_uuid))
            exits_inserted += 1
    db.commit()

    return SeedResult(
        assets_inserted=len(new_assets),
        assets_skipped=len(asset_rows) - len(new_assets),
        entries_inserted=entries_inserted,
        exits_inserted=exits_inserted,
    )
