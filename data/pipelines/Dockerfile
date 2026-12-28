# syntax=docker/dockerfile:1
#
# Imagen de los pipelines de datos, con dos destinos. Ningún secreto entra aquí: la conexión
# llega como variable de entorno.
#
#   - pipeline: el servidor de Prefect y el proceso que lanza las corridas semanales;
#   - scheduler: lo mismo, más el proceso nocturno y el cron que lo lanza.

# La versión de .python-version: con una anterior, Prefect no lanza el horario.
FROM python:3.13-slim AS pipeline

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/repo/data/pipelines/.venv/bin:$PATH"

# La misma ruta que en el repositorio: el resumen de validación se guarda en ../eval.
WORKDIR /repo/data/pipelines

# Primero las dependencias, para no reinstalarlas con cada cambio en el código.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY pipeline.py ./
COPY business_performance/ ./business_performance/
RUN uv sync --frozen --no-dev

CMD ["python", "pipeline.py", "--serve"]

FROM pipeline AS scheduler

# Un cron para contenedores: pasa las variables de entorno al proceso y escribe en la salida
# del contenedor. El de Debian no hace ninguna de las dos cosas. Al cambiar de versión hay que
# cambiar el sha256, que publica cada release.
ADD --chmod=755 --checksum=sha256:e618162b8c48b42027460defcfebf68349011c99c65e263a9965623a035be48f \
    https://github.com/aptible/supercronic/releases/download/v0.2.52/supercronic-linux-amd64 \
    /usr/local/bin/supercronic

# De fuera de data/pipelines: entran como contextos con nombre (ver docker-compose.yml).
COPY --from=job_runner *.py /repo/services/job_runner/
COPY --from=scripts nightly_export.py scheduler.sh crontab /repo/scripts/
RUN mkdir -p /repo/data/raw && supercronic -test /repo/scripts/crontab

CMD ["sh", "/repo/scripts/scheduler.sh", "/repo/scripts/crontab"]
