# Estado del desarrollo

> Qué está entregado, qué está en curso y qué viene después.
> **Se actualiza en el mismo commit que cierra un trabajo.** Es el paso 3 del flujo de [`AGENTS.md`](../AGENTS.md).

_Última actualización: 28 de diciembre de 2026 (hito 5 aprobado y fusionado; infra-40, auditoría de rendimiento, auditoría de serialización, caché, plan, captura, almacenamiento y reporte técnico de telemetría terminados, pendientes de aprobación en las PRs #16 a #23; las tres partes del pipeline de negocio, el proceso nocturno y la cola de tareas, terminados)._

## Entregado

| Hito | Entregable | Dónde | Rama | PR |
| --- | --- | --- | --- | --- |
| 1 — Sitio Web Público | Landing corporativa + formulario de registro de talento. Lighthouse 100/100/100/100. Desplegado en GitHub Pages | [`uis/website/`](../uis/website/) | `hito-01-web-publica` | #1 · fusionada el 14/08/2026 |
| 2 — Fundamentos de Programación | `@repo/talent-core`: filtros, búsquedas lineal y binaria, scoring, ranking, reportes y validaciones. 112 pruebas en verde. Banco de pruebas web | [`packages/talent-core/`](../packages/talent-core/) · [`uis/talent-lab/`](../uis/talent-lab/) | `feature/domain-models` | #2 · fusionada el 16/09/2026 |
| 3 — Talent Pipeline Tracker | Listado, filtros y búsqueda sin recarga, detalle, cambio de estado y etapa, notas internas, alta y edición de candidaturas | [`uis/backoffice/`](../uis/backoffice/) | `feature/talent-pipeline-tracker` | #3 · fusionada el 16/09/2026 |
| 4 — Ingeniería impulsada por IA | Banco de memoria, `AGENTS.md`, reglas y skills en `.agents/`, traslado del tracker a `uis/backoffice/` con panel de entrada propio, CI del backoffice | [`memory-bank/`](../memory-bank/) · [`.agents/`](../.agents/) · [`uis/backoffice/`](../uis/backoffice/) | `feature/agent-memory-bank` | #4 · fusionada el 16/09/2026 |
| 5 — Backend (5a) | Propuesta de arquitectura del backend | [`docs/ARCHITECTURE_PROPOSAL.md`](../docs/ARCHITECTURE_PROPOSAL.md) | `feature/backend-architecture-proposal` | #5 · fusionada el 18/09/2026 |
| Analizador de incidencias | Paquete de análisis, script por consola, `POST /api/incidents/analyze` con su exportación y página de análisis (hoy en `/incidents/analyze`) | [`packages/shared/incident-analysis/`](../packages/shared/incident-analysis/) · [`scripts/analyze.py`](../scripts/analyze.py) · [`services/api/`](../services/api/) | `feature/incidents-analyzer` | #6 · fusionada el 18/11/2026 |
| Directorio de proveedores | API `/suppliers` sobre TinyDB con seeder y página `/suppliers` | [`services/api/`](../services/api/) · [`uis/backoffice/`](../uis/backoffice/) | `feature/supplier-directory` | #7 · fusionada el 18/11/2026 |
| Autenticación de la API (AUTH-01) | Cuentas, perfiles, login con JWT y candado en las rutas de `incidents` y `suppliers` | [`services/api/`](../services/api/) | `feature/auth-api` | #8 · fusionada el 18/11/2026 |
| 5 — Backend (5b) | API de inventario NXV-0201 bajo `/inventory`: activos, entradas y salidas en Postgres de Supabase con SQLModel, junto a TinyDB para la autenticación. Stock calculado y semillas del ticket | [`services/api/`](../services/api/) | `feature/inventory-orm` | [#13](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/13) · fusionada el 23/12/2026 |
| 5 — Backoffice (5c) | Interfaz de inventario: activos con stock en color, entradas, salidas con el stock en vivo e historial, sobre `lib/inventory.ts` | [`uis/backoffice/`](../uis/backoffice/) | `feature/inventory-backoffice` | [#14](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/14) · fusionada el 23/12/2026 |
| Contenedorización del monorepo (infra-40) | `docker compose up` levanta website, backoffice y API con recarga en caliente; el mismo stack en producción en el VPS, detrás de Caddy con HTTPS | [`docker-compose.yml`](../docker-compose.yml) · [`infra/`](../infra/) | `feature/monorepo-containers` | [#16](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/16) · en revisión |
| Auditoría de rendimiento de los frontends | Web y backoffice medidos con Lighthouse, corregidos y vueltos a medir. Backoffice en 100 en las cuatro puntuaciones; LCP móvil del panel, de 3,25 a 0,76 s | [`REPORT.md`](../REPORT.md) · [`AUDIT.md`](../AUDIT.md) · [`audit/`](../audit/) | `feature/performance-audit` | [#17](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/17) · en revisión |
| Optimización de rendimiento: caché | API: caché en memoria con TTL e invalidación en dos lecturas. Backoffice: carga diferida de dos componentes y tabla de incidencias memoizada. Medido antes y después | [`CACHING_REPORT.md`](../CACHING_REPORT.md) · [`cache.py`](../services/api/app/cache.py) | `feature/caching-optimisation` | [#19](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/19) · en revisión |
| 6 — Plan de telemetría | Diseño, sin código: 27 eventos (5 obligatorios y 22 identificados) con su hipótesis y su decisión, sobre común, esquema de cada uno, entrega en stream o batch y riesgos | [`docs/telemetry/`](../docs/telemetry/) | `feature/telemetry-plan` | [#20](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/20) · en revisión |
| 6 — Captura de telemetría | 18 eventos del backoffice por una única función `track()`, con lotes, `sendBeacon` y reintentos. La API los valida y responde, sin guardar | [`lib/telemetry.ts`](../uis/backoffice/lib/telemetry.ts) · [`services/api/`](../services/api/) | `feature/telemetry-capture` | [#21](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/21) · en revisión |
| 6 — Almacenamiento de telemetría | La API valida evento a evento, guarda los válidos en Supabase con un solo INSERT y responde cuántos ha guardado y rechazado. El backoffice no cambia | [`domains/telemetry/`](../services/api/app/domains/telemetry/) · [`003`](../services/api/sql/003_telemetry_events.sql) | `feature/telemetry-storage` | [#22](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/22) · en revisión |
| 6 — Reporte técnico de telemetría | `GET /telemetry/report` con cuatro métricas técnicas calculadas con Pandas, caché de 60 s y solo para administradores. Página `/telemetry` en el backoffice | [`services/telemetry/`](../services/telemetry/) · [`report.py`](../services/api/app/domains/telemetry/report.py) | `feature/telemetry-report` | [#23](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/23) · en revisión |
| 6 — Diseño del pipeline de negocio | Documento de diseño del Reporte Semanal de Desempeño por Oficina y Programa. Parte 1 de 3, sin código | [`PIPELINE_DESIGN.md`](../data/pipelines/PIPELINE_DESIGN.md) | `feature/business-pipeline-design` | [#24](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/24) · en revisión |
| 6 — Pipeline de negocio | Flujo semanal con Prefect: reintentos, caché, carga idempotente y registro de corridas. Tres rutas `/reporting` para leerlo y lanzarlo. Parte 2 de 3 | [`data/pipelines/`](../data/pipelines/) · [`services/reporting/`](../services/reporting/) | `feature/business-pipeline` | [#25](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/25) · en revisión |
| 6 — Subflows, pruebas y reporte | El flujo semanal dividido en un subflow por etapa, 25 pruebas en memoria y la página `/reporting` del backoffice, con aviso si el último cálculo falló. Parte 3 de 3 | [`pipeline.py`](../data/pipelines/pipeline.py) · [`tests/pipelines/`](../tests/pipelines/) · [`/reporting`](../uis/backoffice/README.md#reporte-semanal-reporting) | `feature/business-pipeline-subflows` | [#26](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/26) · en revisión |
| Procesos en segundo plano (DEV-53) | Proceso nocturno que exporta a CSV la telemetría del día anterior, lanza el pipeline y lo anota en `job_runs` | [`nightly_export.py`](../scripts/nightly_export.py) · [`services/job_runner/`](../services/job_runner/) | `feature/nightly-export-job` | [#27](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/27) · en revisión |
| Colas de mensajes y tareas asíncronas (DEV-55) | El reporte semanal se calcula en un worker de Celery con Redis: `202` con `task_id`, estado en `GET /tasks/{task_id}`, tres reintentos y tabla de fallidas | [`services/task_queue/`](../services/task_queue/) | `feature/async-tasks` | [#28](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/28) · en revisión |

### Cambio en el modelo de ramas — 16/09/2026

Hasta ahora las ramas **se apilaban**: cada hito salía de la rama del anterior, porque las PRs se dejaban abiertas para la evaluación del campus y `main` solo contenía el hito 1.

Aprobadas ya las cuatro entregas, las PRs #2, #3 y #4 se fusionaron en orden con *merge commit* —no *squash*, que habría reescrito los identificadores de commit y dejado las PRs apiladas con conflictos falsos—. **`main` contiene ahora los cuatro hitos**, y a partir del hito 5 cada rama sale de `main`. Las ramas de hito no se borran: los enlaces de la evaluación siguen apuntando a ellas.

### Decisiones del hito 4

- **El tracker se movió, no se duplicó.** La plantilla del monorepo reserva `uis/backoffice/` para las aplicaciones internas. Se movió con `git mv` para conservar el historial, en un commit separado del que añadía contenido nuevo.
- **`uis/talent-lab/` se queda donde está.** Es un proyecto con interfaz y `uis/` es su sitio según el README de la plantilla.
- **`uis/website/` no se toca.** Ya cumple lo que pide el hito y migrarla a un framework pondría en riesgo el 100 de Lighthouse y el despliegue a Pages.
- **`.agents/` no es `/agents`.** `.agents/` configura las herramientas de desarrollo. `/agents` es producto, y llega en hitos posteriores.

### Fusión de las PRs #6, #7 y #8 — 18/11/2026

Las tres ramas estaban **apiladas**: proveedores salía del analizador y la autenticación, de proveedores, porque `services/api/` todavía no estaba en `main`. Aprobadas las tres, se fusionaron en orden (#6, #7, #8) con *merge commit*, por la misma razón que el 16/09: un *squash* habría reescrito los commits y dejado las siguientes con conflictos falsos. `main` contiene ya `services/api/` completo, y AUTH-02 sale de `main`.

## Hito 5: Backend

Rama `feature/backend-architecture-proposal`, salida de `main`. El hito tiene **dos proyectos encadenados**:

### 5a — Propuesta de arquitectura (en curso)

Documento técnico, no código: [`docs/ARCHITECTURE_PROPOSAL.md`](../docs/ARCHITECTURE_PROPOSAL.md). Razonamiento sobre cómo estructurar el backend antes de escribirlo.

| Paso | Estado |
| --- | --- |
| Investigación de convenciones estándar de FastAPI, con fuentes citadas | ✅ |
| Redacción de la propuesta: patrón, estructura, routers, CORS y entorno, decisiones y riesgos | ✅ |
| Actualizar el apéndice de `CONTEXT.md` y `CONTEXT.es.md` al hito 5 | ✅ |
| Actualizar el banco de memoria | ✅ |
| PR hacia `main`: #5, fusionada el 18/09/2026 | ✅ |

**Decisiones propuestas en el documento** (pasan a [`techContext.md`](./techContext.md) cuando se implementen):

- **Monolito modular por dominios** sobre FastAPI, no microservicios ni serverless. Justificado por el tamaño del equipo de Tecnología (6 personas), la ausencia de telemetría hasta el hito 6, el acoplamiento natural entre dominios y un volumen de cientos de usuarios.
- **Un servicio, `services/nexova-api/`** —ubicado finalmente en `services/api/`, ver [`techContext.md`](./techContext.md)—, con paquetes por dominio (`app/domains/<dominio>/`) y tres capas: `router` → `service` → `models`.
- **Estructura por dominio, no por tipo de archivo**, siguiendo la convención de `fastapi-best-practices` (inspirada en Netflix Dispatch) sobre la base del tutorial oficial *Bigger Applications*.
- **El motor de scoring se porta a Python.** Ver la deuda técnica más abajo.
- **CORS con lista explícita de orígenes** —`localhost` y `127.0.0.1` incluidos desde el primer commit— y ninguna credencial en variables `NEXT_PUBLIC_`.

### 5b — API de inventario — entregado (#13)

Rama `feature/inventory-orm`, salida de `main`. Proyecto «Hito — Backend: Gestión de Inventario con ORM y Doble Base de Datos», ticket **NXV-0201** ([`docs/contexts/05-backend-development.es.md`](../docs/contexts/05-backend-development.es.md)). El enunciado lo pegó Diego el 14/12/2026. La autenticación se queda en TinyDB y el inventario va a Postgres en Supabase, con SQLModel. Decisiones en [`techContext.md`](./techContext.md), «Inventario: Postgres en Supabase con SQLModel, junto a TinyDB».

| Fase | Estado |
| --- | --- |
| 1 — Rama, `sqlmodel` y `psycopg2-binary`, `NEXOVA_API_DATABASE_URL` como secreto, [`app/database.py`](../services/api/app/database.py) con el motor y `get_db` (una sesión por petición). Proyecto de Supabase `nexova-inventory` creado por Diego (Fráncfort, plan gratuito) y conexión probada | ✅ |
| 2 — [`models.py`](../services/api/app/domains/inventory/models.py): `Asset`, `AssetEntry` y `AssetExit` con FK, `CHECK` y SKU único, sin columna de stock. `create_all` al arrancar y RLS en las tablas | ✅ |
| 3 — Schemas separados de las tablas, stock en una consulta (sin N+1), `400` sin stock con el mensaje del ticket y bloqueo `FOR UPDATE`, `400` si la orden no es de la oficina del activo (opción A, decidida por Diego), `user_uuid` del token y las 6 rutas bajo `/inventory`, todas con token. Prueba de humo contra Supabase | ✅ |
| 4 — `uv run seed-inventory <email>`: los 6 activos, 5 entradas y 3 salidas del ticket en una transacción, repetible. Comprobado por HTTP contra la API real: `401`, el stock de la semilla, `400` y `422` | ✅ |
| 5 — Cierre: capturas de `/docs` en [`docs/screenshots/`](../docs/screenshots/) (`inventory-*`, con el bloque curl oculto porque lleva el token), README de la API, banco de memoria, ficha en la biblioteca y PR hacia `main`: [#13](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/13), abierta el 14/12/2026 para la evaluación del campus | ✅ |

419 pruebas en verde, 44 de ellas nuevas: 38 del inventario (modelos, rutas, número de consultas y semilla) y 6 de la configuración y la conexión.

Aprobado por el campus. Su única sugerencia era fusionar la #13 antes que la #14, y así se hizo el 23/12/2026, con *merge commit*.

### 5c — Interfaz de inventario en el backoffice — entregado (#14)

Rama `feature/inventory-backoffice`, **apilada sobre `feature/inventory-orm`** porque la API está en la PR #13, todavía abierta. Proyecto «Hito 5 — Backoffice: Interfaz de Gestión de Inventario»; el enunciado lo pegó Diego el 14/12/2026. Decisiones en [`techContext.md`](./techContext.md), «Backoffice del inventario».

| Fase | Estado |
| --- | --- |
| 1 — [`types/inventory.ts`](../uis/backoffice/types/inventory.ts), [`lib/inventory.ts`](../uis/backoffice/lib/inventory.ts) sobre `nexovaRequest()`, umbrales de stock y etiquetas aprobadas por Diego | ✅ |
| 2 — `/inventory/products`: stock en color con su texto, leyenda de umbrales y «+ Entrada» / «− Salida» por fila | ✅ |
| 3 — `/inventory/orders/inbound`: activo por nombre, oficina la del activo, confirmación y errores visibles | ✅ |
| 4 — `/inventory/orders/outbound`: stock pedido al elegir el activo, aviso si se supera y `400` junto a la cantidad | ✅ |
| 5 — `/inventory/orders`: historial de solo lectura con tipo, activo, cantidad, fecha y `user_uuid` | ✅ |
| 6 — Cierre: typecheck, lint y build; skill de etiquetas sin hallazgos; Playwright fuera del repo contra la API real (las 4 rutas redirigen a login sin sesión, token en todas las peticiones, 400 real de stock); capturas `backoffice-inventory-*` en [`docs/screenshots/`](../docs/screenshots/); README del backoffice. Las 3 órdenes y la cuenta de prueba se borraron después: el stock es el de la semilla | ✅ |

Aprobado por el campus. La #14 se cambió a `main` y se fusionó el 23/12/2026. La sugerencia del corrector —dividir `AssetExitForm` (364 líneas) en subcomponentes— va en su propia rama, `refactor/asset-exit-form`, para no tocar el código ya aprobado dentro de su PR: la lógica pasa a [`useAssetExitForm.ts`](../uis/backoffice/hooks/useAssetExitForm.ts), los bloques a [`AssetExitFields.tsx`](../uis/backoffice/components/AssetExitFields.tsx) y el formulario queda en 92 líneas que solo colocan las piezas. Comprobado con Playwright contra una API simulada (14 de 14: stock en vivo, aviso, 400 junto a la cantidad, confirmación y token), sin tocar Supabase.

## Contenedorización del monorepo (infra-40) — en revisión (#16)

Rama `feature/monorepo-containers`, salida de `main`. Proyecto «Contenedorización del Monorepo de la Empresa», ticket **#infra-40**; el enunciado lo pegó Diego el 23/12/2026. Todo el detalle operativo está en [`infra/README.es.md`](../infra/README.es.md), y las decisiones en [`techContext.md`](./techContext.md), «Contenedores».

| Fase | Estado |
| --- | --- |
| 1 — `.env` de la raíz (sin versionar, con los secretos de los `.env` de cada app), [`.env.example`](../.env.example) y [`requirements.txt`](../services/api/requirements.txt) generado desde `uv.lock`. Docker Desktop instalado en el PC de Diego con el motor Docker VMM (sin WSL) | ✅ |
| 2 — [`services/Dockerfile`](../services/Dockerfile): Python 3.12, `uv`, `uvicorn --reload`. El paquete compartido entra como contexto adicional. `.dockerignore` en `services/` y en `packages/shared/` | ✅ |
| 3 — [`uis/Dockerfile`](../uis/Dockerfile) y [`start.sh`](../uis/start.sh): website (estático, Tailwind en modo watch + `http-server`) en el 3000 y backoffice (`next dev`) en el 3001, en un contenedor. Proxy `/nexova-api` en [`next.config.ts`](../uis/backoffice/next.config.ts). `.gitattributes` con LF para `*.sh` | ✅ |
| 4 — [`docker-compose.yml`](../docker-compose.yml): red `nexova-net`, bind mounts y `uis` esperando a que `api` esté sana. Recarga en caliente comprobada en las tres apps (0–3 s), login por el proxy desde el navegador y subida de 30 MB (el proxy de Next cortaba en 10 MB: subido a 200 MB, como la API) | ✅ |
| 5 — Producción en el VPS: destino `prod` de la imagen, [`docker-compose.prod.yml`](../docker-compose.prod.yml) y Caddy con HTTPS de Let's Encrypt sobre sslip.io. Docker instalado en el VPS (el swap de 2 GB ya existía) y OpenClaw intacto. https://46-101-176-226.sslip.io y https://backoffice.46-101-176-226.sslip.io | ✅ |
| 6 — Cierre: README de `infra/` y de cada carpeta, banco de memoria, capturas `docker-compose-ps-*` y `vps-*` en [`docs/screenshots/`](../docs/screenshots/), ficha en la biblioteca y PR hacia `main`: [#16](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/16), abierta el 23/12/2026 | ✅ |

## Auditoría de Rendimiento Frontend — en revisión (#17)

Rama `feature/performance-audit`, **apilada sobre `feature/monorepo-containers`** (PR #16 abierta). El enunciado lo pegó Diego el 23/12/2026: medir, analizar, corregir y volver a medir los dos frontends, sin reestructurar su arquitectura. Cómo se mide y las cifras, en [`audit/README.md`](../audit/README.md).

| Fase | Estado |
| --- | --- |
| 1 — Medición inicial con Lighthouse en producción ([`audit/before/`](../audit/before/)) y script [`lighthouse-audit.mjs`](../scripts/lighthouse-audit.mjs). La web ya parte de 100 en las cuatro puntuaciones; el backoffice, de 91-100 en Performance y 96 en Accesibilidad | ✅ |
| 2 — Análisis del código y [`AUDIT.md`](../AUDIT.md): 5 problemas en el backoffice (los principales, el contenido que espera a la hidratación y el salto al llegar los datos), 3 en la web y 3 casos de código repetido | ✅ |
| 3 — Tres skills de rendimiento en [`.agents/skills/`](../.agents/skills/) pasadas por los dos frontends: confirman los dos problemas principales del backoffice y añaden la caché del HTML de la web. INP medido con [`interaction-audit.mjs`](../scripts/interaction-audit.mjs): 88 ms como mucho, nada que corregir | ✅ |
| 4 — Correcciones en la web, una por commit: CSS incrustado en las páginas al publicarlas, en el VPS y en GitHub Pages (LCP móvil de la portada, de 915 a 766 ms) y caché por tipo de archivo en Caddy. Desplegado en el VPS en la fase 6 | ✅ |
| 5 — Correcciones y refactorización en el backoffice, una por commit: B1 (el contenido fijo se ve sin esperar a React; LCP móvil, de 3,25 a 0,76 s en el panel), B2 (la página no salta al llegar los datos; CLS de incidencias en escritorio, de 0,149 a 0,001), B3 (contraste de los textos secundarios; accesibilidad, de 96 a 100), B4 (la fuente monoespaciada solo se descarga donde se usa; 23 KB menos por vista), B5 (icono de Nexova en SVG; 25 KB menos por vista), R1 (la carga de datos de ocho hooks, en uno común: `useApiData`), R2 (el aviso de error con «Reintentar» de ocho componentes, en `LoadError`), R3 (la validación de los filtros de la URL, en `lib/filters.ts`). Las tres vistas medidas quedan en 100 en las cuatro puntuaciones, en móvil y en escritorio | ✅ |
| 6 — Medición final ([`audit/after/`](../audit/after/)) y [`REPORT.md`](../REPORT.md). El backoffice queda en 100 en las cuatro puntuaciones. La web ya partía de 100: mejora el LCP en móvil (912 → 763 ms en la portada), y solo si el servidor comprime, como en el VPS. Desplegado en el VPS el 23/12/2026, que ahora sigue la rama `feature/performance-audit`; imagen anterior guardada allí como `nexova-uis:pre-auditoria`. Ficha en la biblioteca y PR hacia `feature/monorepo-containers`: [#17](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/17), abierta el 23/12/2026 | ✅ |

## Analizador de incidencias — entregado (#6)

Rama `feature/incidents-analyzer`, salida de `main`. Especificación: [`docs/contexts/proyectos/incidents-file-analysis.es.md`](../docs/contexts/proyectos/incidents-file-analysis.es.md). Script de análisis del CSV de tickets de soporte de Roberto Díaz, y después la misma lógica en la API y en el backoffice.

| Paso | Estado |
| --- | --- |
| Lógica compartida en [`packages/shared/incident-analysis/`](../packages/shared/incident-analysis/): validación, métricas, exportación e informe. 44 pruebas, incluida la de aceptación contra el briefing | ✅ |
| Script [`scripts/analyze.py`](../scripts/analyze.py): 100 / 96 / 4 y todos los desgloses coinciden con el briefing | ✅ |
| API en [`services/api/`](../services/api/): `POST /api/incidents/analyze` y `GET /api/incidents/results/export`. 18 pruebas del service y la configuración; rutas, errores y CORS verificados con el servidor arrancado; la exportación es idéntica byte a byte a la del script | ✅ |
| Página [`/incidents`](../uis/backoffice/components/IncidentAnalyzer.tsx) en el backoffice (desde el gestor de incidencias, en `/incidents/analyze`): subida por arrastre o selector, totales, desglose por categoría y estado, índice de satisfacción, registros inválidos por regla con sus filas y descarga del CSV. Verificada en el navegador con la API arrancada: cifras del briefing, CSV descargado idéntico byte a byte al del script, y errores 400 y 415 mostrados con el mensaje de la API | ✅ |
| Capturas (consola e interfaz) y PR hacia `main`: [#6](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/6), abierta el 04/11/2026 para la evaluación del campus y fusionada el 18/11/2026 | ✅ |

## Directorio de proveedores — entregado (#7)

Rama `feature/supplier-directory`, **apilada sobre `feature/incidents-analyzer`**, porque `services/api/` todavía no está en `main` (PR #6 abierta). Especificación: [`docs/contexts/proyectos/supplier-directory.es.md`](../docs/contexts/proyectos/supplier-directory.es.md). API de proveedores sobre FastAPI + TinyDB + Pydantic, con seeder y página en el backoffice. Lo pide Patricia Solís (HR Manager) para sustituir su hoja de cálculo.

| Fase | Estado |
| --- | --- |
| 1 — Montaje: `services/api` pasa a `pyproject.toml` + uv, TinyDB 4.9.0 añadido, `requirements.txt` retirado. 18 pruebas en verde y la API arranca con `uv run` | ✅ |
| 2 — Modelo de datos: [`schemas.py`](../services/api/app/domains/suppliers/schemas.py) con enums de país, moneda, categoría y estado, tarifa > 0 (y finita), moneda según el país, entrada y salida separadas, `extra="forbid"` en la entrada. 19 pruebas | ✅ |
| 3 — Base de datos y seeder: [`database.py`](../services/api/app/domains/suppliers/database.py) (TinyDB en `services/api/storage/suppliers.json`, ignorado por git, con filtros por país y categoría) y [`seed.py`](../services/api/app/seed.py) (`uv run seed`: 15 insertados la primera vez, 0 la segunda). 55 pruebas en total | ✅ |
| 4 — Endpoints `/suppliers`: [`router.py`](../services/api/app/domains/suppliers/router.py) y [`service.py`](../services/api/app/domains/suppliers/service.py). Alta `201`, listado con filtros, detalle, tarifa (renueva `updated_at`), estado y baja; `404`/`422` y `409` al borrar un suspendido (decisión de Diego, 11/11/2026). Probado a mano con curl y tras reiniciar. 70 pruebas | ✅ |
| 5 — Página [`/suppliers`](../uis/backoffice/components/SupplierList.tsx) en el backoffice, en el menú: tabla, filtros por país y categoría en la URL, tarifa y estado editables por fila, suspendidos atenuados, aviso de renovación a 60 días y alta en `/suppliers/new` con validación y errores de la API en español. Etiquetas aprobadas por Diego (11/11/2026). Typecheck, lint y build en verde, y 20 comprobaciones en el navegador | ✅ |
| 6 — Cierre: capturas del seeder, de Swagger con un filtro y de la interfaz con un filtro; banco de memoria ([`techContext.md`](./techContext.md): TinyDB detrás de un repositorio y el `409`) y PR hacia `main`: [#7](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/7), abierta el 11/11/2026 para la evaluación del campus y fusionada el 18/11/2026 | ✅ |

**Estructura:** dominio `app/domains/suppliers/`, no los archivos sueltos que propone el enunciado (`models.py`, `routes/suppliers.py`…). Lo decidió la propuesta de arquitectura del hito 5. La PR lleva una tabla con la equivalencia entre los dos.

**La rama estaba apilada sobre la #6**, así que su PR mostraba también esos commits. Se fusionó justo después de la #6.

## Autenticación de la API (AUTH-01) — entregado (#8)

Rama `feature/auth-api`, **apilada sobre `feature/supplier-directory`** (PR #7 abierta). Proyecto «Asegurando la API: Autenticación y Restricción de Rutas en FastAPI», ticket **AUTH-01**: usuarios (solo credenciales) y perfiles en TinyDB, login con JWT y `get_current_user` en toda ruta que no sea pública. El enunciado no está en `docs/contexts/`: lo pegó Diego el 12/11/2026.

**Decisiones de Diego (12/11/2026):** las dependencias del enunciado (`python-jose`, `libpass`); se protegen las 8 rutas de `incidents` y `suppliers`; `GET /users` solo para `admin`; el primer admin se crea con un comando, `uv run create-admin`.

| Fase | Estado |
| --- | --- |
| 1 — Preparación: `python-jose[cryptography]==3.5.0` y `libpass[bcrypt]==1.9.4`; secreto, caducidad y fichero de usuarios en [`config.py`](../services/api/app/config.py); [`.env.example`](../services/api/.env.example); sin secreto la API no arranca (el seeder sí). 75 pruebas | ✅ |
| 2 — Modelos `User` y `Profile` y su repositorio en TinyDB: [`users/`](../services/api/app/domains/users/) y [`profiles/`](../services/api/app/domains/profiles/), dos ficheros de TinyDB. `id` UUID (TinyDB reutiliza sus números), email único en minúsculas, contraseña de 8 caracteres a 72 bytes, `role` fuera del alta, `UserPublic` sin hash. 33 pruebas | ✅ |
| 3 — Service de usuarios: [`users/service.py`](../services/api/app/domains/users/service.py) (bcrypt, alta con perfil y marcha atrás si el perfil falla, permisos: tú mismo o admin, rol solo admin, login sin pistas) y [`create_admin.py`](../services/api/app/create_admin.py) (`uv run create-admin`). 137 pruebas | ✅ |
| 4 — Token: [`auth/`](../services/api/app/domains/auth/) con `POST /auth/login` (formulario OAuth2, el email en `username`), `get_current_user` (401 sin token, caducado, manipulado o de cuenta borrada o desactivada; el usuario se relee en cada petición) y `GET /auth/me`. JWT HS256 con solo `sub` y fechas. 156 pruebas | ✅ |
| 5 — Rutas: [`users/router.py`](../services/api/app/domains/users/router.py) (`POST /users` pública con perfil; el resto con token, tú o admin, `403` antes que `404`, `409` email repetido) y [`profiles/router.py`](../services/api/app/domains/profiles/router.py) (`/profiles/me`). Pruebas HTTP de verdad con un cliente ASGI propio ([`http_client.py`](../services/api/tests/http_client.py)), sin `httpx`. 185 pruebas | ✅ |
| 6 — Candado en las 8 rutas que ya existían: las 2 de `incidents` y las 6 de `suppliers`, con `dependencies=[Depends(get_current_user)]` en cada router. Sin token, `401` y nada cambia; con token, igual que antes. Pruebas en [`test_protected_routes.py`](../services/api/tests/test_protected_routes.py). 194 pruebas. Hasta AUTH-02 el backoffice no hacía login y esas pantallas recibían `401` | ✅ |
| 7 — Verificación: 194 pruebas en verde; recorrido en `/docs` con una cuenta de prueba (`401` sin token, alta `201`, *Authorize*, `/auth/me`, `200` con token, `403` en `GET /users`), con 5 capturas para la PR; y un script contra el servidor real, 29/29. Pasos en la sección "Verificación manual en `/docs`" del [README de la API](../services/api/README.md) | ✅ |
| 8 — Cierre: banco de memoria ([`techContext.md`](./techContext.md): decisión de autenticación y dos correcciones; [`projectbrief.md`](./projectbrief.md): vocabulario de cuentas), ficha en la biblioteca y PR hacia `main`: [#8](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/8), abierta el 13/11/2026 para la evaluación del campus, con las 8 rutas protegidas y cómo se verificaron, y fusionada el 18/11/2026 | ✅ |

## Autenticación en el backoffice (AUTH-02) — entregado (#9)

Rama `feature/auth-frontend`, salida de `main` después de fusionar #6, #7 y #8. Proyecto «Conectando el Candado: Flujos de Autenticación en el Frontend», ticket **AUTH-02**: login, registro y perfil dentro del backoffice, guardia de sesión en el cliente y token en `localStorage`. Cierra la rotura temporal de AUTH-01: las pantallas de incidencias y proveedores vuelven a funcionar, ahora con sesión. El enunciado no está en `docs/contexts/`: lo pegó Diego el 18/11/2026.

| Fase | Estado |
| --- | --- |
| 1 — Sesión en el cliente de la API: [`lib/session.ts`](../uis/backoffice/lib/session.ts) (token en `localStorage`, caducidad leída del JWT, aviso entre pestañas) y [`lib/api.ts`](../uis/backoffice/lib/api.ts), que pone `Authorization: Bearer` en toda llamada a `services/api` y cierra la sesión ante un `401` | ✅ |
| 2 — Grupos de rutas: las vistas internas pasan a `app/(protected)/` y las de acceso, a `app/(auth)/`, con un layout raíz común. El movimiento va en su propio commit | ✅ |
| 3 — `/login` y `/register`: errores bajo cada campo; `POST /users` con nombre, teléfono y dirección opcionales y login automático después; email repetido como error del campo email. 31 comprobaciones en el navegador | ✅ |
| 4 — [`AuthGuard`](../uis/backoffice/components/AuthGuard.tsx) y [`GuestGuard`](../uis/backoffice/components/GuestGuard.tsx): sin sesión, `/login?next=…`; con sesión, fuera de `/login`; cerrar sesión; aviso cuando la sesión se cierra por un `401`, por caducidad o desde otra pestaña; `next` validado contra redirecciones abiertas. 29 comprobaciones | ✅ |
| 5 — [`/account/profile`](../uis/backoffice/components/ProfileForm.tsx): datos de `GET /auth/me`, edición con `PUT /profiles/me` enviando solo lo que cambia, y el menú de sesión se actualiza sin recargar. 25 comprobaciones | ✅ |
| 6 — Verificación de extremo a extremo contra la API real: las 9 vistas protegidas con y sin sesión, registro, perfil, cerrar sesión, login fallido y `401`; `uis/website/` sin cambios frente a `main` y funcionando. 55/55 | ✅ |
| 7 — Cierre: banco de memoria, READMEs, ficha en la biblioteca y PR hacia `main`: [#9](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/9), abierta el 18/11/2026 para la evaluación del campus, con las 9 vistas protegidas y la web pública sin cambios. Fusionada en `main` el 02/12/2026 | ✅ |

**Solo se protege el backoffice.** Es la única aplicación Next.js del monorepo y la única que llama a la API propia. `uis/website/` es pública por enunciado, y `uis/talent-lab/` es un banco de pruebas estático de `talent-core`: no llama a ninguna API ni muestra datos de personas.

## Recuperación y cambio de contraseña (AUTH-03) — entregado (#10)

Rama `feature/password-reset`, **apilada sobre `feature/auth-frontend`** (PR #9 abierta): necesita el `/login` del backoffice. Proyecto «La Pieza Que Faltaba: Flujo de Restablecimiento de Contraseña», ticket **AUTH-03**: `POST /auth/forgot-password`, `/auth/reset-password` y `/auth/change-password`, y sus tres pantallas en el backoffice. El enunciado no está en `docs/contexts/`: lo pegó Diego el 18/11/2026.

**Decisiones de Diego (18/11/2026):** Resend como servicio de correo, y los tres extras opcionales: email en HTML, *rate limiting* por cuenta y hora, y registro de auditoría.

| Fase | Estado |
| --- | --- |
| 1 — Configuración: API key de Resend, remitente, URL del backoffice, caducidad del enlace (15–60 min) y solicitudes por hora en [`config.py`](../services/api/app/config.py) y [`.env.example`](../services/api/.env.example). Sin API key la API arranca y el enlace va al log. 199 pruebas | ✅ |
| 2 — Tokens de restablecimiento: dominio [`password_resets/`](../services/api/app/domains/password_resets/). Token aleatorio de 256 bits; en TinyDB solo su SHA-256, la caducidad y cuándo se usó. Pedir otro anula el anterior; usarlo dos veces, caducado o inventado da el mismo error (el motivo, aparte, para la auditoría). De dos usos simultáneos solo gana uno. 215 pruebas | ✅ |
| 3 — Envío de correo: [`mailer.py`](../services/api/app/mailer.py) (Resend con `urllib`, sin SDK; sin API key, el email va al log y la API arranca igual; los errores nunca llevan la clave) y [`emails.py`](../services/api/app/domains/password_resets/emails.py) (HTML de tablas y estilos en línea, 480 px, botón y enlace en texto, más versión en texto). Prueba real: `python -m app.mailer <email>`. 231 pruebas | ✅ |
| 4 — Rutas: [`password_resets/router.py`](../services/api/app/domains/password_resets/router.py). `forgot-password` responde siempre lo mismo y busca y envía en segundo plano (ni el texto ni el tiempo delatan qué emails existen). `reset-password` da `400` con un enlace usado, caducado o inventado. `change-password` pide la actual y devuelve un token nuevo. Cambiar la contraseña por cualquier vía cierra las demás sesiones (`password_changed_at`). 257 pruebas | ✅ |
| 5 — *Rate limiting* y registro de auditoría: tabla `audit` en `password_resets.json`. Una entrada por solicitud a las tres rutas (evento, IP, `user_id`, motivo). Como mucho 3 enlaces por **cuenta** y hora; la cuarta solicitud recibe el mismo `200` y no sale email. La auditoría hace de contador, y contar y anotar van en el mismo cerrojo. Decisión de Diego (18/11/2026): `user_id` y nunca el email, IP completa, se borra a los 90 días. 279 pruebas | ✅ |
| 6 — Pantallas sin sesión en el [backoffice](../uis/backoffice/): enlace «¿Olvidaste tu contraseña?» en `/login`; `/forgot-password` con el mensaje fijo del ticket y el formulario desactivado tras enviar (solo un fallo de red o de la API sale como error); `/reset-password?token=` con confirmación local, `no-referrer`, éxito a `/login?reason=password-reset` con `replace`, y con enlace no válido el error de la API y «Pedir un enlace nuevo». Ambas estáticas y detrás de `GuestGuard`. Prueba en el navegador con Playwright contra la API real: 26/26 comprobaciones | ✅ |
| 7 — `/account/change-password` en el backoffice, enlazada desde Mi perfil (el menú sigue marcando «Mi perfil»). Confirmación, longitud y «distinta de la actual» se comprueban antes de llamar a la API. Con la actual incorrecta, el mensaje de la API bajo el campo y la sesión intacta. Si sale bien, `lib/api.ts` guarda el token nuevo y se sigue dentro; las demás sesiones acaban en `/login` con «Tu sesión se ha cerrado». Prueba en el navegador con Playwright contra la API real, con una segunda sesión como «otro equipo»: 20/20 comprobaciones | ✅ |
| 8 — Verificación de extremo a extremo con un email real (18/11/2026). Clave de Resend propia del entorno local (`nexova-api-local`), solo *Sending access*: envía, y listar dominios da `401 restricted_api_key`; la de acceso completo que crea el alta de Resend, borrada. Diego hizo el recorrido en el navegador con la API real y bases temporales: alta, «¿Olvidaste tu contraseña?», el email llegó a la bandeja de entrada (no a spam), contraseña nueva, `/login` con la nueva; el mismo enlace otra vez da el error de enlace no válido. La auditoría lo anotó todo, incluido un primer intento con una errata en el email (`unknown_account`, sin envío). Ni la clave ni nada con forma de clave en el historial (gitleaks), los archivos versionados, el log ni el build del backoffice | ✅ |
| 9 — Cierre (19/11/2026): los logs `nexova.*` salen en la consola desde `INFO`, para ver también cuándo un email sale bien; captura del email con el token tapado en [`docs/screenshots/`](../docs/screenshots/); «avisar del enlace gastado al abrirlo» anotado como posible mejora en el [README del backoffice](../uis/backoffice/README.md); banco de memoria ([`techContext.md`](./techContext.md): decisión de email transaccional); ficha en la biblioteca y PR hacia `main`: [#10](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/10), abierta el 19/11/2026 para la evaluación del campus. Apilada sobre #9: hasta que se fusione, su diff incluye los commits de AUTH-02. Fusionada en `main` el 02/12/2026 | ✅ |

## Gestor de incidencias centralizado — entregado (#11)

Rama `feature/incident-manager`, **apilada sobre `feature/password-reset`** (PR #10 abierta): las rutas nuevas llevan el candado de AUTH-01 y las pantallas necesitan la sesión de AUTH-02. Especificación: [`centralized-incident-manager.es.md`](../docs/contexts/proyectos/centralized-incident-manager.es.md). Un solo sitio para las incidencias que hoy llegan por email, Slack o de viva voz. Lo piden Sergio Molina (CTO), Roberto Díaz (Customer Support Lead) y Laura Mendoza (CEO).

**Decisiones de Diego (19/11/2026):** el gestor guarda en su propio fichero de TinyDB, aparte del analizador; el vocabulario del briefing vive en `packages/shared/incident-analysis/`, que pasa a `packages/shared/` para que lo usen el seed y la API; etiquetas de estados, categorías y orígenes aprobadas; interfaz solo en español.

| Fase | Estado |
| --- | --- |
| 1 — `incident-analysis` se mueve a [`packages/shared/`](../packages/shared/incident-analysis/) (en su propio commit) y gana el vocabulario del gestor, [`catalog.py`](../packages/shared/incident-analysis/incident_analysis/catalog.py), y la transformación de una fila del CSV en incidencia, [`seeding.py`](../packages/shared/incident-analysis/incident_analysis/seeding.py). 76 pruebas | ✅ |
| 2 — Modelo `Incident` y su repositorio: [`database.py`](../services/api/app/domains/incidents/database.py), TinyDB en `storage/incidents.json` con las tablas `incidents` y `seed_imports`. `id` UUID, toda incidencia nace `open`, y el cambio de estado solo se escribe si nadie lo cambió antes | ✅ |
| 3 — Seed: [`scripts/seed_incidents.py`](../scripts/seed_incidents.py) carga las 96 filas válidas del CSV del analizador. Repetirlo no duplica (`seed_imports` recuerda qué `ticket_id` entró) | ✅ |
| 4 — Rutas en [`router.py`](../services/api/app/domains/incidents/router.py): `POST`, `GET` con filtros combinables, `GET /{id}`, `PATCH /{id}/status` y `GET /summary`. `400` con el campo y un `code`, `404`, `409` para un cambio que no permite el ciclo de vida, y `500` en JSON con las cabeceras de CORS. 355 pruebas | ✅ |
| 5 — Alta en `/incidents/new` ([`IncidentForm`](../uis/backoffice/components/IncidentForm.tsx)): errores bajo cada campo, escritos a partir del `code` de la API, y ayuda literal del briefing en categoría y origen | ✅ |
| 6 — Lista en `/incidents` ([`IncidentManagerList`](../uis/backoffice/components/IncidentManagerList.tsx)): filtros en la URL, botón «Solo incumplimientos de SLA», estados de carga, error con «Reintentar» y vacío, y cambio de estado optimista que vuelve atrás si la API lo rechaza. El analizador se mueve a `/incidents/analyze` | ✅ |
| 7 — Panel de resumen ([`IncidentSummaryPanel`](../uis/backoffice/components/IncidentSummaryPanel.tsx)): totales por estado, incumplimientos de SLA y reparto por sede, origen y categoría. Carga aparte de la lista: si `/summary` falla, un aviso y la lista sigue. Se vuelve a pedir tras cada cambio de estado confirmado | ✅ |
| 8 — Verificación y cierre (20/11/2026): Playwright contra la API real, 22/22 comprobaciones (alta desde el formulario, filtros, SLA, `PATCH` real con el resumen al día, `409` simulado que devuelve la fila a «Abierta», `/summary` y la lista caídos con «Reintentar»); capturas en [`docs/screenshots/`](../docs/screenshots/); banco de memoria; ficha en la biblioteca y PR hacia `feature/password-reset`: [#11](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/11), abierta el 20/11/2026 y entregada en 4Geeks esa misma noche, del 19 al 20/11, para la evaluación del campus. Apilada sobre #10: hasta que se fusione, su diff incluye los commits de AUTH-02 y AUTH-03. Fusionada en `main` el 02/12/2026 | ✅ |

## Auditoría de gestión de errores — entregada (#12)

Rama `feature/error-handling-audit`, **apilada sobre `feature/incident-manager`** (PR #11 abierta): audita todo lo construido, incluido lo que aún está en revisión. Proyecto «Gestión de Errores»: auditar el repositorio y aplicar una estrategia de errores coherente en frontend, backend y scripts, sin funcionalidades nuevas ni refactorizaciones ajenas. El enunciado lo pegó Diego el 20/11/2026. Informe y estado de cada hallazgo: [`ERROR_HANDLING_AUDIT.md`](../docs/ERROR_HANDLING_AUDIT.md).

| Fase | Estado |
| --- | --- |
| 1 — Auditoría: tres revisores en paralelo con el prompt del enunciado, hallazgos altos comprobados a mano. 25 hallazgos (B1–B7, F1–F12, S1–S6) y lo que queda fuera de alcance, con el motivo | ✅ |
| 2 — API: `422` sin `input` (B1), configuración sin el valor (B2), cortes de conexión con Resend (B3), `503` de almacenamiento (B6) y solo código y tipo de Resend en el log (B7); S5 en el mismo archivo. B4 y B5 ya estaban cubiertos. 368 pruebas | ✅ |
| 3 — Scripts: `sync_contexts.py` cuenta los fallos y sale con `1` (S1), `seed` y `create-admin` sin trazas y Ctrl+C limpio (S2, S4), `OSError` en lectura, escritura y base de datos (S3), comprobaciones en `pandas_clean.py` (S6). 375 pruebas | ✅ |
| 4 — Base del backoffice: `error.tsx`, `global-error.tsx` y `not-found.tsx` en español con «Reintentar» y enlace al panel (F1), JSON ilegible (F3), textos por código sin el número (F6), la configuración que falta solo a la consola de desarrollo (F7), `localStorage` lleno o bloqueado (F12). Typecheck, lint y build en verde | ✅ |
| 5 — Pantallas del backoffice: «Reintentar» en candidaturas, resumen del proceso, proveedores, notas y perfil (F5); `?.` y valores por defecto en hooks, listas, ficha y paneles de incidencias (F2, F4, F9); mensajes propios en el formulario de candidatura (F8); `finally` en login, registro y nueva contraseña sin perder el bloqueo tras un envío correcto (F10); enlace «Mi cuenta» si `getMe` falla (F11). Typecheck, lint y build en verde | ✅ |
| 6 — Verificación y cierre (20/11/2026): 375 pruebas, typecheck, lint y build en verde; skill de etiquetas sin hallazgos; Playwright fuera del repo contra una API aislada, 13/13 escenarios de error (red caída, `404`, carga lenta, «Reintentar» que recupera, 404 de ruta), capturas `error-handling-*` en [`docs/screenshots/`](../docs/screenshots/); estrategia por capa en [`techContext.md`](./techContext.md); ficha en la biblioteca y PR hacia `feature/incident-manager`: [#12](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/12), abierta el 20/11/2026. Apilada sobre #11: hasta que se fusione, su diff incluye los commits del gestor de incidencias. Fusionada en `main` el 02/12/2026 | ✅ |

## Auditoría de serialización de la API — pendiente de aprobación

Rama `feature/serialization-audit`, salida de `main`: no necesita nada de las PRs #16 y #17, que siguen abiertas. El enunciado lo pegó Diego el 23/12/2026. PR hacia `main` con el título literal `feat: serialization audit and implementation`. Todo el detalle, en [`docs/serialization-audit.md`](../docs/serialization-audit.md).

| Fase | Estado |
| --- | --- |
| 1 — Auditoría de los 31 endpoints: 10 ya serializados, 21 a medias, ninguno sin serializar. Payload objetivo y decisión por cada relación | ✅ |
| 2 — Implementación: schemas de salida separados de los que se guardan, `response_model` en todos, registro sin email, listados ajustados y órdenes con el activo en plano. Tipos del backoffice a la vez | ✅ |
| 3 — Verificación (23/12/2026): 425 pruebas, los 31 endpoints comprobados campo a campo contra la API en marcha, cuatro desde `/docs` con captura (`serialization-docs-*` en [`docs/screenshots/`](../docs/screenshots/)) y el backoffice recorrido, también escribiendo. PR hacia `main` y ficha en la biblioteca. Se fusiona cuando 4Geeks la apruebe | ✅ |

## Rama `integration/pending-reviews`

Junta las PRs #16, #17 y #18, que siguen abiertas, con sus conflictos ya resueltos. No tiene PR ni se entrega: es la base del siguiente proyecto, porque la #18 salió de `main` y no contenía las otras dos. Cómo se encadenan los proyectos, en el punto 9 de [`AGENTS.md`](../AGENTS.md).

## Optimización de rendimiento: caché — entregado (#19)

Rama `feature/caching-optimisation`, que sale de `integration/pending-reviews`. El informe es [`CACHING_REPORT.md`](../CACHING_REPORT.md).

- [x] **Medir:** middleware `api.timing`, seeder de volumen, medición de antes y tabla con los 31 endpoints.
- [x] **API:** caché con TTL e invalidación en `GET /api/incidents/summary` (39 → 1,8 ms) y `GET /inventory/products` (23,5 → 3,3 ms).
- [x] **Backoffice:** `React.lazy` en el informe del CSV (−4,6 KB) y el formulario de tarifa (−0,4 KB), y `useMemo` + `memo` en la tabla de incidencias (filtrar: 244 → 60 ms; cambiar un estado: 379 → 3 ms, con 5.000 filas).
- [x] **Cierre:** informe completo, ficha en la biblioteca y PR hacia `main`: [#19](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/19), abierta el 24/12/2026. Incluye las #16, #17 y #18 mientras sigan abiertas.

## Plan de telemetría — entregado (#20), sin instrumentar

Rama `feature/telemetry-plan`, que sale de `feature/caching-optimisation`. Proyecto «Diseño del plan de telemetría de tu compañía»; el contexto es [`06a-telemetry.es.md`](../docs/contexts/06a-telemetry.es.md). **Solo documentación: no hay ningún evento capturado todavía.**

- [x] **Descubrimiento:** flujo de inventario, catálogo de 27 eventos y vocabulario del BRIEFING llevado al código.
- [x] **Esquemas:** sobre común y propiedades de cada evento, en [`telemetry-plan.md`](../docs/telemetry/telemetry-plan.md) y en [`event-schemas.json`](../docs/telemetry/event-schemas.json), con un ejemplo válido de cada uno.
- [x] **Entrega y riesgos:** 8 eventos en stream y 19 en batch, 7 que no se pueden perder, límites de frecuencia, exclusiones y plazos de conservación aprobados por Diego.
- [x] **Cierre:** PR hacia `main`: [#20](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/20), abierta el 24/12/2026. Incluye las #16 a #19 mientras sigan abiertas.

## Captura de telemetría — terminada, en revisión

Rama `feature/telemetry-capture`, que sale de `feature/telemetry-plan`. Proyecto «Telemetría de tu compañía – Captura en el frontend».

- [x] **Stub:** `POST /telemetry/events` valida el sobre, lo apunta en el log y responde `{"received": N}`, sin guardar. `TELEMETRY_ENDPOINT` declarada en la API.
- [x] **Servicio:** [`lib/telemetry.ts`](../uis/backoffice/lib/telemetry.ts), con `track()` como única entrada. Lotes de 10 s o 20 eventos, `sendBeacon` y tres reintentos, comprobado en Chrome.
- [x] **Instrumentación:** 15 eventos, con los 5 obligatorios y el piso técnico; dónde se captura cada uno, en el [README del backoffice](../uis/backoffice/README.md#telemetría-qué-se-captura-y-dónde). Recorrido en Chrome: 109 eventos en 24 lotes, todos con 200, válidos contra el esquema y sin datos personales. 466 pruebas en la API.
- [x] **Base de datos de Supabase:** ejecutados [`001`](../services/api/sql/001_telemetry_inventory_columns.sql) y [`002`](../services/api/sql/002_telemetry_inventory_values.sql). Comprobado en Supabase el 24/12/2026.
- [x] **Adicional:** `web_vital_recorded` (CLS e INP con su pantalla), `login_succeeded` y `login_failed` con su motivo. En total, 18 eventos instrumentados; el plan pasa de 27 a 28. Recorrido en Chrome: 25 eventos en 8 lotes, todos con 200, válidos y sin datos personales.
- [x] **Captura de Network:** [cabeceras](../docs/screenshots/backoffice-telemetry-network-200.png), [lote](../docs/screenshots/backoffice-telemetry-network-payload.png) y [respuesta](../docs/screenshots/backoffice-telemetry-network-response.png).
- [x] **Contenedores:** las dos imágenes construidas y probadas con una base de datos desechable: el lote llega a la API a través del proxy del backoffice.
- [x] **Cierre:** PR hacia `main`: [#21](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/21), abierta el 24/12/2026. Incluye las #16 a #20 mientras sigan abiertas.
- [x] **Producción:** desplegado en el VPS el 24/12/2026, entonces en la rama `feature/telemetry-capture`, con la telemetría activa. Comprobado desde fuera: la web y el login responden y el lote llega a la API a través del proxy. Imágenes anteriores guardadas allí como `nexova-uis:pre-telemetria` y `nexova-api:pre-telemetria`.

## Almacenamiento de telemetría — terminado, en revisión

Rama `feature/telemetry-storage`, que sale de `feature/telemetry-capture`. Proyecto «Telemetría de tu compañía – Almacenamiento».

- [x] **Tabla:** `telemetry_events` creada en Supabase, con ocho columnas y los índices de `timestamp`, `event_type` y `tags` (GIN). [Modelo](../services/api/app/domains/telemetry/models.py) y [`003`](../services/api/sql/003_telemetry_events.sql). El enunciado llegó sin la tabla de columnas: nombra cuatro, y Diego aprobó las otras cuatro el 24/12/2026.
- [x] **Ruta:** `POST /telemetry/events` valida evento a evento, guarda los válidos en un solo INSERT y responde `received`, `stored` y `rejected`. Probada también en un Postgres 16 local. `TelemetryEvent` y el backoffice, sin cambios.
- [x] **Recorrido completo** en Chrome contra los contenedores: entrada, salida, salida rechazada y fallo de login, con sus filas en Supabase (80 eventos, 2 de ellos del lote mixto a mano: `received` 5, `stored` 2, `rejected` 3). 480 pruebas en la API. Para ver eventos de órdenes hay que usar un material con categoría: el de oficina queda fuera de las métricas (R1 del plan).
- [x] **Cierre:** PR hacia `main`: [#22](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/22), abierta el 26/12/2026. Incluye las #16 a #21 mientras sigan abiertas.
- [x] **Producción:** desplegado en el VPS el 27/12/2026, junto con el reporte técnico. Los eventos de allí se guardan en el mismo Supabase que los de desarrollo.

## Reporte técnico de telemetría — terminado, en revisión

Rama `feature/telemetry-report`, que sale de `feature/telemetry-storage`. Proyecto «Telemetría de tu compañía – Reporte técnico».

- [x] **Análisis:** [`services/telemetry/analysis.py`](../services/telemetry/analysis.py), con `events_per_day`, `error_rate_by_type` y `page_load_by_route`. Probado con los 80 eventos de Supabase. 487 pruebas en la API.
- [x] **Ruta:** `GET /telemetry/report`, solo para administradores, con 7 días por defecto y caché de 60 s. Probada con los 80 eventos de Supabase. 500 pruebas en la API.
- [x] **Adicional:** `auth_failure_rate`, con los eventos `login_failed` y `login_succeeded`. Probada con datos reales. 503 pruebas en la API.
- [x] **Adicional:** página [`/telemetry`](../uis/backoffice/README.md#telemetría-telemetry) en el backoffice, con el período y una tabla por métrica, sin librerías nuevas. Comprobada en Chromium con el informe real de Supabase y respuestas simuladas de 403, vacío y error. Falta verla con un login real de administrador.
- [x] **Muestra real:** 142 eventos del 24/12 y del 26/12/2026 (días UTC). La respuesta de la ruta está en la descripción de la PR.
- [x] **Cierre:** PR hacia `main`: [#23](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/23), abierta el 27/12/2026. Incluye las #16 a #22 mientras sigan abiertas.
- [x] **Producción:** desplegado en el VPS el 27/12/2026, que ahora sigue la rama `feature/telemetry-report`. Comprobado: la web, el login y `/telemetry` responden, la ruta del informe da 401 sin sesión y el informe se calcula allí con los eventos reales. Imágenes anteriores guardadas allí como `nexova-uis:pre-reporte` y `nexova-api:pre-reporte`.

## Pipeline de desempeño de negocio, parte 1 de 3 — diseño terminado, en revisión

Rama `feature/business-pipeline-design`, que sale de `feature/telemetry-report`. Solo diseño: no hay código, tablas ni dependencias nuevas.

- [x] **Contexto:** el apéndice de [`CONTEXT.md`](../CONTEXT.md) es ahora el briefing 06b, copiado sin cambios.
- [x] **Diseño:** [`PIPELINE_DESIGN.md`](../data/pipelines/PIPELINE_DESIGN.md), con estado actual, extracción, diagrama, idempotencia, registro de corridas, Prefect, endpoints y preguntas guía. El SQL se probó en un Postgres 16 desechable, no en Supabase.

## Pipeline de desempeño de negocio, parte 2 de 3 — implementado, en revisión

Rama `feature/business-pipeline`, que sale de `feature/business-pipeline-design`.

- [x] **Pipeline:** [`pipeline.py`](../data/pipelines/pipeline.py), dos flows y siete tasks de Prefect, con reintentos, caché de 1 hora en la transformación, carga idempotente y registro en `reporting.pipeline_runs`. Tablas creadas en Supabase con [`001_reporting.sql`](../data/pipelines/sql/001_reporting.sql).
- [x] **Rutas:** las tres de [`services/reporting/`](../services/reporting/README.md), solo para administradores. 514 pruebas en la API. Recorrido completo probado en contenedores con un Postgres de prueba: 200, 202, 404, 409 y 503.
- [x] **Primera corrida en Supabase:** `completed`, semana del 14/12/2026, 0 filas porque los eventos de telemetría empiezan en la semana del 21/12.
- [x] **Cierre:** PR hacia `main`: [#25](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/25), abierta el 27/12/2026. Incluye las #16 a #24 mientras sigan abiertas.
- [ ] **Corrida con filas reales:** la semana del 21/12 cierra el 28/12/2026 a las 00:00 UTC. Basta con repetir el comando.
- [x] **Decidido (27/12/2026):** no se activa en el VPS actual, con 241 MiB disponibles de los 400 que necesita: se lanza a mano. Los avisos, solo en la página del reporte. El correo y el usuario de base de datos propio se harán al activar el horario en un servidor mayor. Detalle en [`PIPELINE_DESIGN.md`](../data/pipelines/PIPELINE_DESIGN.md), secciones 4.5 y 4.6.

## Pipeline de desempeño de negocio, parte 3 de 3 — implementado, en revisión

Rama `feature/business-pipeline-subflows`, que sale de `feature/business-pipeline`.

- [x] **Subflows:** uno por etapa, con las mismas cifras que antes con 6.000 eventos de prueba.
- [x] **Pruebas:** 25 en [`test_pipeline.py`](../tests/pipelines/test_pipeline.py), en memoria, con los KPIs contrastados con el briefing.
- [x] **Reporte:** página [`/reporting`](../uis/backoffice/README.md#reporte-semanal-reporting), solo para administradores. Comprobada en Chromium con datos de prueba, en escritorio y en móvil. Falta verla con filas reales.
- [x] **Adicional:** aviso en la página si la última corrida falló.
- [x] **Cierre:** PR hacia `main`: [#26](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/26), abierta el 27/12/2026. Incluye las #16 a #25 mientras sigan abiertas.
- [x] **Horario:** `--serve` probado en contenedores tras dividir el flow, con una corrida a mano y otra del horario, las dos completadas.
- [x] **Decidido (27/12/2026):** los nombres visibles de los programas se quedan como están: «Incorporación», «Liderazgo básico» y «Ventas B2B».

## Procesos en segundo plano (DEV-53) — implementado, en revisión

Proceso nocturno que exporta a CSV la telemetría del día anterior, lanza el pipeline y lo anota en `job_runs`. Rama `feature/nightly-export-job`, que sale de `feature/business-pipeline-subflows`.

| Fase | Estado |
| --- | --- |
| 1. Tabla `job_runs` y módulo [`services/job_runner/`](../services/job_runner/) | ✅ SQL ejecutado en Supabase (27/12) |
| 2. [`scripts/nightly_export.py`](../scripts/nightly_export.py) | ✅ Probado con un Postgres desechable |
| 3. Demostrar bloqueo, repetición y fallos | ✅ [`test_nightly_export_runs.py`](../tests/scripts/test_nightly_export_runs.py), con un pipeline falso |
| 4. Disparador: servicio `scheduler` de Docker Compose, a las 02:00 UTC | ✅ Primera ejecución contra Supabase el 27/12, lanzada a mano dentro del contenedor: día 2026-12-26, 70 eventos, `completed` en 16 s. La segunda copia se canceló y la repetición se omitió. Apagado en el VPS |
| 5. Documentación y PR | ✅ [#27](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/27), abierta el 27/12/2026 con la etiqueta `cronjob`. Incluye las #16 a #26 mientras sigan abiertas |

El servicio `scheduler` queda apagado también en local (decisión de Diego, 27/12/2026). Pendiente: ninguna noche real ha pasado todavía, y nada borra los CSV a los 90 días.

## Colas de mensajes y tareas asíncronas (DEV-55) — implementado, en revisión

El reporte semanal pasa a calcularse en un worker de Celery. Rama `feature/async-tasks`, que sale de `feature/nightly-export-job`.

| Fase | Estado |
| --- | --- |
| 0. Medir y elegir la operación | ✅ Reporte semanal: 15-17 s con un Postgres casi vacío |
| 1. Redis, Celery, worker y Flower en Docker | ✅ El worker conecta, sigue vivo con la API parada y un mensaje sobrevive a un reinicio de Redis |
| 2. Tarea, `202` con `task_id` y `GET /tasks/{task_id}` | ✅ El `POST` tarda 3 ms de mediana y la tarea termina aunque se pare la API. Probado con Postgres y Redis desechables, no con Supabase |
| 3. Reintentos, cola de fallidas, límites y logs | ✅ Probado con Postgres y Redis desechables: recuperación al segundo intento, cuatro fallos hasta la tabla, base de datos caída y parada del worker a mitad. [`001_failed_tasks.sql`](../services/task_queue/sql/001_failed_tasks.sql) ejecutado en Supabase y comprobado (28/12) |
| 4. Demostración, documentación y PR | ✅ Una tarea recuperada, una completada y una en la tabla de fallidas, con [captura de Flower](../services/task_queue/capturas/flower-tareas.png). [#28](https://github.com/DiegoFuentesLamoneda/ai-engineering-company-project-monorepo/pull/28), abierta el 28/12/2026 con la etiqueta `async-tasks`. Incluye las #16 a #27 mientras sigan abiertas |

La cola todavía no ha ejecutado ningún reporte contra la Supabase real, y está apagada en el VPS por memoria.

## Próximo

RAG sobre la base de candidatos (7), memoria y harness de agentes (8), workflows agénticos (9) y tiempo real (10).

**Qué proyecto toca lo marca la web de 4Geeks**, y Diego pega el enunciado al empezar. Que un contexto esté en `docs/contexts/` no lo convierte en el siguiente.

**Fusión de las PRs #9, #10, #11 y #12 — 02/12/2026:** aprobadas las cuatro en 4Geeks, se fusionaron en `main` en orden y con *merge commit*, como el 18/11. No queda ninguna PR abierta, así que la rama del siguiente proyecto sale de `main`.

## Deuda técnica y decisiones aplazadas

| Asunto | Estado |
| --- | --- |
| **Datos que faltan en el inventario para la telemetría** | Hechos en el código (`product_category`, `programme_id`, `min_stock` y `unit_cost`). Scripts de [`services/api/sql/`](../services/api/sql/) ya ejecutados en Supabase. Los colores del stock siguen con la constante de la interfaz, no con `min_stock` |
| **Infraestructura que pide el plan de telemetría** | La ruta ya guarda los eventos. Sin implementar: límite de frecuencia y de tamaño, validación de los valores de `properties`, borrado al vencer la conservación, cola en disco, cabeceras `X-Request-ID` y `X-Session-ID` (también en CORS) y la clave secreta de `account_hash`, que solo hará falta si la API emite también `login_failed`. Antes de activarla hay que informar a la plantilla. Detalle en [`telemetry-plan.md`](../docs/telemetry/telemetry-plan.md) |
| **El login no limita los intentos** | Detectado al diseñar la telemetría. `login_failed` avisará de una ráfaga, pero no la frena, y solo ve los intentos hechos desde el formulario: un ataque directo a la API no deja evento |
| **Port del scoring a Python** | Abierto desde el hito 5. `talent-core` es TypeScript y FastAPI no puede importarlo. Se reimplementará dentro del dominio `recruitment` usando sus 112 pruebas como especificación. Hasta que el port esté completo, la lógica vive en dos lenguajes: riesgo de divergencia documentado en [`ARCHITECTURE_PROPOSAL.md`](../docs/ARCHITECTURE_PROPOSAL.md) §8 |
| **Versionado de la API** | Aplazado. Se despliega sin prefijo de versión porque el ticket NXV-0201 exige las rutas literalmente bajo `/inventory`. Se introduce `/api/v1` cuando exista el primer consumidor externo |
| **Migraciones con Alembic** | Aplazado. Desde el inventario hay Postgres, pero `create_all` solo crea las tablas que faltan: no añade una columna a una tabla existente. Hoy basta con borrar las tablas y volver a sembrar. Alembic entra cuando haya datos que no se puedan perder |
| **npm workspaces** | Aplazado. Cada proyecto se instala por separado. Se reevalúa cuando dos aplicaciones consuman el mismo paquete a la vez |
| **`packages/shared/`** | Viene de la plantilla y está prácticamente vacío. Decidir si se usa o se retira cuando haya tipos que compartir de verdad |
| **Ambigüedad en `CONTEXT.md`** | El responsable de Ventas aparece con dos nombres distintos. Sin resolver — ver [`projectbrief.md`](./projectbrief.md). Bloqueará el dominio de ventas cuando llegue |
| **Regla de ramas desfasada** | [`AGENTS.md`](../AGENTS.md) §9 y [`.agents/rules/commits-y-entrega.md`](../.agents/rules/commits-y-entrega.md) siguen diciendo que cada rama sale de la del hito anterior. En la práctica, una rama sale de `main` si lo anterior ya está fusionado (AUTH-02) y se apila solo cuando necesita código de una PR abierta (#7 y #8). Pendiente de corregir en esos dos archivos, en un commit propio |
| **Remitente de pruebas de Resend** | El email sale de `onboarding@resend.dev`, que solo entrega al email con el que se creó la cuenta de Resend. Para que llegue a cualquier persona de Nexova hace falta verificar un dominio propio en Resend (registros DNS) y cambiar `NEXOVA_API_EMAIL_FROM`, con una clave propia de ese entorno. Se hace al desplegar |
| **"El último análisis" en memoria** | `GET /api/incidents/results/export` exporta el último análisis del proceso: se pierde al reiniciar, es común a todos los usuarios y no funciona con varios workers. Solución prevista: un `analysis_id` en la respuesta del `POST`. Cambia el contrato del enunciado, así que se aplaza hasta que haya más de un usuario |
| **Pruebas automáticas de las rutas HTTP** | Resuelto con AUTH-01: [`tests/http_client.py`](../services/api/tests/http_client.py) prueba las rutas por ASGI, sin `httpx`. El frontend se prueba con scripts de Playwright fuera del repositorio: no hay pruebas automáticas del backoffice en la CI más allá de typecheck, lint y build |
| **Antigüedad de las incidencias abiertas** | Laura Mendoza quiere saber «cuánto tiempo llevan sin resolver». La lista muestra cuándo se registró cada una, pero el resumen no calcula antigüedades ni tiempos de resolución, porque el contrato de `/summary` del enunciado no los incluye. Es la siguiente mejora natural del gestor, junto a asignar responsable al pasar a «En curso» |
| **Inventario sin pantalla en el backoffice** | Resuelto con la interfaz de inventario (5c): activos, entradas, salidas e historial en `/inventory/…`. Queda fuera el alta de activos (`POST /inventory/products`), que el enunciado no pide: hoy los activos nuevos se crean desde `/docs` |
| **Supabase en plan gratuito** | El proyecto se pausa tras una semana sin uso y la API no arranca hasta reactivarlo desde el panel (*Restore*). Antes de una demo o una evaluación, comprobar que está activo. En producción, plan de pago o Postgres propio |
| **Un solo Supabase para desarrollo y producción** | El stack del VPS usa el mismo proyecto de Supabase que el portátil: el inventario es el mismo en los dos entornos. Lo correcto es un proyecto (o una base) por entorno |
| **Imágenes construidas en el VPS** | `next build` corre en el servidor (1 vCPU, tira de swap). Siguiente paso: construir en CI y publicar en un registro. La imagen de interfaces de producción lleva también las dependencias de desarrollo (~900 MB); `output: "standalone"` la reduciría |
| **Dependencia de una API mock compartida** | Los datos los escriben también otros alumnos. Ninguna funcionalidad puede asumir que un registro concreto sigue existiendo. El backend propio **no la envuelve**: convivirán |
