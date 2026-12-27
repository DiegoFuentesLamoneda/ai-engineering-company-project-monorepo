"""Pruebas del registro `job_runs` contra un Postgres de verdad.

El cerrojo lo pone un índice de Postgres: con una base simulada no se probaría nada.
Vacían la tabla, así que se niegan a usar una base que no esté en esta máquina.

Desde la raíz del repositorio, con Docker arrancado (ver services/job_runner/README.md):

    uv run --project data/pipelines python -m pytest tests/job_runner
"""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "services"))

from job_runner import job_runs  # noqa: E402  (va después de ajustar sys.path)

DATABASE_URL_VARIABLE = "NEXOVA_TEST_DATABASE_URL"
SCHEMA_FILE = REPO_ROOT / "services" / "job_runner" / "sql" / "001_job_runs.sql"
JOB = "nightly_export"
DAY = date(2026, 7, 14)


@pytest.fixture(scope="module")
def engine():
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


@pytest.fixture(autouse=True)
def empty_table(engine):
    with engine.begin() as connection:
        connection.execute(text("truncate public.job_runs"))


def start(engine, job_name=JOB, target_date=DAY):
    with engine.begin() as connection:
        run_id = job_runs.create_run(connection, job_name, target_date)
        job_runs.start_run(connection, run_id)
    return run_id


def read(engine, run_id):
    with engine.connect() as connection:
        return connection.execute(
            text("select * from public.job_runs where id = :id"), {"id": run_id}
        ).one()


def count(engine):
    with engine.connect() as connection:
        return connection.execute(text("select count(*) from public.job_runs")).scalar_one()


def test_run_goes_from_pending_to_processing_to_completed(engine):
    with engine.begin() as connection:
        run_id = job_runs.create_run(connection, JOB, DAY)
    created = read(engine, run_id)
    assert (created.status, created.target_date, created.started_at) == ("pending", DAY, None)

    with engine.begin() as connection:
        job_runs.start_run(connection, run_id)
    started = read(engine, run_id)
    assert started.status == "processing"
    assert started.started_at is not None and started.finished_at is None

    with engine.begin() as connection:
        job_runs.complete_run(connection, run_id)
    completed = read(engine, run_id)
    assert completed.status == "completed"
    assert completed.finished_at is not None and completed.error_message is None


def test_failed_run_keeps_the_error_and_releases_the_lock(engine):
    run_id = start(engine)
    with engine.begin() as connection:
        job_runs.fail_run(connection, run_id, "se cayó la red")

    failed = read(engine, run_id)
    assert (failed.status, failed.error_message) == ("failed", "se cayó la red")
    with engine.connect() as connection:
        assert not job_runs.has_processing_lock(connection, JOB)
        assert not job_runs.has_completed_for_date(connection, JOB, DAY)
    start(engine)  # El mismo día se puede reintentar.


def test_closed_run_cannot_change_again(engine):
    run_id = start(engine)
    with engine.begin() as connection:
        job_runs.complete_run(connection, run_id)

    for change in (
        lambda connection: job_runs.start_run(connection, run_id),
        lambda connection: job_runs.complete_run(connection, run_id),
        lambda connection: job_runs.fail_run(connection, run_id, "tarde"),
    ):
        with pytest.raises(job_runs.InvalidTransitionError), engine.begin() as connection:
            change(connection)
    assert read(engine, run_id).status == "completed"


def test_pending_run_cannot_complete_without_processing(engine):
    with engine.begin() as connection:
        run_id = job_runs.create_run(connection, JOB, DAY)
    with pytest.raises(job_runs.InvalidTransitionError), engine.begin() as connection:
        job_runs.complete_run(connection, run_id)


def test_lock_covers_every_date_of_the_same_job_only(engine):
    start(engine)
    with engine.connect() as connection:
        assert job_runs.has_processing_lock(connection, JOB)
        assert not job_runs.has_processing_lock(connection, "another_job")

    with pytest.raises(job_runs.JobLockedError):
        start(engine, target_date=DAY + timedelta(days=1))
    assert count(engine) == 1  # La copia rechazada no deja una fila `pending` suelta.
    start(engine, job_name="another_job")


def test_only_one_of_many_simultaneous_copies_gets_the_lock(engine):
    copies = 5
    barrier = Barrier(copies)

    def compete(_):
        barrier.wait()
        try:
            start(engine)
        except job_runs.JobLockedError:
            return "locked"
        return "started"

    with ThreadPoolExecutor(copies) as pool:
        results = sorted(pool.map(compete, range(copies)))
    assert results == ["locked"] * (copies - 1) + ["started"]


def test_completed_counts_only_for_its_job_and_date(engine):
    run_id = start(engine)
    with engine.begin() as connection:
        assert not job_runs.has_completed_for_date(connection, JOB, DAY)
        job_runs.complete_run(connection, run_id)
    with engine.connect() as connection:
        assert job_runs.has_completed_for_date(connection, JOB, DAY)
        assert not job_runs.has_completed_for_date(connection, JOB, DAY + timedelta(days=1))
        assert not job_runs.has_completed_for_date(connection, "another_job", DAY)


def test_only_runs_older_than_the_limit_are_abandoned(engine):
    run_id = start(engine)
    limit = timedelta(hours=1)
    with engine.begin() as connection:
        assert job_runs.fail_abandoned_runs(connection, JOB, limit) == 0
        connection.execute(text("update public.job_runs set started_at = now() - interval '2 hours'"))
        assert job_runs.fail_abandoned_runs(connection, "another_job", limit) == 0
        assert job_runs.fail_abandoned_runs(connection, JOB, limit) == 1

    abandoned = read(engine, run_id)
    assert (abandoned.status, abandoned.error_message) == ("failed", "abandoned")
    start(engine)
