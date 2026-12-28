# `job_runner` — registro de los procesos en segundo plano

Anota en la tabla `job_runs` cada ejecución de un proceso en segundo plano: qué día procesó, cuándo y cómo acabó. Lo usa el proceso nocturno [`nightly_export`](../../scripts/nightly_export.py) (ticket DEV-53).

No es un servicio que se arranque ni importa nada de la API. Es un módulo de funciones que solo necesita SQLAlchemy.

## Estados

`pending` → `processing` → `completed` o `failed`. No hay vuelta atrás: un reintento es una fila nueva.

| Función | Qué hace |
| --- | --- |
| `create_run` | Crea la ejecución en `pending` |
| `start_run` | La pasa a `processing`. Si otra copia ya está ahí, lanza `JobLockedError` |
| `complete_run` · `fail_run` | La cierran. `fail_run` guarda el mensaje de error |
| `fail_abandoned_runs` | Cierra las que se quedaron en `processing` porque el proceso murió |
| `has_processing_lock` | Si hay una en marcha, sea del día que sea |
| `has_completed_for_date` | Si ese día ya se procesó bien |

## Decisiones

- **El cerrojo es el propio estado.** Un índice único impide dos filas `processing` del mismo proceso. Mirar primero y escribir después dejaría un hueco entre los dos pasos, por el que cabrían dos copias.
- **Las funciones no confirman la transacción.** Si `create_run` y `start_run` van en la misma y el cerrojo está ocupado, al deshacerla no queda una fila `pending` suelta.
- **Hace falta cerrar las abandonadas.** Un `try/except/finally` no se ejecuta si se apaga el ordenador, y esa fila bloquearía todas las noches siguientes.
- **`job_runs` y `reporting.pipeline_runs` son distintas.** La primera dice si el proceso nocturno se ejecutó. La segunda, qué hizo el pipeline por dentro: fases, semanas y registros.

## Base de datos

[`sql/001_job_runs.sql`](./sql/001_job_runs.sql) se ejecuta una vez en el SQL Editor de Supabase. Se puede repetir.

## Pruebas

Contra un Postgres desechable. Sin la variable, se saltan.

- [`tests/job_runner/`](../../tests/job_runner/): los estados y el cerrojo.
- [`tests/scripts/test_nightly_export_runs.py`](../../tests/scripts/test_nightly_export_runs.py): el proceso nocturno entero, con un pipeline falso. Lanza dos copias reales a la vez, repite un día y provoca cada fallo: exportación, pipeline con error o colgado, interrupción y muerte repentina. La de `SIGTERM` se salta en Windows, que no tiene esa señal.

Desde la raíz, en Git Bash:

```bash
docker run -d --name nexova-jobs-db -e POSTGRES_PASSWORD=test -p 127.0.0.1:5434:5432 postgres:16-alpine
NEXOVA_TEST_DATABASE_URL=postgresql+psycopg2://postgres:test@localhost:5434/postgres \
  uv run --project data/pipelines python -m pytest tests/job_runner tests/scripts
docker rm -f nexova-jobs-db
```
