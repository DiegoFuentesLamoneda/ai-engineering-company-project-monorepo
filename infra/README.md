# `infra` folder

This folder contains **infrastructure configurations** for the monorepo (for example: Dockerfiles, Terraform scripts, deployment manifests, Nginx configs, etc.).

- **Main purpose**: to centralize the definition of the infrastructure required to run the company's applications and services.
- **Recommendation**: document how to provision and deploy the infrastructure.

## Docker (ticket infra-40) — summary

The whole Nexova platform runs with `docker compose up` from the repository root: one interfaces container (static website on :3000, Next.js back office on :3001) and one FastAPI container (:8000), on the `nexova-net` network, with hot reload through bind mounts. Copy `.env.example` to `.env` first.

Production runs the same stack on the VPS with `docker-compose.prod.yml` on top, behind Caddy with automatic HTTPS: https://46-101-176-226.sslip.io and https://backoffice.46-101-176-226.sslip.io.

The task queue (`redis`, a Celery `worker` and Flower on :5555) starts with everything else. It is off on the VPS. See [`services/task_queue/`](../services/task_queue/README.md).

`docker compose --profile nightly up -d --build scheduler` starts the nightly process: it exports the telemetry and launches the business pipeline at 02:00 UTC. It is off on the VPS, which does not have the memory for it. See [`scripts/`](../scripts/README.md).

Full documentation (files, hot reload, service-to-service communication, production deploy and known limitations) is in Spanish, the working language of this repository.

> _Spanish version: [README.es.md](./README.es.md)._
