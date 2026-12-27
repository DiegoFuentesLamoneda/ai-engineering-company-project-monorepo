# syntax=docker/dockerfile:1
#
# Imagen del backend de Nexova: la API FastAPI de services/api.
#
# Se construye desde docker-compose.yml, que pasa tres contextos:
#   - el principal, esta carpeta (services/);
#   - "shared", la carpeta packages/shared: la API depende del paquete
#     packages/shared/incident-analysis, que vive fuera de services/ y Docker
#     no deja copiar nada de fuera del contexto;
#   - "pipelines", la carpeta data/pipelines: el reporte de negocio importa de
#     ahí sus consultas.
# A mano, el equivalente es:
#   docker build --build-context shared=packages/shared \
#     --build-context pipelines=data/pipelines -t nexova-api services
#
# Ningún secreto entra en la imagen: la configuración llega en tiempo de
# ejecución como variables de entorno (ver .env.example en la raíz).

# La misma versión de Python con la que pasan las pruebas en local.
FROM python:3.12-slim

# uv, el gestor de paquetes que ya usa el proyecto, copiado de su imagen
# oficial: es un binario único, sin pip ni dependencias. Versión fijada para
# que dos builds iguales instalen lo mismo.
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /usr/local/bin/

# Sin .pyc en el bind mount de desarrollo y con los logs al momento.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Se reproduce la estructura del monorepo (/repo/services/api y
# /repo/packages/shared/...) para que la ruta relativa al paquete compartido
# de requirements.txt (-e ../../packages/shared/incident-analysis) funcione
# igual dentro del contenedor que en el portátil.
WORKDIR /repo/services/api

# Primero solo lo que define las dependencias: mientras requirements.txt y el
# paquete compartido no cambien, Docker reutiliza esta capa y un cambio en el
# código de la API no vuelve a instalar nada.
# Del paquete compartido, solo su definición y su código: el .dockerignore
# de services/ no filtra este segundo contexto, y sus pruebas no deben entrar.
COPY --from=shared incident-analysis/pyproject.toml /repo/packages/shared/incident-analysis/
COPY --from=shared incident-analysis/incident_analysis /repo/packages/shared/incident-analysis/incident_analysis
# Del análisis de telemetría basta con su definición: requirements.txt lo
# instala en modo editable, y su código se copia después, con el de la API.
COPY telemetry/pyproject.toml telemetry/__init__.py /repo/services/telemetry/
# Lo mismo con el reporte de negocio y el pipeline del que lee.
COPY reporting/pyproject.toml reporting/__init__.py /repo/services/reporting/
# Y con la cola de tareas: el worker y Flower corren con esta misma imagen.
COPY task_queue/pyproject.toml task_queue/__init__.py /repo/services/task_queue/
COPY --from=pipelines pyproject.toml pipeline.py /repo/data/pipelines/
COPY --from=pipelines business_performance/__init__.py /repo/data/pipelines/business_performance/
COPY api/requirements.txt ./
RUN uv pip install --system --no-cache -r requirements.txt

# Después el código. En desarrollo, el bind mount de docker-compose.yml lo
# tapa con la carpeta del host, y --reload recoge cada cambio.
COPY telemetry/ /repo/services/telemetry/
COPY reporting/ /repo/services/reporting/
COPY task_queue/ /repo/services/task_queue/
COPY --from=pipelines business_performance /repo/data/pipelines/business_performance
COPY api/ ./

EXPOSE 8000

# 0.0.0.0 y no 127.0.0.1: dentro del contenedor, 127.0.0.1 solo es accesible
# desde el propio contenedor, y ni el host ni el servicio de interfaces
# llegarían a la API.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
