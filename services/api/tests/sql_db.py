"""Base de datos SQL para las pruebas: SQLite en memoria con las tablas de la API.

Las pruebas no tocan Supabase: son rápidas, no necesitan red ni contraseña y
no ensucian la base de datos de verdad. Las reglas que se prueban (claves
foráneas, CHECK, UNIQUE, SUM, JOIN) son SQL estándar y Postgres las aplica
igual. Lo único que SQLite no hace es el bloqueo `FOR UPDATE`, que ignora.
"""

from __future__ import annotations

from sqlmodel import SQLModel, StaticPool, create_engine, text

# Registran sus tablas en SQLModel.metadata.
from app.domains.inventory import models as inventory_models  # noqa: F401
from app.domains.telemetry import models as telemetry_models  # noqa: F401


def sqlite_engine():
    """Motor sobre SQLite en memoria, con las tablas creadas.

    StaticPool: una sola conexión para toda la prueba. Con SQLite en memoria,
    cada conexión nueva sería una base de datos vacía distinta.

    check_same_thread=False: FastAPI ejecuta las rutas `def` en un pool de
    hilos, y SQLite, por defecto, solo deja usar la conexión al hilo que la
    abrió. Postgres no tiene esa limitación.
    """
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    with engine.connect() as connection:
        # SQLite no comprueba las claves foráneas si no se le pide. Postgres, siempre.
        connection.execute(text("PRAGMA foreign_keys=ON"))
        connection.commit()
    SQLModel.metadata.create_all(engine)
    return engine
