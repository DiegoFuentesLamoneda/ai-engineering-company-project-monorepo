"""Mide cuánto tarda cada endpoint de la API, con pocos datos y con muchos.

Uso, desde la raíz del repositorio (necesita el Postgres local de scripts/README.es.md):
    uv run --project services/api python scripts/measure_api.py

Para cada tamaño carga los datos (seed_performance.py), arranca una API aparte
en el puerto 8010 con esos datos y le hace las peticiones una a una. Los
tiempos no los calcula este script: son los del log `api.timing` de la propia
API, el mismo que se ve en producción. Al terminar, para la API.

De cada endpoint salen tres números, en milisegundos:

- **1.ª**: la primera petición. Con caché, la que la llena.
- **mediana**: lo que tarda una petición normal.
- **p95**: 95 de cada 100 tardan menos que esto.

No toca los datos reales: ver `seed_performance.py`.
"""

from __future__ import annotations

import argparse
import http.client
import json
import math
import os
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

from seed_performance import (
    API_ROOT,
    LOGIN_EMAIL,
    LOGIN_PASSWORD,
    PERF_ROOT,
    REPO_ROOT,
    SIZES,
    database_url,
    perf_paths,
    seed,
)

PORT = 8010
TIMING_LINE = re.compile(r"api\.timing - (\S+) (\S+) → (\S+) \| ([\d.]+)ms")

READ_REPEATS = 20
WRITE_REPEATS = 5
CSV_PATH = REPO_ROOT / "scripts" / "incidents-nexova.csv"


class ApiError(RuntimeError):
    """La API ha respondido con un código de error."""


# Una sola conexión para todo, como hace un navegador. Abrir y cerrar una por
# petición corta en Windows las respuestas de más de un mega.
_connection = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)


def call(method: str, path: str, token: str | None = None, body: bytes | None = None, content_type: str = "") -> bytes:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if body is not None:
        headers["Content-Type"] = content_type
    try:
        _connection.request(method, path, body=body, headers=headers)
        response = _connection.getresponse()
        content = response.read()
    except (OSError, http.client.HTTPException):
        _connection.close()  # La siguiente petición abre otra.
        raise
    if response.status >= 400:
        raise ApiError(f"{method} {path} → {response.status}")
    return content


def start_api(size: str, log_path: Path) -> subprocess.Popen:
    # Sin las NEXOVA_API_* de la terminal: ni datos reales ni emails de verdad.
    env = {k: v for k, v in os.environ.items() if not k.startswith("NEXOVA_API_")}
    env |= {f"NEXOVA_API_{name.upper()}_DB_PATH": str(path) for name, path in perf_paths(size).items()}
    env["NEXOVA_API_DATABASE_URL"] = database_url()
    env["NEXOVA_API_JWT_SECRET_KEY"] = "solo-para-medir-en-local-" + "x" * 16
    env["PYTHONUTF8"] = "1"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT), "--no-access-log"],
            cwd=API_ROOT,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    for _ in range(100):
        if process.poll() is not None:
            raise SystemExit(f"La API de medición no ha arrancado. Mira {log_path}")
        try:
            call("GET", "/openapi.json")
            return process
        except (OSError, http.client.HTTPException):
            time.sleep(0.2)
    process.terminate()
    raise SystemExit("La API de medición no responde.")


def stop_api(process: subprocess.Popen) -> None:
    _connection.close()
    process.terminate()
    process.wait()


def multipart_csv() -> tuple[bytes, str]:
    boundary = "medicion"
    head = f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="i.csv"\r\nContent-Type: text/csv\r\n\r\n'
    return head.encode() + CSV_PATH.read_bytes() + f"\r\n--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


