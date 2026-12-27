"""Punto de entrada de la API de Nexova: compone la app y nada más.

Arranque, desde services/api (con el .env relleno: secreto del JWT y URL de Supabase):
    uv run --env-file .env uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from nexova_reporting.router import build_router as build_reporting_router
from nexova_task_queue.router import router as tasks_router
from sqlmodel import SQLModel

from .cache import TTLCache
from .config import Settings, load_settings
from .database import build_engine, close_data_api, get_db
from .domains.auth.dependencies import FORBIDDEN, UNAUTHORIZED, require_admin
from .domains.auth.router import router as auth_router
from .domains.incidents.database import IncidentRepository
from .domains.incidents.router import manager as incident_manager_router
from .domains.incidents.router import router as incidents_router
from .domains.incidents.service import ResultsStore

# Importar los modelos los registra en `SQLModel.metadata`: sin esta línea,
# `create_all` no sabría que existen sus tablas.
from .domains.inventory import models as inventory_models  # noqa: F401
from .domains.inventory.router import router as inventory_router
from .domains.password_resets.database import PasswordResetRepository
from .domains.password_resets.router import router as password_resets_router
from .domains.profiles.database import ProfileRepository
from .domains.profiles.router import router as profiles_router
from .domains.suppliers.database import SupplierRepository
from .domains.suppliers.router import router as suppliers_router
from .domains.telemetry import models as telemetry_models  # noqa: F401
from .domains.telemetry.router import router as telemetry_router
from .domains.users.database import UserRepository
from .domains.users.router import router as users_router
from .errors import (
    StorageUnavailableError,
    UnexpectedErrorMiddleware,
    storage_unavailable_handler,
    validation_error_handler,
)
from .mailer import build_mailer
from .timing import TimingMiddleware

# Cuánto puede tardar en verse un cambio hecho **fuera** de la API (el panel de
# Supabase, un seed). Los que pasan por la API se ven al momento, porque invalidan.
INCIDENT_SUMMARY_TTL_SECONDS = 60
# La mitad: el stock se mira para decidir si se compra o se entrega material.
ASSETS_TTL_SECONDS = 30
# Los eventos nuevos no lo invalidan: llegan todo el rato y la caché no serviría.
TELEMETRY_REPORT_TTL_SECONDS = 60


def configure_logging() -> None:
    """Que los mensajes INFO de la API (`nexova.*` y `api.timing`) salgan en la consola.

    Uvicorn solo configura sus propios loggers. Sin esto, los de la API se
    quedan en el nivel por defecto de Python (WARNING): se ve cuándo falla un
    envío de email, pero no cuándo sale bien, y al diagnosticar «no me llega
    el correo» no hay forma de saber si llegó a salir.
    """
    for name in ("nexova", "api.timing"):
        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)
        if not logger.handlers:  # --reload vuelve a importar: un solo handler
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(levelname)-9s %(name)s - %(message)s"))
            logger.addHandler(handler)
            # Ya escribe aquí; sin esto, un handler en la raíz lo duplicaría.
            logger.propagate = False


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Comprueba los secretos y abre las bases de datos al arrancar; las cierra al parar.

    Se hace aquí y no al importar el módulo: crear la app (en las pruebas,
    o para leer el OpenAPI) no necesita secretos ni toca ninguna base de
    datos. Arrancar el servidor sí: sin secreto no hay forma de firmar un
    token, y sin la URL de Supabase el inventario no tiene dónde guardar.

    Dos bases de datos a la vez (ver `database.py`): los ficheros de TinyDB
    de cada dominio y el motor SQL de Supabase para el inventario
    y la telemetría.
    """
    settings: Settings = app.state.settings
    settings.require_jwt_secret()
    database_url = settings.require_database_url()
    configure_logging()
    # ExitStack: si falla la apertura de una, se cierran las ya abiertas.
    with ExitStack() as stack:
        app.state.suppliers = stack.enter_context(SupplierRepository(settings.suppliers_db_path))
        app.state.users = stack.enter_context(UserRepository(settings.users_db_path))
        app.state.profiles = stack.enter_context(ProfileRepository(settings.profiles_db_path))
        app.state.incidents = stack.enter_context(IncidentRepository(settings.incidents_db_path))
        app.state.password_resets = stack.enter_context(
            PasswordResetRepository(settings.password_resets_db_path)
        )
        # Sin API key de Resend avisa en el log y escribe ahí los emails.
        app.state.mailer = build_mailer(settings)
        # Supabase: el motor y su pool de conexiones. `dispose` cierra las
        # conexiones abiertas al parar, para no dejarlas colgadas en el pooler.
        app.state.db_engine = build_engine(database_url.get_secret_value())
        stack.callback(app.state.db_engine.dispose)
        # Crea en Supabase las tablas que falten (asset, asset_entry,
        # asset_exit, telemetry_events). Las que ya existen no las toca: no borra datos, pero
        # tampoco añade una columna nueva a una tabla existente.
        SQLModel.metadata.create_all(app.state.db_engine)
        # Y que la API web de Supabase no las publique (ver database.py).
        close_data_api(app.state.db_engine)
        yield


