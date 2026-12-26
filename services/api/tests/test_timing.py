"""El log de tiempos: una línea por petición, con el formato acordado y sin datos de más."""

from __future__ import annotations

import unittest

from app.config import load_settings
from app.main import create_app

from http_client import request


class TimingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(load_settings({}))

        @self.app.get("/boom")
        def boom():
            raise RuntimeError("fallo de prueba")

    def timing_lines(self, method: str, path: str) -> list[str]:
        with self.assertLogs("api.timing", level="INFO") as logs:
            request(self.app, method, path)
        return [record.getMessage() for record in logs.records]

    def test_logs_one_line_with_method_path_status_and_time(self) -> None:
        lines = self.timing_lines("GET", "/openapi.json")
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], r"^GET /openapi\.json → 200 \| \d+\.\dms$")

    def test_logs_requests_that_fail_too(self) -> None:
        self.assertRegex(self.timing_lines("GET", "/no-existe")[0], r"^GET /no-existe → 404 \| ")

    def test_an_unexpected_error_is_logged_as_500(self) -> None:
        with self.assertLogs("nexova.errors", level="ERROR"):
            line = self.timing_lines("GET", "/boom")[0]
        self.assertRegex(line, r"^GET /boom → 500 \| ")

    def test_query_string_never_reaches_the_log(self) -> None:
        line = self.timing_lines("GET", "/openapi.json?token=secreto")[0]
        self.assertNotIn("secreto", line)

    def test_a_newline_in_the_path_cannot_forge_a_log_line(self) -> None:
        line = self.timing_lines("GET", "/x\nGET /falsa")[0]
        self.assertNotIn("\n", line)


if __name__ == "__main__":
    unittest.main()