def plan(token: str) -> list[tuple[str, int, str, str, bytes | None, str]]:
    """(nombre en la tabla, repeticiones, método, ruta, cuerpo, tipo). Las escrituras, al final."""
    first_incident = json.loads(call("GET", "/api/incidents", token))[0]["id"]
    # Un activo con stock y que se consume: sirve para la entrada y la salida.
    asset = next(
        a
        for a in json.loads(call("GET", "/inventory/products", token))
        if a["category"] in ("office_supplies", "training_materials")
    )
    me = json.loads(call("GET", "/auth/me", token))["id"]

    def body(**fields) -> bytes:
        return json.dumps(fields).encode()

    reads = [
        "/auth/me",
        "/users",
        f"/users/{me}",
        "/profiles/me",
        "/api/incidents",
        "/api/incidents?status=open",
        "/api/incidents/summary",
        f"/api/incidents/{first_incident}",
        "/suppliers",
        "/suppliers?country=Spain",
        "/suppliers/1",
        "/inventory/products",
        "/inventory/products?office=Valencia",
        f"/inventory/products/{asset['id']}",
        "/inventory/orders",
        "/inventory/orders?office=Valencia",
    ]
    csv_body, csv_type = multipart_csv()
    login = urlencode({"username": LOGIN_EMAIL, "password": LOGIN_PASSWORD}).encode()
    order = {"asset_id": asset["id"], "office": asset["office"]}
    as_json = "application/json"
    return [(f"GET {_label(path)}", READ_REPEATS, "GET", path, None, "") for path in reads] + [
        ("POST /auth/login", WRITE_REPEATS, "POST", "/auth/login", login, "application/x-www-form-urlencoded"),
        ("POST /api/incidents/analyze", WRITE_REPEATS, "POST", "/api/incidents/analyze", csv_body, csv_type),
        (
            "PATCH /suppliers/{id}/rate",
            WRITE_REPEATS,
            "PATCH",
            "/suppliers/1/rate",
            body(monthly_rate=950),
            as_json,
        ),
        (
            "POST /api/incidents",
            WRITE_REPEATS,
            "POST",
            "/api/incidents",
            body(
                title="Medición de escritura",
                description="Alta creada por measure_api.py",
                category="other",
                origin="internal",
                branch="central",
            ),
            as_json,
        ),
        (
            "POST /inventory/orders/inbound",
            WRITE_REPEATS,
            "POST",
            "/inventory/orders/inbound",
            body(**order, quantity=10, supplier="Lyreco"),
            as_json,
        ),
        (
            "POST /inventory/orders/outbound",
            WRITE_REPEATS,
            "POST",
            "/inventory/orders/outbound",
            body(**order, quantity=1, exit_type="consumption"),
            as_json,
        ),
    ]


def _label(path: str) -> str:
    """`/suppliers/1` → `/suppliers/{id}`: los ids cambian con el tamaño y la tabla compara por nombre."""
    return re.sub(r"/(\d+|[0-9a-f-]{36})$", "/{id}", path)


def server_times(log_path: Path) -> list[tuple[str, str, float]]:
    lines = TIMING_LINE.findall(log_path.read_text(encoding="utf-8"))
    return [(f"{method} {path}", status, float(ms)) for method, path, status, ms in lines]


def measure(size: str) -> dict[str, dict[str, float]]:
    seed(size)
    log_path = PERF_ROOT / size / "api.log"
    process = start_api(size, log_path)
    try:
        form = urlencode({"username": LOGIN_EMAIL, "password": LOGIN_PASSWORD}).encode()
        token = json.loads(call("POST", "/auth/login", None, form, "application/x-www-form-urlencoded"))["access_token"]
        steps = plan(token)
    finally:
        stop_api(process)

    # La API se reinicia: preparar el plan ya ha leído datos, y con caché la
    # «1.ª petición» saldría de ella.
    process = start_api(size, log_path)
    results: dict[str, dict[str, float]] = {}
    try:
        # Calentar: la primera petición a Postgres abre la conexión, y eso no
        # es el coste del endpoint. Un 404 por cada base de datos, sin tocar listas.
        for path in ("/inventory/products/999999", "/suppliers/999999"):
            try:
                call("GET", path, token)
            except ApiError:
                pass
        for name, repeats, method, path, body, content_type in steps:
            sent = len(server_times(log_path))
            size_bytes = 0
            for _ in range(repeats):
                size_bytes = len(call(method, path, token, body, content_type))
            time.sleep(0.05)  # Que la última línea llegue al fichero.
            times = [ms for _, _, ms in server_times(log_path)[sent:]]
            if len(times) != repeats:
                raise SystemExit(f"{name}: se esperaban {repeats} tiempos en el log y hay {len(times)}")
            results[name] = {
                "first": times[0],
                "median": statistics.median(times),
                "p95": sorted(times)[math.ceil(len(times) * 0.95) - 1],
                "kb": size_bytes / 1024,
            }
    finally:
        stop_api(process)
    return results


def table(results: dict[str, dict[str, dict[str, float]]]) -> str:
    sizes = list(results)
    head = " | ".join(f"{s}: 1.ª | mediana | p95 | KB" for s in sizes)
    lines = [f"| Endpoint | {head} |", "| --- |" + " ---: |" * (4 * len(sizes))]
    for name in results[sizes[0]]:
        cells = " | ".join(
            f"{r['first']:.1f} | {r['median']:.1f} | {r['p95']:.1f} | {r['kb']:.1f}" for r in (results[s][name] for s in sizes)
        )
        lines.append(f"| `{name}` | {cells} |")
    return "\n".join(lines)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Mide los endpoints de la API en local")
    parser.add_argument("--size", choices=SIZES, action="append", help="Solo este tamaño (se puede repetir)")
    sizes = parser.parse_args().size or list(SIZES)
    results = {size: measure(size) for size in sizes}
    print(table(results))


if __name__ == "__main__":
    main()
