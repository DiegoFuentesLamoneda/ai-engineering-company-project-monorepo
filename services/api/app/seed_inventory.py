"""Carga en Supabase los datos semilla del inventario (ticket NXV-0201).

Desde services/api:
    uv run --env-file .env seed-inventory <email>

`<email>` es una cuenta que ya existe en TinyDB (por ejemplo, la que creó
`uv run create-admin`). Su `id` queda como `user_uuid` de las órdenes
sembradas: así la semilla también usa las dos bases de datos, como la API.

Crea las tablas si aún no existen y se puede repetir: lo que ya está se
salta (ver `app/domains/inventory/seed.py`). Al terminar, imprime el stock
de cada activo, que es lo que devolverá `GET /inventory/products`.

Si algo falla, un mensaje en `stderr` y código de salida 1, sin traza.
"""

from __future__ import annotations

import argparse
import sys
from typing import NoReturn

from pydantic import ValidationError
from sqlalchemy.exc import OperationalError
from sqlmodel import Session, SQLModel

from app.config import MissingDatabaseUrlError, load_settings
from app.database import build_engine, close_data_api
from app.domains.inventory import service as inventory_service
from app.domains.inventory.seed import InvalidSeedError, seed_inventory
from app.domains.users import service as users_service
from app.domains.users.database import UserRepository
from app.domains.users.exceptions import UserNotFoundError
from app.errors import StorageUnavailableError


def _reasons(error: ValidationError) -> str:
    """Campo y motivo de cada error, sin el valor recibido."""
    return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())


def _fail(message: str) -> NoReturn:
    print(message, file=sys.stderr)
    sys.exit(1)


def _author_id(settings, email: str) -> str:
    """El `id` de la cuenta de TinyDB que firmará las órdenes sembradas."""
    try:
        with UserRepository(settings.users_db_path) as users:
            return str(users_service.get_user_by_email(users, email).id)
    except UserNotFoundError:
        _fail(f"No hay ninguna cuenta con el email {email}. Créala con `uv run create-admin` y vuelve a lanzarlo.")
    except StorageUnavailableError as error:
        _fail(f"{error} ({error.__cause__}). Revisa el fichero de usuarios y vuelve a lanzarlo.")
    except OSError as error:
        _fail(f"No se pudo abrir la base de datos de usuarios: {error}")


def main() -> None:
    # En Windows, la salida redirigida usa la codificación antigua del sistema
    # y las tildes salen rotas. UTF-8 se lee bien en cualquier terminal.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="seed-inventory", description=__doc__.splitlines()[0])
    parser.add_argument("email", help="Email de una cuenta existente: figurará como autora de las órdenes")
    args = parser.parse_args()

    try:
        settings = load_settings()
        database_url = settings.require_database_url()
    except ValidationError as error:
        _fail(f"Configuración no válida ({_reasons(error)}). Revisa las variables NEXOVA_API_* del .env.")
    except MissingDatabaseUrlError as error:
        _fail(f"{error} Y lanza el comando con `uv run --env-file .env seed-inventory <email>`.")

    user_uuid = _author_id(settings, args.email)

    engine = build_engine(database_url.get_secret_value())
    try:
        SQLModel.metadata.create_all(engine)
        close_data_api(engine)
        with Session(engine) as db:
            result = seed_inventory(db, user_uuid)
            assets = inventory_service.list_assets(db)
    except (ValidationError, InvalidSeedError) as error:
        detail = _reasons(error) if isinstance(error, ValidationError) else str(error)
        _fail(f"La semilla no cumple el ticket ({detail}). No se ha insertado nada.")
    except OperationalError as error:
        # El motivo de psycopg2 (host, usuario, contraseña incorrecta…) no
        # incluye la contraseña, así que se puede mostrar.
        reason = str(error.orig).strip().splitlines()[0] if error.orig else "sin detalle"
        _fail(f"No se pudo conectar con Supabase: {reason}. Revisa NEXOVA_API_DATABASE_URL en el .env.")
    finally:
        engine.dispose()

    print(f"Autor de las órdenes: {args.email} (user_uuid {user_uuid})")
    print(f"Activos insertados: {result.assets_inserted} · ya existían (saltados): {result.assets_skipped}")
    print(f"Entradas insertadas: {result.entries_inserted} · salidas insertadas: {result.exits_inserted}")
    print()
    print("Stock actual (lo que devuelve GET /inventory/products):")
    for asset in assets:
        print(f"  {asset.sku:<12} {asset.office:<9} {asset.current_stock:>4}  {asset.name}")


if __name__ == "__main__":
    main()