def create_app(settings: Settings | None = None) -> FastAPI:
    """Crea la app. Las pruebas pasan su propia configuración."""
    settings = settings or load_settings()

    app = FastAPI(
        title="Nexova API",
        version="0.1.0",
        description="Backend de Nexova Solutions. Un monolito modular por dominios.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.incident_results = ResultsStore()
    app.state.incident_summary_cache = TTLCache(INCIDENT_SUMMARY_TTL_SECONDS)
    app.state.assets_cache = TTLCache(ASSETS_TTL_SECONDS)
    app.state.telemetry_report_cache = TTLCache(TELEMETRY_REPORT_TTL_SECONDS)

    # Antes que CORS: cada middleware nuevo envuelve a los anteriores, así que
    # CORS queda por fuera y también pone sus cabeceras al 500 (ver errors.py).
    app.add_middleware(UnexpectedErrorMiddleware)

    # El backoffice corre en otro origen (:3000): sin esto, el navegador
    # bloquea las respuestas. Lista explícita, nunca '*'.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        # Lo exige `navigator.sendBeacon`, con el que el backoffice entrega la
        # telemetría al cerrar la pestaña: siempre envía en modo «con
        # credenciales». La API no usa cookies, así que no da acceso a nada.
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        # Authorization: el token viaja en `Authorization: Bearer <token>`.
        allow_headers=["Content-Type", "Authorization"],
        # Para que el frontend pueda leer el nombre del fichero descargado.
        expose_headers=["Content-Disposition"],
    )

    # El último: queda por fuera de todos y mide la petición entera.
    app.add_middleware(TimingMiddleware)

    # Errores previstos con su código (ver errors.py). Las rutas del gestor de
    # incidencias siguen con su 400 propio: lo resuelven antes de llegar aquí.
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StorageUnavailableError, storage_unavailable_handler)

    app.include_router(auth_router)
    app.include_router(password_resets_router)
    app.include_router(users_router)
    app.include_router(profiles_router)
    app.include_router(incidents_router)
    app.include_router(incident_manager_router)
    app.include_router(suppliers_router)
    app.include_router(inventory_router)
    app.include_router(telemetry_router)
    # Vive fuera de la API (services/reporting/), así que la sesión y el candado se los da ella.
    app.include_router(
        build_reporting_router(get_db),
        dependencies=[Depends(require_admin)],
        responses={**UNAUTHORIZED, **FORBIDDEN},
    )
    # También de fuera (services/task_queue/). Con el mismo candado: hoy todas las tareas son
    # del reporte, que solo ven los administradores.
    app.include_router(
        tasks_router,
        dependencies=[Depends(require_admin)],
        responses={**UNAUTHORIZED, **FORBIDDEN},
    )
    return app


# Se crea al importar el módulo: una configuración inválida impide arrancar.
app = create_app()
