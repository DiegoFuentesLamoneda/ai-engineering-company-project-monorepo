# Carpeta `data/pipelines`

Esta carpeta agrupa **todos los pipelines de datos del monorepo** relacionados con la compañía: procesos de ingesta, ETL/ELT, limpieza, transformación y carga hacia sistemas analíticos o de producción.

Cada subcarpeta o archivo dentro de `data/pipelines/` debe representar **un pipeline o conjunto de jobs** (por ejemplo `sales-etl`, `telemetry-stream`, `customer-segmentation`) e incluir la configuración necesaria (scripts, orquestación, conectores, esquemas, etc.).

- **Propósito principal**: unificar en un único lugar la lógica de movimiento y transformación de datos que soporta las aplicaciones y analíticas de la compañía.
- **Recomendación**: documenta aquí los pipelines que vayas añadiendo, describiendo su objetivo, orígenes/destinos de datos, dependencias y cómo ejecutarlos en desarrollo, pruebas y producción.

## Pipelines

### Desempeño de negocio

Calcula cada semana los KPIs de inventario por oficina y programa. Lee `telemetry_events`, sin modificarla, y escribe en `reporting.weekly_office_program_performance`. El porqué de cada decisión está en [`PIPELINE_DESIGN.md`](./PIPELINE_DESIGN.md).

**Preparación, una sola vez.** Hace falta [uv](https://docs.astral.sh/uv/), que instala también el Python fijado en `.python-version`.

1. Ejecuta [`sql/001_reporting.sql`](./sql/001_reporting.sql) en el SQL Editor de Supabase. Solo crea el esquema `reporting` y sus dos tablas.
2. Registra la conexión en Prefect, desde `data/pipelines/`. Prefect la guarda cifrada en tu usuario, no en el repositorio:

   ```bash
   # Bash
   read -rs NEXOVA_PIPELINE_DATABASE_URL && export NEXOVA_PIPELINE_DATABASE_URL
   uv run python -m business_performance.database
   ```

   ```powershell
   # PowerShell
   $env:NEXOVA_PIPELINE_DATABASE_URL = Read-Host "URL de la base de datos"
   uv run python -m business_performance.database
   ```

**Ejecución**, desde la raíz del repositorio:

```bash
uv run --project data/pipelines python data/pipelines/pipeline.py
```

Sin opciones calcula la última semana cerrada. Con `--help` salen las demás: una semana concreta, recalcular el histórico o quedarse en marcha con el horario de los lunes a las 05:00 UTC.

| Archivo | Qué es |
| --- | --- |
| [`pipeline.py`](./pipeline.py) | Flow principal, un subflow por etapa, tasks y línea de comandos |
| [`business_performance/`](./business_performance/) | Cálculos y SQL, sin Prefect salvo la conexión |
| [`sql/`](./sql/) | Las tablas de destino |
| [`Dockerfile`](./Dockerfile) | Imagen del servidor de Prefect y del proceso del pipeline (`pipeline`), y la del proceso nocturno (`scheduler`) |

**Pruebas de los KPIs**, también desde la raíz. No necesitan base de datos ni Prefect en marcha:

```bash
uv run --project data/pipelines python -m pytest tests/pipelines/test_pipeline.py
```

**Con el horario en marcha**, desde la raíz: `docker compose --profile pipeline up --build`. Arranca además Prefect y el proceso que lanza la corrida de los lunes, y registra solo la conexión, con la URL del `.env` de la raíz. Hace falta también para lanzar corridas desde la API.

**Cada noche** lo lanza también el proceso nocturno, con su propio contenedor: ver [`scripts/nightly_export.py`](../../scripts/README.es.md).

El resultado se lee en `GET /reporting/weekly-office-program-performance`: ver [`services/reporting/`](../../services/reporting/README.md).
