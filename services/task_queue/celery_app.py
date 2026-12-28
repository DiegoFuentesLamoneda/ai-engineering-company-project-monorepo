"""La instancia de Celery: la usan la API para encolar y el worker para ejecutar.

    celery -A nexova_task_queue.celery_app worker

Redis hace dos papeles: broker (la cola) y result backend (el estado de cada tarea).
"""

from __future__ import annotations

import os

from celery import Celery

# Sin la variable, el Redis que docker-compose.yml publica en esta máquina.
REDIS_URL = os.environ.get("REDIS_URL") or "redis://localhost:6379/0"

# El pipeline se corta solo a los 20 minutos. El límite suave deja a la tarea anotar el
# fallo; el duro mata el proceso si no lo hace.
SOFT_TIME_LIMIT_SECONDS = 25 * 60
TIME_LIMIT_SECONDS = 26 * 60

# Si un mensaje sigue sin confirmar pasado este tiempo, Redis lo entrega otra vez. Tiene
# que superar el límite duro: si no, una tarea larga se ejecutaría dos veces a la vez.
VISIBILITY_TIMEOUT_SECONDS = 60 * 60

# Con Redis caído, la API responde enseguida en vez de quedarse esperando.
CONNECT_TIMEOUT_SECONDS = 2

app = Celery(
    "nexova", broker=REDIS_URL, backend=REDIS_URL, include=["nexova_task_queue.tasks"]
)

app.conf.update(
    # El mensaje se confirma al terminar la tarea, no al recibirla. Si el worker muere a
    # mitad, vuelve a la cola: toda tarea se tiene que poder repetir sin duplicar nada.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    # De una en una: sin reservar mensajes que otro worker podría estar atendiendo.
    worker_prefetch_multiplier=1,
    task_soft_time_limit=SOFT_TIME_LIMIT_SECONDS,
    task_time_limit=TIME_LIMIT_SECONDS,
    broker_transport_options={
        "visibility_timeout": VISIBILITY_TIMEOUT_SECONDS,
        "socket_connect_timeout": CONNECT_TIMEOUT_SECONDS,
    },
    redis_socket_connect_timeout=CONNECT_TIMEOUT_SECONDS,
    # Sin esto, una tarea en marcha seguiría apareciendo como `pending`.
    task_track_started=True,
    result_expires=24 * 60 * 60,
    # Solo JSON: con pickle, quien escribiera en Redis podría ejecutar código aquí.
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    # Los eventos que lee Flower, también el de «encolada».
    worker_send_task_events=True,
    task_send_sent_event=True,
    broker_connection_retry_on_startup=True,
)
