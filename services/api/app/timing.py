"""Cuánto tarda cada petición, en el log: `GET /suppliers → 200 | 312.4ms`.

Es la medición que decide qué se cachea (ver `CACHING_REPORT.md`, en la raíz):
sin ella se cachea por intuición. Se queda puesto después, porque es la forma de
ver si una ruta vuelve a ser lenta cuando crecen los datos.

- `time.perf_counter()` y no `time.time()`: es un reloj monótono. Si el sistema
  corrige la hora a mitad de una petición, `time.time()` daría un tiempo falso.
- Middleware ASGI puro, como `UnexpectedErrorMiddleware`. Se añade el último en
  `main.py`: queda por fuera de todos y mide la petición entera.
- Solo la ruta, sin los parámetros de la query: pueden llevar datos personales
  o un token, y un log se guarda y se comparte.
"""

from __future__ import annotations

import logging
import time
from urllib.parse import quote

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("api.timing")


class TimingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Si se rompe la conexión antes de responder, no hay código que apuntar.
        status_code: int | str = "sin respuesta"

        async def tracking_send(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        start = time.perf_counter()
        try:
            await self.app(scope, receive, tracking_send)
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000
            # `quote`: la ruta llega decodificada y un %0A falsificaría una línea del log.
            logger.info("%s %s → %s | %.1fms", scope["method"], quote(scope["path"]), status_code, elapsed_ms)
