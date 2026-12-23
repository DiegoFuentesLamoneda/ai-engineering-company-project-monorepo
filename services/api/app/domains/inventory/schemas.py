"""Schemas Pydantic del inventario: lo que entra y lo que sale por la API.

Son clases distintas de las tablas de `models.py`, aunque compartan campos:

| | `models.py` (SQLModel, `table=True`) | `schemas.py` (Pydantic) |
| --- | --- | --- |
| Para qué | Guardar en Supabase | Hablar con quien llama a la API |
| `current_stock` | No existe: no se guarda | En `AssetRead`: se calcula al responder |
| `user_uuid`, `created_at`, `id` | Columnas | Solo de salida: los pone el sistema, nunca el cliente |

Separarlas evita dos errores clásicos: que el cliente envíe un campo que no
debe poner él (un `user_uuid` ajeno, un `current_stock`), y que una columna
interna nueva salga sin querer en las respuestas.

Los nombres de campo y los valores válidos son literales del ticket NXV-0201.
Lo que no los cumple es un 422 y no llega a la base de datos.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class Category(StrEnum):
    HARDWARE = "hardware"
    PERIPHERALS = "peripherals"
    OFFICE_SUPPLIES = "office_supplies"
    TRAINING_MATERIALS = "training_materials"


class Office(StrEnum):
    """Las dos oficinas conviven en las mismas tablas (regla 5 del ticket)."""

    VALENCIA = "Valencia"
    MIAMI = "Miami"


class ExitType(StrEnum):
    ALLOCATION = "allocation"  # asignado a un empleado
    CONSUMPTION = "consumption"  # consumido, por ejemplo papel


# Texto sin espacios sobrantes y no vacío: "  " no es un nombre.
NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

# Una orden mueve al menos una unidad. Las salidas no son entradas negativas.
Quantity = Annotated[int, Field(gt=0, description="Unidades. Mayor que cero")]


# --- Activos -----------------------------------------------------------------


class AssetCreate(BaseModel):
    """Alta de un activo. Sin stock: un activo nuevo empieza con cero."""

    # Un campo desconocido es un 422: quien envíe `current_stock` se entera de
    # que no se puede fijar, en vez de ver que se ignora en silencio.
    model_config = ConfigDict(extra="forbid")

    name: NonEmptyStr = Field(examples=['Portátil 14" Business'])
    sku: NonEmptyStr = Field(examples=["NXV-IT-001"])
    category: Category
    office: Office


class AssetRead(BaseModel):
    """Un activo con su stock, calculado al responder: entradas menos salidas."""

    id: int
    name: str
    sku: str
    category: Category
    office: Office
    current_stock: int


# --- Órdenes -----------------------------------------------------------------


class AssetEntryCreate(BaseModel):
    """Una entrada: compra o entrega de proveedor recibida.

    Sin `user_uuid`: sale del token de quien la registra, no del cuerpo.
    """

    model_config = ConfigDict(extra="forbid")

    asset_id: int
    quantity: Quantity
    supplier: NonEmptyStr = Field(examples=["TechDistrib Valencia S.L."])
    office: Office = Field(description="Oficina receptora. La misma que la del activo")


class AssetExitCreate(BaseModel):
    """Una salida: asignación a un empleado o consumo."""

    model_config = ConfigDict(extra="forbid")

    asset_id: int
    quantity: Quantity
    exit_type: ExitType
    assigned_to: NonEmptyStr | None = Field(
        default=None,
        description="Nombre o ID del empleado. Obligatorio en `allocation`; nulo en `consumption`",
        examples=["Lucía Ferrer"],
    )
    office: Office = Field(description="La misma que la del activo")

    @model_validator(mode="after")
    def assigned_to_matches_exit_type(self) -> Self:
        # Regla 3 del ticket. Se comprueba aquí, antes de mirar el stock: es
        # un error de forma de la petición (422), no de negocio.
        if self.exit_type is ExitType.ALLOCATION and self.assigned_to is None:
            raise ValueError("assigned_to es obligatorio cuando exit_type es 'allocation'")
        if self.exit_type is ExitType.CONSUMPTION and self.assigned_to is not None:
            raise ValueError("assigned_to debe ser nulo cuando exit_type es 'consumption'")
        return self


class AssetEntryRead(BaseModel):
    """Una entrada, con el nombre y el SKU de su activo en plano.

    Sin objeto `asset` anidado: repetiría `asset_id` y `office` en cada fila,
    y quien lee una orden solo necesita saber de qué activo es.
    """

    id: int
    asset_id: int
    asset_name: str
    asset_sku: str
    quantity: int
    supplier: str
    office: Office
    created_at: datetime
    user_uuid: str


class AssetExitRead(BaseModel):
    """Una salida, con el activo en plano como en `AssetEntryRead`."""

    id: int
    asset_id: int
    asset_name: str
    asset_sku: str
    quantity: int
    exit_type: ExitType
    assigned_to: str | None
    office: Office
    created_at: datetime
    user_uuid: str


class InventoryOrders(BaseModel):
    """Todas las órdenes, de la más reciente a la más antigua, en dos listas.

    Separadas porque no tienen los mismos campos: una entrada tiene
    `supplier`; una salida, `exit_type` y `assigned_to`.
    """

    entries: list[AssetEntryRead]
    exits: list[AssetExitRead]
