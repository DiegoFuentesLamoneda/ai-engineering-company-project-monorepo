"""La conexión a Supabase, guardada en un block de Prefect.

El código solo conoce el nombre del block. La contraseña la guarda Prefect cifrada,
y no aparece ni en el repositorio ni en los parámetros de un flow.

El block se registra una vez por máquina, con
`NEXOVA_PIPELINE_DATABASE_URL` en el entorno y desde `data/pipelines/`:

    python -m business_performance.database
"""

from __future__ import annotations

import os
import sys
from functools import lru_cache

from prefect_sqlalchemy import ConnectionComponents, SqlAlchemyConnector, SyncDriver
from sqlalchemy import Engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError

BLOCK_NAME = "nexova-supabase"
DATABASE_URL_VARIABLE = "NEXOVA_PIPELINE_DATABASE_URL"


class MissingConnectionError(RuntimeError):
    """El block con la conexión no está registrado en esta máquina."""

    def __init__(self) -> None:
        super().__init__(
            f"Falta la conexión «{BLOCK_NAME}» en Prefect. Se registra una vez, como explica "
            "data/pipelines/README.es.md."
        )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """El motor SQL del pipeline, uno por proceso."""
    try:
        connector = SqlAlchemyConnector.load(BLOCK_NAME)
    except ValueError as error:  # Lo que lanza Prefect cuando el block no existe.
        raise MissingConnectionError from error
    return connector.get_engine(
        # Supabase cierra las conexiones que pasan un rato sin usarse.
        pool_pre_ping=True,
        # El error de una consulta no lleva sus valores: acabarían en el log.
        hide_parameters=True,
    )


def is_connection_error(error: object) -> bool:
    """Si es un fallo pasajero de la base de datos, que puede ir bien al repetirlo."""
    if isinstance(error, OperationalError | InterfaceError):
        return True
    return isinstance(error, DBAPIError) and error.connection_invalidated


def register_block(database_url: str) -> None:
    """Guarda la conexión en Prefect.

    Se separa en componentes a propósito: con la URL entera, el block no trata la
    contraseña como un secreto y Prefect la enseñaría en su interfaz.
    """
    url = make_url(database_url)
    SqlAlchemyConnector(
        connection_info=ConnectionComponents(
            driver=SyncDriver.POSTGRESQL_PSYCOPG2,
            username=url.username,
            password=url.password,
            host=url.host,
            port=url.port,
            database=url.database,
            query=dict(url.query) or None,
        )
    ).save(BLOCK_NAME, overwrite=True)


if __name__ == "__main__":
    value = os.environ.get(DATABASE_URL_VARIABLE)
    if not value:
        sys.exit(f"Falta {DATABASE_URL_VARIABLE} en el entorno.")
    register_block(value)
    print(f"Block «{BLOCK_NAME}» guardado en Prefect.")
