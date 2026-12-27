# `services` folder

This folder contains **all the backend services** (APIs and background workers) related to the company for the cross-functional AI Engineering project.

Each subfolder inside `services/` must correspond to **one specific service** (for example: `admin-api`, `data-processor-worker`) and include its own technical and functional documentation.

- **Main purpose**: to centralize all the backend logic, APIs, and queue consumers that support the company's use cases.
- **Recommendation**: document in this file (or in sub-READMEs) the services you add, their objective, the technology used, and how to run them.

## Services

| Service | What it is | Technology |
| --- | --- | --- |
| [`api/`](./api/) | Nexova backend: a modular monolith split by domain. Today, the support incidents analyzer | Python, FastAPI |
| [`job_runner/`](./job_runner/) | Record of the background processes (`job_runs` table): states, lock and queries. A module used by the scripts, unrelated to `api/` | Python, SQLAlchemy |
| [`task_queue/`](./task_queue/) | Task queue: the Celery configuration shared by the API and the worker, and how to start and stop the worker | Python, Celery, Redis, Flower |

> _Spanish version: [README.es.md](./README.es.md)._
