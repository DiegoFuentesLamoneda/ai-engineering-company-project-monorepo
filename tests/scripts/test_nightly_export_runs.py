"""Pruebas del proceso nocturno entero: bloqueo, repetición y fallos.

Usan un Postgres de verdad y un pipeline falso. Donde importa que sean procesos
distintos (dos copias a la vez, una muerte repentina), lanzan procesos de verdad.

Desde la raíz del repositorio, con Docker arrancado (ver services/job_runner/README.md):

    uv run --project data/pipelines python -m pytest tests/scripts
"""

import csv
import os
import signal
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import text

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import nightly_export  # noqa: E402  (va después de ajustar sys.path)

DAY = date(2026, 7, 14)
WAIT_SECONDS = 60

# Anota que ha arrancado y espera permiso para terminar: así la prueba decide cuánto dura.
FAKE_PIPELINE = """
import sys, time
from pathlib import Path
folder = Path(sys.argv[1])
with (folder / "launches").open("a") as file:
    file.write("x")
deadline = time.monotonic() + 60
while not (folder / "release").exists():
    if time.monotonic() > deadline:
        sys.exit(9)
    time.sleep(0.05)
"""

# El script real, con la base, la carpeta y el pipeline cambiados por los de la prueba.
RUN_SCRIPT = """
import os, sys
from pathlib import Path
from sqlalchemy import create_engine
sys.path.insert(0, sys.argv[1])
import nightly_export
nightly_export.get_engine = lambda: create_engine(os.environ["NEXOVA_TEST_DATABASE_URL"])
nightly_export.RAW_DIR = Path(sys.argv[2])
nightly_export.PIPELINE_COMMAND = [sys.executable, "-c", sys.argv[3], sys.argv[2]]
sys.exit(nightly_export.main())
"""


@pytest.fixture(autouse=True)
def job(engine, tmp_path, monkeypatch):
    """Tres eventos: dos del día y uno del siguiente. El pipeline termina enseguida."""
    with engine.begin() as connection:
        connection.execute(text("drop table if exists public.telemetry_events"))
        connection.execute(
            text(
                """
                create table public.telemetry_events (
                  event_id uuid default gen_random_uuid(), event_type text default 'user_login',
                  "timestamp" timestamptz, received_at timestamptz default now(),
                  service text default 'api', user_id uuid, session_id uuid, tags jsonb default '{}'
                )
                """
            )
        )
        connection.execute(
            text(
                """
                insert into public.telemetry_events ("timestamp") values
                ('2026-07-14 00:00+00'), ('2026-07-14 23:59:59+00'), ('2026-07-15 00:00+00')
                """
            )
        )
    release(tmp_path)
    monkeypatch.setattr(nightly_export, "RAW_DIR", tmp_path)
    monkeypatch.setattr(
        nightly_export,
        "PIPELINE_COMMAND",
        [sys.executable, "-c", FAKE_PIPELINE, str(tmp_path)],
    )


def release(folder):
    (folder / "release").touch()


def hold(folder):
    (folder / "release").unlink()


def launches(folder):
    path = folder / "launches"
    return len(path.read_text()) if path.exists() else 0


def rows(engine):
    with engine.connect() as connection:
        return [
            tuple(row)
            for row in connection.execute(
                text("select status, error_message from public.job_runs order by created_at")
            )
        ]


def csv_rows(folder):
    with (folder / f"telemetry_{DAY}.csv").open(encoding="utf-8", newline="") as file:
        return len(list(csv.DictReader(file)))


def spawn(folder):
    return subprocess.Popen(
        [sys.executable, "-c", RUN_SCRIPT, str(SCRIPTS_DIR), str(folder), FAKE_PIPELINE],
        env={**os.environ, "TARGET_DATE": str(DAY), "PYTHONUTF8": "1"},
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )


def wait_until(condition):
    deadline = time.monotonic() + WAIT_SECONDS
    while not condition():
        assert time.monotonic() < deadline, "Se acabó el tiempo de espera"
        time.sleep(0.05)


def test_two_real_copies_at_once_only_one_works(engine, tmp_path):
    hold(tmp_path)
    copies = [spawn(tmp_path), spawn(tmp_path)]
    # La que trabaja no puede terminar sin permiso: la primera en salir es la rechazada.
    wait_until(lambda: any(copy.poll() is not None for copy in copies))
    rejected = next(copy for copy in copies if copy.poll() is not None)
    worker = next(copy for copy in copies if copy is not rejected)
    assert rows(engine) == [("processing", None)]
    release(tmp_path)

    rejected_log = rejected.communicate(timeout=WAIT_SECONDS)[1]
    worker_log = worker.communicate(timeout=WAIT_SECONDS)[1]
    print(rejected_log, worker_log, sep="\n")
    assert (rejected.returncode, worker.returncode) == (0, 0)
    assert "INFO job=nightly_export status=cancelled" in rejected_log
    assert "INFO job=nightly_export status=completed" in worker_log
    assert rows(engine) == [("completed", None)]
    assert launches(tmp_path) == 1
    assert csv_rows(tmp_path) == 2


