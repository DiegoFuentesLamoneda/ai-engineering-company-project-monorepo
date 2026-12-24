# `scripts` folder

This folder contains **helper scripts** for the monorepo: development automation, maintenance utilities, repetitive tasks (setup, lint, migrations, data generation, etc.), and internal tooling.

- **Main purpose**: group support tools that do not belong to a specific app, agent, or pipeline but make the team’s work easier.
- **Recommendation**: document each script (what it does, parameters, requirements, usage examples) and keep them reproducible (and safe) across environments.

> _Spanish version: [README.es.md](./README.es.md)._

## Scripts

| Script | What it does |
| --- | --- |
| [`analyze.py`](./analyze.py) | Analyses the support helpdesk CSV export: validates each ticket, prints the metrics to the console and, if confirmed, writes `results.csv` (one metric per row) in the folder it is run from |
| [`lighthouse-audit.mjs`](./lighthouse-audit.mjs) | Measures the website and the backoffice with Lighthouse and saves scores and screenshots. Requirements and usage in [`audit/README.md`](../audit/README.md) (Spanish) |
| [`interaction-audit.mjs`](./interaction-audit.mjs) | Measures how long the website and the backoffice take to respond to real clicks and key presses (INP). Same requirements |
| [`seed_incidents.py`](./seed_incidents.py) | Loads the history in that same CSV into the incident manager (`origin: customer`, `branch: central`). Lists the rejected rows in the console and can be rerun without duplicating |
| [`seed_performance.py`](./seed_performance.py) | Fills a local copy of the API with plenty of made-up data, for measuring. Never touches real data |
| [`measure_api.py`](./measure_api.py) | Times every endpoint with little and with plenty of data and prints the table in [`CACHING_REPORT.md`](../CACHING_REPORT.md) |
| [`sync_contexts.py`](./sync_contexts.py) | Syncs `docs/contexts/` from the course syllabus |

### `analyze.py`

```bash
python scripts/analyze.py scripts/incidents-nexova.csv
```

- **Required argument:** the path to the CSV. Without it, the script prints its usage and exits.
- **Requirements:** Python 3.11 or later. No dependencies: the logic lives in
  [`packages/shared/incident-analysis`](../packages/shared/incident-analysis/), the same code the API uses.
- [`incidents-nexova.csv`](./incidents-nexova.csv) is the briefing's test file:
  100 records, 96 valid and 4 invalid.
- `results.csv` is in `.gitignore`: it is an output, not versioned.
- Customer emails never appear in any output, not even in errors.

### `seed_incidents.py`

From the repository root:

```bash
uv run --project services/api python scripts/seed_incidents.py
```

- **Optional argument:** the path to the CSV. Defaults to [`incidents-nexova.csv`](./incidents-nexova.csv).
- **Requirements:** the API environment (`uv sync` in [`services/api`](../services/api/)). `--project services/api`
  uses it without activating it. It is needed because the seed stores data with TinyDB and the API's `Incident` model.
- **Where it writes:** to the same file the API reads, `services/api/storage/incidents.json`, or to
  `NEXOVA_API_INCIDENTS_DB_PATH` if it is set.
- **What it loads:** the briefing's transformations come from the shared package
  (`incident_analysis.plan_seed_file`), with the same validation as `analyze.py`. From the briefing CSV, 96
  incidents go in: 27 `open`, 56 `resolved` and 13 `discarded`.
- **Idempotent:** each loaded `ticket_id` is recorded in the `seed_imports` table, so the second run inserts 0.
  The `ticket_id` is not stored in the incident.
- **Rejected rows:** all of them are listed, with their line and `ticket_id`, never with the email.


### `measure_api.py` and `seed_performance.py`

From the repository root, with Docker running. The second command also loads the data and takes half a minute:

```bash
docker run -d --name nexova-perf-db -e POSTGRES_PASSWORD=perf -p 127.0.0.1:5433:5432 postgres:16-alpine
uv run --project services/api python scripts/measure_api.py
docker rm -f nexova-perf-db
```

- **Data:** `base` (like today) and `volume` (5,000 incidents, 2,000 assets, 20,000 orders). `--size` measures just one.
  Files go to `services/api/storage/perf/`, which git ignores.
- **Never touches real data:** it reads neither the `.env` nor the `NEXOVA_API_*` variables, and refuses any Postgres
  that is not on this machine.
- **Timings:** they come from the API's own `api.timing` log; it starts separately on port 8010.

## Errors

All three scripts follow the same rule: **an error is a message on `stderr` and exit code `1`, never a traceback**.
That way a scheduled task or a pipeline that runs them stops and knows why.

- **`analyze.py` and `seed_incidents.py`:** a file that does not exist or cannot be opened, a malformed CSV, invalid
  configuration, a corrupt or read-only database, and `results.csv` open in another program (Excel locks it).
- **`sync_contexts.py`:** network, timeout, a GitHub response without the tree (rate limit exhausted) and every
  download or write that fails. If any fails, it carries on with the rest and ends in "Incompleto" with code `1`,
  not "Listo".
