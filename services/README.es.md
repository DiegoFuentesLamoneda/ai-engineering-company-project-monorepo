# Carpeta `services`

Esta carpeta contiene **todos los servicios backend** (APIs y workers en segundo plano) relacionados con la compañía para el proyecto transversal de AI Engineering.

Cada subcarpeta dentro de `services/` debe corresponder a **un servicio concreto** (por ejemplo `admin-api`, `data-processor-worker`) e incluir su propia documentación técnica y funcional.

- **Propósito principal**: centralizar toda la lógica backend, APIs y consumidores de colas que dan soporte a los casos de uso de la compañía.
- **Recomendación**: documenta en este archivo (o en sub-READMEs) los servicios que vayas añadiendo, su objetivo, tecnología usada y cómo ejecutarlos.

## Servicios

| Servicio | Qué es | Tecnología |
| --- | --- | --- |
| [`api/`](./api/) | Backend de Nexova: monolito modular por dominios. Autenticación, incidencias, proveedores e inventario. Usa dos bases de datos a la vez: TinyDB y Postgres en Supabase | Python, FastAPI, TinyDB, SQLModel |
| [`job_runner/`](./job_runner/) | Registro de los procesos en segundo plano (tabla `job_runs`): estados, cerrojo y consultas. Es un módulo que usan los scripts, sin relación con `api/` | Python, SQLAlchemy |
| [`reporting/`](./reporting/) | Rutas del reporte de desempeño de negocio: leerlo, ver la última corrida y lanzar otra. También es un paquete que instala `api/`; los cálculos están en [`data/pipelines/`](../data/pipelines/) | Python, FastAPI |
| [`task_queue/`](./task_queue/) | Cola de tareas: configuración de Celery que comparten la API y el worker. Aquí está cómo levantar y detener el worker | Python, Celery, Redis, Flower |
| [`telemetry/`](./telemetry/) | Análisis de la telemetría: métricas técnicas a partir de los eventos guardados. No es un servicio aparte: es un paquete que instala `api/` | Python, Pandas |

[`Dockerfile`](./Dockerfile) construye la imagen de la API para `docker compose` (ver [`infra/README.es.md`](../infra/README.es.md)). Su contexto de build es esta carpeta; el paquete compartido `packages/shared/incident-analysis` y la carpeta `data/pipelines` entran como contextos adicionales.
