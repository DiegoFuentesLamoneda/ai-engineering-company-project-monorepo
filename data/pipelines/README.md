# `data/pipelines` folder

This folder groups **all data pipelines in the monorepo** related to the company: ingestion, ETL/ELT, cleaning, transformation, and loading into analytical or production systems.

Each subfolder or file under `data/pipelines/` should represent **one pipeline or job set** (for example `sales-etl`, `telemetry-stream`, `customer-segmentation`) and include the required configuration (scripts, orchestration, connectors, schemas, etc.).

- **Main purpose**: consolidate in one place the data movement and transformation logic that powers the company’s applications and analytics.
- **Recommendation**: document pipelines as you add them—their goal, data sources and sinks, dependencies, and how to run them in development, testing, and production.

## Pipelines

### Business performance

Computes the weekly inventory KPIs per office and programme. It reads `telemetry_events` without changing it and writes to `reporting.weekly_office_program_performance`. From the repository root:

```bash
uv run --project data/pipelines python data/pipelines/pipeline.py
```

Its unit tests run in memory, with no database or network:

```bash
uv run --project data/pipelines python -m pytest tests/pipelines/test_pipeline.py
```

To keep the weekly schedule running, use `docker compose --profile pipeline up --build`. The API serves the results from [`services/reporting/`](../../services/reporting/README.md), and the backoffice shows them at `/reporting`.

The nightly process also launches it, from its own container: see [`scripts/nightly_export.py`](../../scripts/README.md).

One-time setup is explained in the [Spanish README](./README.es.md), and the design in [`PIPELINE_DESIGN.md`](./PIPELINE_DESIGN.md) (in Spanish).

> _Spanish version: [README.es.md](./README.es.md)._
