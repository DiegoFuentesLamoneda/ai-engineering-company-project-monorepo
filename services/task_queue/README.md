# `task_queue` — cola de tareas con Redis y Celery

Ejecuta fuera de la API el trabajo que tarda demasiado para una petición (ticket DEV-55). La API deja un mensaje en Redis y responde; un proceso aparte, el **worker**, lo recoge y hace el trabajo.

La primera operación será el reporte semanal, `POST /reporting/pipeline-runs`: calcularlo lleva unos 15-17 s con la base casi vacía. **Todavía no hay ninguna tarea registrada**, solo la infraestructura.

## Piezas

| Servicio | Qué hace | En el host |
| --- | --- | --- |
| `redis` | Guarda la cola y los resultados | `localhost:6379` |
| `worker` | Ejecuta las tareas, de una en una | — |
| `flower` | Muestra las tareas y su estado | http://localhost:5555 |

Los tres usan la URL de `REDIS_URL`, la misma que la API. Los puertos solo se abren en esta máquina, porque ninguno pide contraseña.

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
- **Una tarea a la vez**, porque el pipeline no admite dos corridas simultáneas.
- **Apagado en el VPS** (perfil `async`), por falta de memoria.
