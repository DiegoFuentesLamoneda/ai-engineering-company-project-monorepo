# syntax=docker/dockerfile:1
#
# Imagen de los pipelines de datos. La usan dos servicios de docker-compose.yml: el servidor de
# Prefect y el proceso que lanza las corridas. Ningún secreto entra aquí: la conexión llega como
# variable de entorno.

# La versión de .python-version: con una anterior, Prefect no lanza el horario.
FROM python:3.13-slim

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
