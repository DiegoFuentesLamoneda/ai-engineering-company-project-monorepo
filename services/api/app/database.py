"""La base de datos SQL de la API: Postgres en Supabase, a través de SQLModel.

La API trabaja con **dos bases de datos a la vez**, y cada una guarda lo suyo:

| Base de datos | Qué guarda | Dónde se abre |
| --- | --- | --- |
| TinyDB (ficheros JSON en `storage/`) | Cuentas, perfiles, tokens de contraseña, proveedores, incidencias | El `database.py` de cada dominio. `main.lifespan` los abre al arrancar |
| Postgres en Supabase | El inventario: activos, entradas y salidas | Aquí: `build_engine`. `main.lifespan` lo crea al arrancar |

Las órdenes del inventario guardan el `user_uuid` de quien las registra, que
es el `id` de su cuenta en TinyDB. En Supabase no hay tabla de usuarios: el
ticket NXV-0201 lo prohíbe, para no tener dos copias de la misma cuenta.

Este módulo no conoce ningún dominio. Da el motor y una sesión por petición;
las tablas las declara cada dominio en su `models.py`.
"""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Request
from sqlmodel import Session, create_engine

# SQLAlchemy 2.1 elige el driver `psycopg` (versión 3) para `postgresql://`.
# Usamos `psycopg2-binary`, el que pide el enunciado, así que se indica en la
# URL. Supabase la da como `postgresql://`; Heroku y otros, como `postgres://`.
_PSYCOPG2_SCHEME = "postgresql+psycopg2://"
_BARE_SCHEMES = ("postgresql://", "postgres://")


def _with_psycopg2(database_url: str) -> str:
    for scheme in _BARE_SCHEMES:
        if database_url.startswith(scheme):
            return _PSYCOPG2_SCHEME + database_url[len(scheme) :]
    return database_url


def build_engine(database_url: str):
    """El motor SQL: guarda la URL y un pool de conexiones abiertas a Supabase.

    No conecta todavía: la primera conexión se abre con la primera consulta.

    - `pool_pre_ping`: antes de reutilizar una conexión del pool, comprueba
      que sigue viva. Supabase cierra las que pasan un rato sin usarse, y sin
      esto la primera petición después de una pausa fallaría.
    - El pool es pequeño a propósito: el *transaction pooler* de Supabase ya
      reparte las conexiones reales a Postgres entre todos sus clientes, y el
      plan gratuito limita cuántas acepta.
    """
    return create_engine(
        _with_psycopg2(database_url),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
    )


def get_db(request: Request) -> Iterator[Session]:
    """Una sesión SQL por petición, que se cierra al terminar.

    Se pide con `Depends(get_db)`. FastAPI ejecuta el código hasta el `yield`
    antes de la ruta, le pasa la sesión y, cuando la ruta ha respondido (o ha
    fallado), sigue tras el `yield` y la cierra. Así dos peticiones nunca
    comparten sesión, y ninguna se queda abierta: no hay sesión global.

    Si la ruta no hace `commit`, al cerrar se descarta lo que hubiera escrito.

    El motor sale de `app.state`, como los repositorios de TinyDB: lo crea el
    `lifespan` al arrancar, y las pruebas ponen uno propio (SQLite en memoria).
    """
    with Session(request.app.state.db_engine) as session:
        yield session
