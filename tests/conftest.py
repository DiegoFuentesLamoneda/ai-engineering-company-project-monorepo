"""La base de pruebas de `job_runs`, que usan varias carpetas.

Las pruebas que la piden vacían la tabla, así que se niegan a usar una base que no esté
en esta máquina. Sin la variable, se saltan (ver services/job_runner/README.md).
"""

import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

DATABASE_URL_VARIABLE = "NEXOVA_TEST_DATABASE_URL"
SCHEMA_FILE = (
    Path(__file__).resolve().parents[1] / "services" / "job_runner" / "sql" / "001_job_runs.sql"
)


@pytest.fixture(scope="session")
def job_runs_engine():
    url = os.environ.get(DATABASE_URL_VARIABLE)
    if not url:
        pytest.skip(f"Falta {DATABASE_URL_VARIABLE}")
    if make_url(url).host not in ("localhost", "127.0.0.1"):
        pytest.fail(f"{DATABASE_URL_VARIABLE} tiene que apuntar a esta máquina")
    engine = create_engine(url)
    schema = SCHEMA_FILE.read_text(encoding="utf-8")
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.exec_driver_sql(schema)
        connection.exec_driver_sql(schema)  # Se tiene que poder repetir.
    yield engine
    engine.dispose()


@pytest.fixture
def engine(job_runs_engine):
    """La base con `job_runs` vacía."""
    with job_runs_engine.begin() as connection:
        connection.execute(text("truncate public.job_runs"))
    return job_runs_engine
