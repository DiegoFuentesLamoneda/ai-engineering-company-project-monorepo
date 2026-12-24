"""Rutas HTTP del inventario (ticket NXV-0201), todas bajo `/inventory`.

El enunciado lo sitúa en `services/routers/inventory.py`. Aquí vive en
`app/domains/inventory/router.py`: el router se guarda junto a lo que enruta,
como decidió la propuesta de arquitectura (docs/ARCHITECTURE_PROPOSAL.md).

El router no decide reglas: valida la entrada con los schemas, pide la
sesión de Supabase con `Depends(get_db)`, llama al `service` y traduce cada
error del dominio a su código HTTP.

| Código | Cuándo |
| --- | --- |
| 200 | Lectura correcta |
| 201 | Activo u orden registrados |
| 400 | Salida sin stock suficiente (mensaje literal del ticket), u orden en una oficina distinta a la del activo |
| 401 | Sin token, o token no válido o caducado (todas las rutas, también las de lectura) |
| 404 | El activo no existe |
| 409 | Ya hay un activo con ese SKU |
| 422 | El cuerpo no cumple el ticket, por ejemplo `allocation` sin `assigned_to` (lo responde FastAPI) |

Las rutas son `def` y no `async def`: la sesión de SQLModel espera a
Supabase de forma bloqueante, y FastAPI ejecuta las rutas síncronas en un
pool de hilos para no parar a las demás peticiones mientras tanto.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlmodel import Session

from ...cache import TTLCache
from ...database import get_db
from ...schemas import ErrorResponse
from ..auth.dependencies import UNAUTHORIZED, CurrentUser, get_current_user
from . import service
from .dependencies import get_assets_cache
from .exceptions import AssetNotFoundError, DuplicateSkuError, InsufficientStockError, OfficeMismatchError
from .schemas import (
    AssetCreate,
    AssetEntryCreate,
    AssetEntryCreated,
    AssetExitCreate,
    AssetExitCreated,
    AssetRead,
    InventoryOrders,
    Office,
)

# El candado, una vez para todo el router: cada ruta de aquí pide token,
# también las de lectura. El ticket no lo fija, y en la API de Nexova solo
# son públicos el registro, el login y la recuperación de contraseña.
router = APIRouter(
    prefix="/inventory",
    tags=["inventory"],
    dependencies=[Depends(get_current_user)],
    responses=UNAUTHORIZED,
)

# Una sesión de Supabase nueva por petición (ver app/database.py).
Db = Annotated[Session, Depends(get_db)]

# La lista de activos con su stock, una entrada por oficina. Es igual para todos
# los usuarios y no lleva datos de personas. Las rutas que escriben la invalidan.
# El stock de un activo suelto y el que decide una salida nunca salen de aquí.
AssetsCache = Annotated[TTLCache[list[AssetRead]], Depends(get_assets_cache)]

OfficeFilter = Annotated[Office | None, Query(description="Solo los de esta oficina: Valencia o Miami")]

NOT_FOUND = {404: {"model": ErrorResponse, "description": "No existe ningún activo con ese ID"}}
BUSINESS_RULE = {
    400: {
        "model": ErrorResponse,
        "description": "Stock insuficiente, u oficina distinta a la del activo. No se escribe nada",
    }
}


def _not_found(error: AssetNotFoundError) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, str(error))


def _bad_request(error: Exception) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(error))


# --- Activos -------------------------------------------------------------------


@router.get("/products", response_model=list[AssetRead], summary="Listar los activos con su stock")
def list_products(db: Db, cache: AssetsCache, office: OfficeFilter = None) -> list[AssetRead]:
    # La sesión no abre conexión hasta la primera consulta: si está en caché, no hay viaje a Supabase.
    return cache.get_or_load(office, lambda: service.list_assets(db, office))


@router.post(
    "/products",
    response_model=AssetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un activo (empieza con stock 0)",
    responses={409: {"model": ErrorResponse, "description": "Ya existe un activo con ese SKU"}},
)
def create_product(data: AssetCreate, db: Db, cache: AssetsCache, response: Response) -> AssetRead:
    try:
        with cache.invalidated_after():
            asset = service.create_asset(db, data)
    except DuplicateSkuError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    # Convención REST: dónde se puede consultar lo que se acaba de crear.
    response.headers["Location"] = f"{router.prefix}/products/{asset.id}"
    return asset


@router.get(
    "/products/{id}",
    response_model=AssetRead,
    summary="Consultar un activo con su stock actual",
    responses=NOT_FOUND,
)
def get_product(id: int, db: Db) -> AssetRead:  # noqa: A002 — `{id}`, literal del ticket
    try:
        return service.get_asset(db, id)
    except AssetNotFoundError as error:
        raise _not_found(error) from error


# --- Órdenes -------------------------------------------------------------------


@router.post(
    "/orders/inbound",
    response_model=AssetEntryCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar una entrada de activos (compra o entrega recibida)",
    responses={**NOT_FOUND, **BUSINESS_RULE},
)
def register_inbound(
    data: AssetEntryCreate, db: Db, cache: AssetsCache, caller: CurrentUser
) -> AssetEntryCreated:
    # El autor sale del token, nunca del cuerpo: nadie registra en nombre de otro.
    try:
        with cache.invalidated_after():
            return service.register_entry(db, data, user_uuid=str(caller.id))
    except AssetNotFoundError as error:
        raise _not_found(error) from error
    except OfficeMismatchError as error:
        raise _bad_request(error) from error


@router.post(
    "/orders/outbound",
    response_model=AssetExitCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar una salida de activos (asignación o consumo)",
    responses={**NOT_FOUND, **BUSINESS_RULE},
)
def register_outbound(
    data: AssetExitCreate, db: Db, cache: AssetsCache, caller: CurrentUser
) -> AssetExitCreated:
    try:
        with cache.invalidated_after():
            return service.register_exit(db, data, user_uuid=str(caller.id))
    except AssetNotFoundError as error:
        raise _not_found(error) from error
    except (InsufficientStockError, OfficeMismatchError) as error:
        raise _bad_request(error) from error


@router.get(
    "/orders",
    response_model=InventoryOrders,
    summary="Listar todas las entradas y salidas con los datos del activo",
)
def list_orders(db: Db, office: OfficeFilter = None) -> InventoryOrders:
    return service.list_orders(db, office)
