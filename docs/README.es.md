# Carpeta `docs`

Esta carpeta contiene la **documentación transversal** del monorepo: guías de arquitectura, decisiones técnicas, convenciones, procesos, y cualquier material compartido entre aplicaciones, pipelines, agentes y workflows.

- **Propósito principal**: tener un punto único para la documentación “global” del proyecto (no específica de una sola app/agente).
- **Recomendación**: organiza la documentación por temas (arquitectura, despliegue, datos, seguridad, observabilidad, etc.) y mantén enlaces desde los READMEs de cada componente hacia estas guías.

## Qué hay aquí

| Documento | Qué es |
| --- | --- |
| [`ARCHITECTURE_PROPOSAL.md`](./ARCHITECTURE_PROPOSAL.md) | Propuesta de arquitectura del backend: patrón elegido, estructura de `services/nexova-api/`, organización de routers, convivencia de frontend y backend, decisiones técnicas y riesgos. Hito 5 |
| [`ERROR_HANDLING_AUDIT.md`](./ERROR_HANDLING_AUDIT.md) | Auditoría de gestión de errores de todo el repositorio: hallazgos por capa y severidad, su estado y lo que queda fuera de alcance |
| [`serialization-audit.md`](./serialization-audit.md) | Auditoría de serialización de la API: qué devuelve cada endpoint, qué debería devolver y cómo se representa cada relación |
| [`telemetry/`](./telemetry/) | Plan de telemetría: qué eventos se capturarán, para qué decisión y cómo se entregan ([`telemetry-plan.md`](./telemetry/telemetry-plan.md)), con el esquema de cada uno en [`event-schemas.json`](./telemetry/event-schemas.json). Diseño, sin instrumentar |
| [`contexts/`](./contexts/) | Contextos del syllabus sincronizados con [`scripts/sync_contexts.py`](../scripts/sync_contexts.py). **No se editan a mano** |
| [`screenshots/`](./screenshots/) | Capturas de evidencia que enlazan las pull requests. `auth-03-reset-email.png`: el email de restablecimiento de AUTH-03 tal como llegó a un buzón real, con el token tapado |
| `contexts-archive/` | Contextos de las otras empresas del track. **Ni se lee ni se busca** — ver [`AGENTS.md`](../AGENTS.md) |
