# Carpeta `scripts`

Esta carpeta contiene **scripts auxiliares** del monorepo: automatizaciones de desarrollo, utilidades de mantenimiento, tareas repetitivas (setup, lint, migraciones, generación de datos, etc.) y tooling interno.

- **Propósito principal**: agrupar herramientas de soporte que no pertenecen a una app/agente/pipeline específico, pero facilitan el trabajo del equipo.
- **Recomendación**: documenta cada script (qué hace, parámetros, requisitos, ejemplos de uso) y procura que sean reproducibles (y seguros) en distintos entornos.

## Scripts

| Script | Qué hace |
| --- | --- |
| [`analyze.py`](./analyze.py) | Analiza la exportación CSV del helpdesk de soporte: valida cada ticket, imprime las métricas en consola y, si se confirma, escribe `results.csv` (una métrica por fila) en la carpeta desde la que se ejecuta |
| [`lighthouse-audit.mjs`](./lighthouse-audit.mjs) | Mide con Lighthouse la web y el backoffice, y guarda puntuaciones y capturas. Requisitos y uso en [`audit/README.md`](../audit/README.md) |
| [`interaction-audit.mjs`](./interaction-audit.mjs) | Mide cuánto tardan la web y el backoffice en responder a clics y pulsaciones reales (INP). Mismos requisitos |
| [`nightly_export.py`](./nightly_export.py) | Cada noche: exporta a CSV la telemetría del día anterior, lanza el pipeline de negocio y lo anota en `job_runs` |
| [`crontab`](./crontab) · [`scheduler.sh`](./scheduler.sh) | El horario del proceso nocturno y el arranque del contenedor que lo lanza |
| [`seed_incidents.py`](./seed_incidents.py) | Carga en el gestor de incidencias el histórico de ese mismo CSV (`origin: customer`, `branch: central`). Lista en consola las filas rechazadas y se puede repetir sin duplicar |
| [`seed_performance.py`](./seed_performance.py) | Rellena una copia local de la API con muchos datos inventados, para medir. Nunca toca los datos reales |
| [`measure_api.py`](./measure_api.py) | Mide cada endpoint con pocos y con muchos datos e imprime la tabla de [`CACHING_REPORT.md`](../CACHING_REPORT.md) |
| [`measure_frontend.mjs`](./measure_frontend.mjs) | Mide cuánto JavaScript descarga el backoffice y cuánto tarda React en pintar |
| [`sync_contexts.py`](./sync_contexts.py) | Sincroniza `docs/contexts/` desde el syllabus del curso |

### `analyze.py`

```bash
python scripts/analyze.py scripts/incidents-nexova.csv
```

- **Argumento obligatorio:** la ruta del CSV. Sin él, el script muestra su uso y termina.
- **Requisitos:** Python 3.11 o superior. No necesita dependencias: la lógica vive en
  [`packages/shared/incident-analysis`](../packages/shared/incident-analysis/), la misma que usa la API.
- [`incidents-nexova.csv`](./incidents-nexova.csv) es el fichero de prueba del briefing:
  100 registros, 96 válidos y 4 inválidos.
- `results.csv` está en `.gitignore`: es un resultado, no se versiona.
- El email de los clientes no aparece en ninguna salida, ni siquiera en los errores.

### `nightly_export.py`

Desde la raíz del repositorio:

```bash
uv run --project data/pipelines python scripts/nightly_export.py
TARGET_DATE=2026-12-20 uv run --project data/pipelines python scripts/nightly_export.py
```

- **Requisitos:** el entorno y la conexión del pipeline ([`data/pipelines/README.es.md`](../data/pipelines/README.es.md)) y la
  tabla de [`services/job_runner/`](../services/job_runner/). No usa nada de la API.
- **Qué día procesa:** ayer en UTC, o el de `TARGET_DATE`. No acepta un día sin terminar: su CSV saldría a medias.
- **Qué escribe:** `data/raw/telemetry_AAAA-MM-DD.csv`, solo si no existe. Es una copia para auditoría; el pipeline lee
  de la base de datos. Los eventos que lleguen después de exportar no están en el CSV.
- **Datos de personas:** el CSV lleva `user_id` y `session_id`, así que git lo ignora. El plan de telemetría los conserva
  90 días como máximo, y todavía no hay nada que borre los CSV antiguos.
- **El pipeline es semanal:** se lanza sin opciones cada noche. Calcula la última semana cerrada y las que tengan eventos
  tardíos, aunque se pida otro `TARGET_DATE`. Repetirlo no duplica nada.
- **Si el día ya está completado o hay otra copia en marcha**, lo dice en el log y termina con código 0, sin crear fila.
- **Si falla**, la fila queda en `failed` con el motivo y se puede repetir. Código 1, o 2 si la fecha no vale.

**Cada noche, solo:** el servicio `scheduler` de [`docker-compose.yml`](../docker-compose.yml) lo lanza a las **02:00 UTC**
(`0 2 * * *`, en [`crontab`](./crontab)). Desde la raíz:

