# `docs` folder

This folder holds **cross-cutting documentation** for the monorepo: architecture guides, technical decisions, conventions, processes, and any material shared across applications, pipelines, agents, and workflows.

- **Main purpose**: provide a single place for “global” project documentation (not tied to one app or agent only).
- **Recommendation**: organize docs by topic (architecture, deployment, data, security, observability, etc.) and keep links from each component’s README to these guides.

> _Spanish version: [README.es.md](./README.es.md)._

## What lives here

| Document | What it is |
| --- | --- |
| [`ARCHITECTURE_PROPOSAL.md`](./ARCHITECTURE_PROPOSAL.md) | Backend architecture proposal: chosen pattern, structure of `services/nexova-api/`, router organisation, frontend/backend coexistence, technical decisions and risks. Milestone 5 |
| [`ERROR_HANDLING_AUDIT.md`](./ERROR_HANDLING_AUDIT.md) | Error-handling audit of the whole repository (in Spanish): findings by layer and severity, their status and what is out of scope |
| [`serialization-audit.md`](./serialization-audit.md) | API serialization audit (in Spanish): what each endpoint returns, what it should return and how each relation is represented |
| [`telemetry/`](./telemetry/) | Telemetry plan (in Spanish): which events will be captured, for which decision and how they are delivered ([`telemetry-plan.md`](./telemetry/telemetry-plan.md)), with each schema in [`event-schemas.json`](./telemetry/event-schemas.json). Design only, not instrumented |
| [`contexts/`](./contexts/) | Syllabus contexts synced with [`scripts/sync_contexts.py`](../scripts/sync_contexts.py). **Not edited by hand** |
| [`screenshots/`](./screenshots/) | Evidence images linked from pull requests. `auth-03-reset-email.png`: the AUTH-03 reset email as it reached a real inbox, with the token covered |
| `contexts-archive/` | Contexts for the other companies in the track. **Never read, never searched** — see [`AGENTS.md`](../AGENTS.md) |
