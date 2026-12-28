"""Dependencias del dominio de inventario."""

from fastapi import Request

from ...cache import TTLCache
from .schemas import AssetRead


def get_assets_cache(request: Request) -> TTLCache[list[AssetRead]]:
    """La lista de activos en caché. Una por app: cada app de pruebas tiene la suya."""
    return request.app.state.assets_cache
