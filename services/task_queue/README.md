# `task_queue` — cola de tareas con Redis y Celery

Ejecuta fuera de la API el trabajo que tarda demasiado para una petición (ticket DEV-55). La API deja un mensaje en Redis y responde; un proceso aparte, el **worker**, lo recoge y hace el trabajo.

La primera operación es el reporte semanal: calcularlo lleva unos 15-17 s con la base casi vacía. Con la cola, `POST /reporting/pipeline-runs` responde en unos milisegundos.

```
POST /reporting/pipeline-runs → 202 {"task_id"} → Redis → worker → pipeline.py → Postgres
GET  /tasks/{task_id}         → pending · started · success · failure
```

## Piezas

| Servicio | Qué hace | En el host |
| --- | --- | --- |
| `redis` | Guarda la cola y los resultados | `localhost:6379` |
| `worker` | Ejecuta las tareas, de una en una | — |
| `flower` | Muestra las tareas y su estado | http://localhost:5555 |

Los tres usan la URL de `REDIS_URL`, la misma que la API. Los puertos solo se abren en esta máquina, porque ninguno pide contraseña.

| Archivo | Qué es |
| --- | --- |
| [`celery_app.py`](./celery_app.py) | La conexión con Redis y los ajustes comunes |
| [`tasks.py`](./tasks.py) | Las tareas. Hoy, `reporting.generate_weekly_report` |
| [`client.py`](./client.py) | Lo que usa la API: `enqueue` y `get_status` |
| [`router.py`](./router.py) | `GET /tasks/{task_id}` |

## `GET /tasks/{task_id}`

Solo para administradores: hoy todas las tareas son del reporte, que solo ven ellos.

| `status` | Qué significa | `result` |
| --- | --- | --- |
| `pending` | Espera en la cola | `null` |
| `started` | Un worker la está ejecutando | `null` |
| `success` | Ha terminado bien | `{"run_id": "..."}`, la corrida del pipeline |
| `failure` | Ha fallado | `{"error": "..."}` |

Otras respuestas: `404` si no existe o acabó hace más de 24 horas, `422` si no es un UUID y `503` si Redis no responde.

## Levantar y detener el worker

Desde la raíz del repositorio:

```bash
docker compose up -d --build          # todo, worker incluido
docker compose logs -f worker         # qué está haciendo
docker compose restart worker         # tras cambiar el código: no se recarga solo
docker compose stop worker            # lo detiene; los mensajes esperan en Redis
docker compose start worker           # sigue con lo que hubiera en la cola
```

El worker usa la imagen que construye `api`. Parar la API no lo detiene, ni al revés.

Para comprobar que responde: `docker compose exec worker celery -A nexova_task_queue.celery_app inspect ping`.

## Decisiones

Están en [`celery_app.py`](./celery_app.py) y en [`docker-compose.yml`](../../docker-compose.yml).

- **El mensaje se confirma al terminar la tarea, no al recibirla** (`acks_late`). Si el worker muere a mitad, vuelve a la cola. A cambio, una tarea puede ejecutarse dos veces: tiene que dar el mismo resultado al repetirse.
- **Redis no borra nada cuando se llena** (`noeviction`): rechaza lo nuevo. Con otra política desaparecerían tareas en silencio.
- **La cola se guarda en disco** (`appendonly`), y sobrevive a un reinicio de Redis.
- **Toda tarea tiene límite:** aviso a los 25 minutos y corte a los 26, por encima de los 20 del pipeline.
- **Redis espera 60 minutos antes de volver a entregar un mensaje sin confirmar.** Si esperase menos que el límite de la tarea, la repartiría dos veces estando en marcha.
- **Una tarea a la vez**, porque el pipeline no admite dos corridas simultáneas. Si ya hay otra en marcha, como la del lunes, la tarea falla con `PipelineBusyError`.
- **El mensaje solo lleva la semana pedida**, nunca los datos: ocupa alrededor de 1 KB. El worker los lee de la base de datos.
- **El `run_id` de la corrida es el `task_id`.** Si Redis entrega el mensaje otra vez, el pipeline sigue con su corrida en vez de abrir otra.
- **El pipeline corre en un proceso hijo**, con un Prefect temporal. Al acabar devuelve toda su memoria, y no hace falta el perfil `pipeline`.
- **Una tarea recién encolada se marca como `QUEUED`.** Celery llama `PENDING` a cualquier id que no conoce; sin la marca, un id inventado parecería una tarea en espera.
- **Antes de encolar se comprueba que Redis responde.** Si no, el `503` llega en unos 4 s; Celery por su cuenta insistiría unos 20.
- **Apagado en el VPS** (perfil `async`), por falta de memoria. Allí `POST /reporting/pipeline-runs` responde `503`.

## Pruebas

En [`test_task_queue.py`](../api/tests/test_task_queue.py), sin Redis ni Celery reales. Desde `services/api/`:

```powershell
uv run python -m unittest discover -s tests -p "test_task_queue.py"
```