```bash
docker compose --profile nightly up -d --build scheduler    # encenderlo
docker compose logs -f scheduler                            # ver los logs
docker compose exec -e TARGET_DATE=2026-12-20 scheduler python /repo/scripts/nightly_export.py    # otra fecha
docker compose stop scheduler                               # apagarlo
```

- **Solo trabaja si el contenedor está encendido a esa hora.** Una noche perdida o fallida no se repite sola: se lanza a
  mano con su `TARGET_DATE`.
- **Si se para a mitad**, la fila queda en `failed` con el motivo `interrupted`. Si el proceso muere sin poder
  escribirlo, la fila deja de bloquear al cabo de una hora.
- **Memoria:** unos 55 MiB en espera y hasta 690 MiB mientras trabaja, unos 20 segundos.

### `seed_incidents.py`

Desde la raíz del repositorio:

```bash
uv run --project services/api python scripts/seed_incidents.py
```

- **Argumento opcional:** la ruta del CSV. Por defecto, [`incidents-nexova.csv`](./incidents-nexova.csv).
- **Requisitos:** el entorno de la API (`uv sync` en [`services/api`](../services/api/)). `--project services/api`
  lo usa sin activarlo: hace falta porque el seed guarda con TinyDB y el modelo `Incident` de la API.
- **Dónde escribe:** en el mismo fichero que lee la API, `services/api/storage/incidents.json`, o en
  `NEXOVA_API_INCIDENTS_DB_PATH` si está definida.
- **Qué carga:** las transformaciones del briefing son las del paquete compartido
  (`incident_analysis.plan_seed_file`), con la misma validación que `analyze.py`. Del CSV del briefing entran
  96 incidencias: 27 `open`, 56 `resolved` y 13 `discarded`.
- **Idempotente:** cada `ticket_id` cargado se apunta en la tabla `seed_imports`. La segunda ejecución inserta 0.
  El `ticket_id` no se guarda en la incidencia.
- **Filas rechazadas:** se listan todas, con su línea y su `ticket_id`, nunca con el email.


### `measure_api.py` y `seed_performance.py`

Desde la raíz del repositorio, con Docker arrancado. El segundo comando ya carga los datos y tarda medio minuto:

```bash
docker run -d --name nexova-perf-db -e POSTGRES_PASSWORD=perf -p 127.0.0.1:5433:5432 postgres:16-alpine
uv run --project services/api python scripts/measure_api.py
docker rm -f nexova-perf-db
```

- **Datos:** `base` (como los de hoy) y `volume` (5.000 incidencias, 2.000 activos, 20.000 órdenes). Con `--size` se
  mide solo uno. Los ficheros van a `services/api/storage/perf/`, que git ignora.
- **No toca los datos reales:** ni lee el `.env` ni las variables `NEXOVA_API_*`, y se niega a usar un Postgres que no
  esté en esta máquina.
- **Tiempos:** los del log `api.timing` de la propia API, que arranca aparte en el puerto 8010.

### `measure_frontend.mjs`

Mide el backoffice **compilado** contra una API con los datos `volume`. Tarda menos de un minuto.

1. Con el Postgres de pruebas del apartado anterior en marcha, cargar los datos y dejar una API abierta en el puerto 8010:

   ```bash
   uv run --project services/api python -c "import sys; sys.path.insert(0, 'scripts'); from seed_performance import seed, PERF_ROOT; from measure_api import start_api; seed('volume'); start_api('volume', PERF_ROOT / 'volume' / 'api.log').wait()"
   ```

2. Compilar con los tiempos de React activados y arrancar, desde `uis/backoffice`:

   ```bash
   export NEXT_PUBLIC_NEXOVA_API_URL=/nexova-api NEXOVA_API_INTERNAL_URL=http://127.0.0.1:8010
   npx next build --profile
   npx next start -p 3011
   ```

3. Medir, desde la raíz y en otra terminal:

   ```bash
   LH_DIR=<carpeta con puppeteer-core> CHROME_PATH=<ruta de Chrome> node scripts/measure_frontend.mjs
   ```

- **`LH_DIR` y `CHROME_PATH`:** los mismos que en [`audit/README.md`](../audit/README.md).
- **Al terminar**, compilar otra vez con `npm run build`: la versión `--profile` es solo para medir.

## Errores

`analyze.py`, `seed_incidents.py` y `sync_contexts.py` siguen la misma regla: **un error es un mensaje en `stderr` y código de salida `1`, nunca una traza**.
Así, una tarea programada o un pipeline que los lance se para y sabe por qué.

- **`analyze.py` y `seed_incidents.py`:** fichero que no existe o no se puede abrir, CSV mal formado, configuración
  no válida, base de datos corrupta o sin permisos, y `results.csv` abierto en otro programa (Excel lo bloquea).
- **`sync_contexts.py`:** red, tiempo de espera, respuesta de GitHub sin el árbol (límite de peticiones agotado) y
  cada descarga o escritura que falla. Si falla alguna, sigue con las demás y termina en «Incompleto» con código `1`,
  no en «Listo».