def test_repeating_a_completed_day_does_nothing(engine, tmp_path, caplog):
    caplog.set_level("INFO")
    assert nightly_export.run(engine, DAY) == 0
    csv_file = tmp_path / f"telemetry_{DAY}.csv"
    csv_file.unlink()  # Si volviera a exportar, reaparecería.

    assert nightly_export.run(engine, DAY) == 0
    assert caplog.records[-1].status == "skipped"
    assert rows(engine) == [("completed", None)]
    assert launches(tmp_path) == 1
    assert not csv_file.exists()


def test_failed_export_is_recorded_and_can_be_retried(engine, tmp_path, caplog):
    with engine.begin() as connection:
        connection.execute(text("alter table public.telemetry_events rename column tags to hidden"))
    assert nightly_export.run(engine, DAY) == 1

    # De un error de Postgres se guardan solo el tipo y el código: el mensaje trae valores.
    assert rows(engine) == [("failed", "ProgrammingError: UndefinedColumn (42703)")]
    assert caplog.records[-1].levelname == "ERROR" and caplog.records[-1].exc_info
    assert launches(tmp_path) == 0
    assert not (tmp_path / f"telemetry_{DAY}.csv").exists()

    with engine.begin() as connection:
        connection.execute(text("alter table public.telemetry_events rename column hidden to tags"))
    assert nightly_export.run(engine, DAY) == 0
    assert [status for status, _ in rows(engine)] == ["failed", "completed"]


def test_failed_pipeline_is_retried_without_exporting_again(engine, tmp_path, monkeypatch, caplog):
    caplog.set_level("INFO")
    with monkeypatch.context() as patch:
        patch.setattr(
            nightly_export, "PIPELINE_COMMAND", [sys.executable, "-c", "import sys; sys.exit(3)"]
        )
        assert nightly_export.run(engine, DAY) == 1
    ((status, message),) = rows(engine)
    assert status == "failed" and "código 3" in message

    assert nightly_export.run(engine, DAY) == 0
    assert "ya existe" in caplog.text
    assert [status for status, _ in rows(engine)] == ["failed", "completed"]


def test_hung_pipeline_is_cut_and_recorded(engine, tmp_path, monkeypatch):
    hold(tmp_path)
    monkeypatch.setattr(nightly_export, "PIPELINE_TIMEOUT", timedelta(seconds=1))
    assert nightly_export.run(engine, DAY) == 1
    ((status, message),) = rows(engine)
    assert status == "failed" and "TimeoutExpired" in message


def test_interruption_is_recorded_and_not_hidden(engine, monkeypatch):
    def interrupt():
        raise KeyboardInterrupt

    monkeypatch.setattr(nightly_export, "run_pipeline", interrupt)
    with pytest.raises(KeyboardInterrupt):
        nightly_export.run(engine, DAY)
    assert rows(engine) == [("failed", "interrupted")]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows no tiene SIGTERM")
def test_sigterm_closes_the_run(engine, tmp_path):
    hold(tmp_path)
    copy = spawn(tmp_path)
    wait_until(lambda: launches(tmp_path) == 1)
    copy.send_signal(signal.SIGTERM)
    copy.communicate(timeout=WAIT_SECONDS)
    assert copy.returncode == 143
    assert rows(engine) == [("failed", "interrupted")]


def test_sudden_death_blocks_only_until_the_limit(engine, tmp_path):
    hold(tmp_path)
    copy = spawn(tmp_path)
    wait_until(lambda: launches(tmp_path) == 1)
    copy.kill()  # Como un apagón: no da tiempo a escribir `failed`.
    release(tmp_path)  # Para que su pipeline, si sigue vivo, termine.
    copy.communicate(timeout=WAIT_SECONDS)
    assert rows(engine) == [("processing", None)]

    assert nightly_export.run(engine, DAY) == 0
    assert launches(tmp_path) == 1  # Todavía cuenta como en marcha.

    with engine.begin() as connection:
        connection.execute(text("update public.job_runs set started_at = now() - interval '2 hours'"))
    assert nightly_export.run(engine, DAY) == 0
    assert rows(engine) == [("failed", "abandoned"), ("completed", None)]
