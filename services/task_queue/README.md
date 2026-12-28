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
| [`dead_letter.py`](./dead_letter.py) | La cola de fallidas: guarda en `failed_tasks` lo que ha agotado sus reintentos |
| [`sql/001_failed_tasks.sql`](./sql/001_failed_tasks.sql) | Crea esa tabla. Se ejecuta una vez en el SQL Editor de Supabase |
| [`client.py`](./client.py) | Lo que usa la API: `enqueue` y `get_status` |
| [`router.py`](./router.py) | `GET /tasks/{task_id}` |

## `GET /tasks/{task_id}`

Solo para administradores: hoy todas las tareas son del reporte, que solo ven ellos.

| `status` | Qué significa | `result` |
| --- | --- | --- |
| `pending` | Espera en la cola, o al siguiente reintento | `null` |
| `started` | Un worker la está ejecutando | `null` |
| `success` | Ha terminado bien | `{"run_id": "..."}`, la corrida del pipeline |
| `failure` | Ha fallado y ya no se reintenta | `{"error": "..."}` |

Otras respuestas: `404` si no existe o acabó hace más de 24 horas, `422` si no es un UUID y `503` si Redis no responde.

## Cuando una tarea falla

| Intento | Cuándo |
| --- | --- |
| 1 | Al llegar su turno |
| 2 | 30 s después del fallo |
| 3 | 2 min después |
| 4, el último | 8 min después |

Son tres reintentos (`max_retries=3`), con una espera que se multiplica por 4. Superar el tiempo límite cuenta como un fallo más.

Si también falla el cuarto intento, la tarea queda en `failure` y se guarda en `public.failed_tasks`: `task_id`, tarea, con qué se llamó, número de intento, error y fecha. Para verlas:

```sql
select * from public.failed_tasks order by failed_at desc;
```

Nadie las relanza solas: se corrige la causa y se pide el reporte otra vez con el `week_start` de `arguments`.

**Si la base de datos está caída**, el fallo no se puede guardar en ese momento. Espera en Redis y se intenta cada 5 minutos durante un día (`task_queue.record_failed_task`).

**Lo que no llega a la tabla:** una tarea que ignore el aviso de los 25 minutos. Celery mata su proceso a los 26 y no le da tiempo a anotar nada; queda en `failure` y en el log. No debería pasar, porque el pipeline se corta solo a los 20.

### El log

Una línea por intento, en `docker compose logs worker`:

```
Tarea d14feab3-… | intento 1 de 4 | retry | 11.6 s | ProgrammingError: UndefinedTable (42P01) | siguiente intento en 30 s
Tarea d14feab3-… | intento 2 de 4 | success | 16.2 s
```

El último campo de un fallo es el error. El estado es `success`, `retry` o `failure`.

### Cómo se ve en Flower

![Flower con dos tareas completadas y una fallida](./capturas/flower-tareas.png)

Prueba del 28/12/2026 con una base de datos desechable, a la que se le quitó una tabla para provocar los fallos:

| Tarea | Qué pasó |
| --- | --- |
| `d14feab3` | Falló una vez y se recuperó a los 30 s. Es la del log de arriba |
| `bad26b85` | Falló los cuatro intentos y quedó en `failed_tasks` ([detalle](./capturas/flower-fallida.png)). Con las esperas acortadas a 1, 4 y 16 s |
| `35375654` | Terminó a la primera |

Flower guarda este historial en memoria: se vacía al reiniciarlo. Lo que ha fallado se consulta en la tabla.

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
- **Una tarea a la vez**, porque el pipeline no admite dos corridas simultáneas. Si ya hay otra en marcha, como la del lunes, la tarea falla con `PipelineBusyError` y se reintenta.
- **El mensaje solo lleva la semana pedida**, nunca los datos: ocupa alrededor de 1 KB. El worker los lee de la base de datos.
- **El `run_id` de la corrida es el `task_id`.** Si Redis entrega el mensaje otra vez, el pipeline sigue con su corrida en vez de abrir otra. Cada reintento usa uno propio, calculado a partir del `task_id`, porque una corrida fallida ya está cerrada.
- **Solo reintenta la cola.** El pipeline también sabe reintentar cortes de conexión; el worker lo lanza con `--no-retries` para que las dos esperas no se multipliquen.
- **Se reintenta cualquier error**, también los que volverán a fallar igual. Distinguirlos obligaría a mantener una lista; a cambio, un error de código tarda unos 11 minutos en llegar a la tabla.
- **Al parar, el worker termina la tarea en curso** (`stop_grace_period` de 90 s). Los 10 s que da Docker la cortarían a medias.
- **El pipeline corre en un proceso hijo**, con un Prefect temporal. Al acabar devuelve toda su memoria, y no hace falta el perfil `pipeline`.
- **Una tarea recién encolada se marca como `QUEUED`.** Celery llama `PENDING` a cualquier id que no conoce; sin la marca, un id inventado parecería una tarea en espera.
- **Antes de encolar se comprueba que Redis responde.** Si no, el `503` llega en unos 4 s; Celery por su cuenta insistiría unos 20.
- **Apagado en el VPS** (perfil `async`), por falta de memoria. Allí `POST /reporting/pipeline-runs` responde `503`.

## Pruebas

En [`test_task_queue.py`](../api/tests/test_task_queue.py), sin Redis ni Celery reales. Desde `services/api/`:

```powershell
uv run python -m unittest discover -s tests -p "test_task_queue.py"
```
