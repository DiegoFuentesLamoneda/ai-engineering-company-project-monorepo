"""Errores del dominio de inventario.

No saben nada de HTTP: el `service` los lanza y el `router` decide el código
de respuesta.
"""


class AssetNotFoundError(Exception):
    def __init__(self, asset_id: int) -> None:
        super().__init__(f"No existe ningún activo con el ID {asset_id}.")


class DuplicateSkuError(Exception):
    """El SKU es el código único del activo: dos iguales serían el mismo activo."""

    def __init__(self, sku: str) -> None:
        super().__init__(f"Ya existe un activo con el SKU {sku}.")


class OfficeMismatchError(Exception):
    """Cada activo es de una oficina: sus órdenes se registran en esa oficina.

    El portátil de Valencia (NXV-IT-001) y el de Miami (NXV-IT-002) son dos
    activos distintos, cada uno con su stock. Una entrada en Miami del de
    Valencia mezclaría los dos almacenes (decisión de Diego, 14/12/2026).
    """

    def __init__(self, sku: str, asset_office: str, order_office: str) -> None:
        super().__init__(
            f"El activo {sku} es de la oficina de {asset_office}: "
            f"no se puede registrar una orden en {order_office}."
        )


class InsufficientStockError(Exception):
    """Regla 2 del ticket NXV-0201. El mensaje es el literal del ticket."""

    def __init__(self, name: str, available: int, requested: int) -> None:
        super().__init__(
            f"Insufficient stock for asset '{name}'. Available: {available}, requested: {requested}."
        )
