"""Pruebas de la cola de tareas: encolar, consultar el estado y lanzar el pipeline.

Sin Redis: los resultados de Celery van a un almacén en memoria, y el pipeline es un
proceso de mentira. Con las piezas de verdad se prueba en Docker.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from celery.exceptions import SoftTimeLimitExceeded
from nexova_task_queue import client, dead_letter, tasks
from nexova_task_queue.celery_app import app as celery_app
from redis.exceptions import ConnectionError as RedisConnectionError

from app.domains.users import service as users_service
from app.domains.users.schemas import Role
from test_protected_routes import ProtectedRoutesTestCase


class FakeBackend:
    """Lo que `client.py` usa del almacén de resultados de Celery."""

    def __init__(self):
        self.client = MagicMock()
        self.metas = {}

    def store_result(self, task_id, result, state):
        self.metas[task_id] = {"status": state, "result": result}

    def get_task_meta(self, task_id):
        return self.metas.get(task_id, {"status": "PENDING", "result": None})


class QueueTestCase(ProtectedRoutesTestCase):
    def setUp(self):
        super().setUp()
        users_service.set_role(self.users, self.ana.id, Role.ADMIN)
        self.backend = FakeBackend()
        patcher = patch.object(client, "app", MagicMock(backend=self.backend))
        patcher.start()
        self.addCleanup(patcher.stop)

    def get(self, task_id):
        return self.call("GET", f"/tasks/{task_id}", token=self.token)


class TaskStatusTests(QueueTestCase):
    def test_each_state_of_celery_has_its_status(self):
        done = {"run_id": "x"}
        failed = {"error": "La base no responde"}
        cases = [
            (client.QUEUED, None, "pending", None),
            ("RETRY", tasks.PipelineFailedError("La base no responde"), "pending", None),
            ("STARTED", {"pid": 7, "hostname": "worker"}, "started", None),
            ("SUCCESS", done, "success", done),
            ("FAILURE", tasks.PipelineFailedError("La base no responde"), "failure", failed),
        ]
        for state, stored, status, result in cases:
            with self.subTest(state=state):
                task_id = str(uuid4())
                self.backend.store_result(task_id, stored, state)
                response = self.get(task_id)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.json(), {"task_id": task_id, "status": status, "result": result}
                )

    def test_an_unexpected_error_does_not_show_its_message(self):
        task_id = str(uuid4())
        self.backend.store_result(task_id, ValueError("ana@nexova.es"), "FAILURE")
        self.assertEqual(self.get(task_id).json()["result"], {"error": "ValueError"})

    def test_an_unknown_task_is_404(self):
        self.assertEqual(self.get(uuid4()).status_code, 404)

    def test_the_id_has_to_be_a_uuid(self):
        self.assertEqual(self.get("hola").status_code, 422)

    def test_redis_down_is_503(self):
        self.backend.client.ping.side_effect = RedisConnectionError()
        self.assertEqual(self.get(uuid4()).status_code, 503)

    def test_only_an_admin_gets_in(self):
        path = f"/tasks/{uuid4()}"
        self.assertEqual(self.call("GET", path).status_code, 401)
        users_service.set_role(self.users, self.ana.id, Role.USER)
        self.assertEqual(self.call("GET", path, token=self.token).status_code, 403)


class EnqueueTests(QueueTestCase):
    def test_the_task_is_pending_before_the_worker_can_see_it(self):
        def publish(*, kwargs, task_id, retry):
            self.assertEqual(self.backend.metas[task_id]["status"], client.QUEUED)

        task = MagicMock()
        task.apply_async.side_effect = publish
        task_id = client.enqueue(task, week_start="2026-07-13")
        task.apply_async.assert_called_once_with(
            kwargs={"week_start": "2026-07-13"}, task_id=task_id, retry=False
        )

    def test_with_redis_down_nothing_is_published(self):
        self.backend.client.ping.side_effect = RedisConnectionError()
        task = MagicMock()
        with self.assertRaises(client.QueueUnavailableError):
            client.enqueue(task)
        task.apply_async.assert_not_called()


class RunPipelineTests(unittest.TestCase):
    """`run_pipeline` con un script de mentira en el sitio de `pipeline.py`."""

    def run_script(self, source, week_start=None):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "pipeline.py"
            script.write_text(source, encoding="utf-8")
            with (
                patch.object(tasks, "PIPELINE_SCRIPT", script),
                # En Windows, la salida de Python no es UTF-8 por defecto.
                patch.dict("os.environ", {"PYTHONUTF8": "1"}),
                self.assertLogs(tasks.logger, "INFO") as logs,
            ):
                try:
                    tasks.run_pipeline("run-1", week_start)
                finally:
                    self.output = "\n".join(record.getMessage() for record in logs.records)

    def test_it_passes_the_run_and_the_week(self):
        self.run_script("import sys; print(sys.argv[1:])", "2026-07-13")
        self.assertIn("['--run-id', 'run-1', '--no-retries', '--week', '2026-07-13']", self.output)

    def test_a_failure_carries_the_reason_of_the_pipeline(self):
        source = "import sys; print('La corrida ha fallado. Sin conexión', file=sys.stderr); sys.exit(1)"
        with self.assertRaisesRegex(tasks.PipelineFailedError, "^Sin conexión$"):
            self.run_script(source)

    def test_a_failure_without_reason_gives_the_exit_code(self):
        with self.assertRaisesRegex(tasks.PipelineFailedError, "código 2"):
            self.run_script("import sys; print('adiós'); sys.exit(2)")


class RetryTests(unittest.TestCase):
    """La tarea de verdad, ejecutada aquí mismo: Celery hace los reintentos sin esperar."""

    TASK_ID = "2f18f60f-1db5-41bf-adcc-5e3398f143a9"

    def execute(self, outcomes, save_error=None):
        """Ejecuta la tarea con un resultado por intento: `None` si va bien, o el error."""
        with (
            patch.object(tasks, "run_pipeline", side_effect=outcomes) as self.pipeline,
            patch.object(tasks.dead_letter, "save", side_effect=save_error) as self.save,
            patch.object(tasks.record_failed_task, "apply_async") as self.save_later,
            self.assertLogs(tasks.logger, "INFO") as logs,
        ):
            result = tasks.generate_weekly_report.apply(
                kwargs={"week_start": "2026-07-13"}, task_id=self.TASK_ID
            )
        self.lines = [record.getMessage() for record in logs.records]
        return result

    def test_the_wait_grows(self):
        self.assertEqual([tasks.retry_delay(n) for n in range(3)], [30, 120, 480])

    def test_the_longest_wait_fits_in_the_visibility_timeout(self):
        conf = celery_app.conf
        self.assertLess(
            tasks.retry_delay(tasks.MAX_RETRIES - 1) + conf.task_time_limit,
            conf.broker_transport_options["visibility_timeout"],
        )

    def test_it_recovers_after_a_failure(self):
        result = self.execute([tasks.PipelineFailedError("Sin conexión"), None])
        self.assertEqual(result.state, "SUCCESS")
        self.save.assert_not_called()
        self.assertRegex(
            self.lines[0],
            rf"{self.TASK_ID} \| intento 1 de 4 \| retry \| .* s \| Sin conexión \| .* 30 s$",
        )
        self.assertTrue(any("intento 2 de 4 | success" in line for line in self.lines))

    def test_each_attempt_has_its_own_run(self):
        self.execute([tasks.PipelineFailedError("Sin conexión")] * 4)
        used = [call.args[0] for call in self.pipeline.call_args_list]
        self.assertEqual(used[0], self.TASK_ID)
        self.assertEqual(len(set(used)), 4)
        # Si el mismo mensaje llega otra vez, tiene que continuar su corrida.
        self.assertEqual(used, [tasks.run_id_for(self.TASK_ID, n) for n in range(4)])

    def test_after_the_last_retry_it_goes_to_the_dead_letter_queue(self):
        result = self.execute([tasks.PipelineFailedError("Sin conexión")] * 4)
        self.assertEqual(result.state, "FAILURE")
        self.save.assert_called_once()
        saved = self.save.call_args.kwargs
        self.assertEqual(saved["task_id"], self.TASK_ID)
        self.assertEqual(saved["task_name"], "reporting.generate_weekly_report")
        self.assertEqual(saved["arguments"], {"week_start": "2026-07-13"})
        self.assertEqual(saved["attempt"], 4)
        self.assertEqual(saved["error_message"], "Sin conexión")
        self.assertTrue(saved["failed_at"])
        self.assertTrue(any("intento 4 de 4 | failure" in line for line in self.lines))

    def test_the_time_limit_is_a_failure_like_any_other(self):
        self.execute([SoftTimeLimitExceeded()] * 4)
        self.assertIn("SoftTimeLimitExceeded", self.save.call_args.kwargs["error_message"])

    def test_the_dead_letter_queue_uses_the_installed_driver(self):
        for url in ("postgresql://u:p@h:6543/db", "postgres://u:p@h:6543/db"):
            with self.subTest(url):
                self.assertEqual(dead_letter.build_engine(url).dialect.driver, "psycopg2")

    def test_without_database_the_failure_waits_in_the_queue(self):
        self.execute([tasks.PipelineFailedError("x")] * 4, save_error=OSError("caída"))
        self.save_later.assert_called_once()
        self.assertEqual(
            self.save_later.call_args.kwargs["kwargs"], self.save.call_args.kwargs
        )


class ConfigurationTests(unittest.TestCase):
    def test_the_worker_knows_the_task(self):
        self.assertIn("nexova_task_queue.tasks", celery_app.conf.include)
        self.assertIn("reporting.generate_weekly_report", celery_app.tasks)

    def test_a_message_is_not_delivered_again_while_its_task_runs(self):
        visibility = celery_app.conf.broker_transport_options["visibility_timeout"]
        self.assertGreater(visibility, celery_app.conf.task_time_limit)


if __name__ == "__main__":
    unittest.main()
