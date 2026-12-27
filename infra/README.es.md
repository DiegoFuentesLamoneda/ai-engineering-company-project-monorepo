# Carpeta `infra`

Esta carpeta contiene las **configuraciones de infraestructura** para el monorepo (por ejemplo: Dockerfiles, scripts de Terraform, manifiestos de despliegue, configuraciones de Nginx, etc.).

- **Propósito principal**: centralizar la definición de la infraestructura necesaria para ejecutar las aplicaciones y servicios de la compañía.
- **Recomendación**: documenta cómo aprovisionar y desplegar la infraestructura.

---

## Docker: desarrollo y producción (ticket infra-40)

Todo Nexova arranca con un solo comando, igual en cualquier máquina del equipo y en el servidor de producción. El entorno queda definido en código, versionado junto al proyecto.

### Archivos

| Archivo | Qué es |
| --- | --- |
| [`docker-compose.yml`](../docker-compose.yml) | Entorno de **desarrollo**: `uis` y `api`, con recarga en caliente, y la cola de tareas: `redis`, `worker` y `flower` |
| [`docker-compose.prod.yml`](../docker-compose.prod.yml) | Lo que cambia en **producción**. Se aplica encima del anterior |
| [`uis/Dockerfile`](../uis/Dockerfile) · [`uis/start.sh`](../uis/start.sh) | Contenedor de interfaces: el sitio web en el 3000 y el backoffice en el 3001. Tiene dos destinos de build, `dev` y `prod` |
| [`data/pipelines/Dockerfile`](../data/pipelines/Dockerfile) | Contenedor de Prefect y del pipeline de negocio: Python 3.13. Tiene dos destinos: `pipeline` y `scheduler`, que añade el proceso nocturno y su cron. Solo con los perfiles `pipeline` y `nightly` |
| [`services/Dockerfile`](../services/Dockerfile) | Contenedor de la API: Python 3.12, `uv` y `uvicorn`. El worker y Flower usan la misma imagen |
| `uis/.dockerignore` · `services/.dockerignore` · `packages/shared/.dockerignore` · `data/pipelines/.dockerignore` | Lo que no entra en cada imagen: dependencias del portátil, secretos, pruebas, logs y datos |
| [`caddy/Caddyfile`](./caddy/Caddyfile) | La puerta de entrada de producción, con HTTPS automático |
| [`.env.example`](../.env.example) | Todas las variables, sin secretos. Se copia a `.env` |

`docker-compose.yml` vive en la raíz y no en `infra/` porque el ticket pide que `docker compose up` funcione **desde la raíz** sin más argumentos.

### Arrancar en local

Requisitos: Docker Desktop (o Docker Engine con Compose v2) en marcha.

```powershell
Copy-Item .env.example .env     # solo la primera vez: rellena los dos secretos
docker compose up               # o `docker compose up -d` para dejarlo en segundo plano
```

Los secretos que hay que rellenar en el `.env` son `NEXOVA_API_JWT_SECRET_KEY` y `NEXOVA_API_DATABASE_URL`. Si falta alguna variable obligatoria, Compose para antes de arrancar y dice cuál.

| URL | Qué |
| --- | --- |
| http://localhost:3000 | Sitio web público |
| http://localhost:3001 | Backoffice |
| http://localhost:8000/docs | API (documentación interactiva) |
| http://localhost:5555 | Flower: estado de la cola de tareas |

**La cola de tareas** (`redis`, `worker` y `flower`) arranca con todo lo demás y ocupa unos 180 MiB en reposo. En el VPS no se activa: allí lleva el perfil `async`. Cómo levantar y detener el worker: [`services/task_queue/`](../services/task_queue/README.md).

**Con el pipeline de negocio:** `docker compose --profile pipeline up --build` arranca dos servicios más, `prefect` y `pipelines`, que calculan el reporte cada lunes. No publican puertos. Ocupan unos 400 MiB. Ver [`data/pipelines/`](../data/pipelines/README.es.md).

**Con el proceso nocturno:** `docker compose --profile nightly up -d --build scheduler` arranca un servicio que exporta la telemetría y lanza el pipeline a las 02:00 UTC. No publica puertos ni necesita el perfil `pipeline`. Llega a unos 690 MiB mientras trabaja: en el VPS no se activa. Ver [`scripts/`](../scripts/README.es.md).

Otros comandos útiles:
- `docker compose ps`: estado de los servicios.
- `docker compose logs -f uis`: los logs de un servicio en directo.
- `docker compose down`: para todo.
- Si cambian dependencias (`package-lock.json`, `requirements.txt`): `docker compose up --build`.

### Qué pasa al guardar un archivo

El código del host entra en cada contenedor con un bind mount, así que no hace falta reconstruir:

| Cambias… | Lo recoge | Se ve en |
| --- | --- | --- |
| `uis/website/*.html` o `src/input.css` | Tailwind en modo watch reescribe `styles.css`; `http-server` sirve sin caché | Recargar el navegador |
| `uis/backoffice/**` | `next dev` | Al momento (Fast Refresh) |
| `services/api/app/**`, `services/telemetry/`, `services/reporting/`, `data/pipelines/business_performance/` o el paquete `incident-analysis` | `uvicorn --reload` | En unos 3 s |

Los `node_modules` y el `.next` de dentro del contenedor no son los del host: los tapan volúmenes anónimos. Los del portátil son de Windows y no funcionarían en Linux.

### Cómo se hablan los servicios

```
navegador ──► :3001 backoffice (uis) ──/nexova-api/*──► http://api:8000 (api)
                     servidor de Next, dentro de la red nexova-net
```

- Los dos servicios comparten la red **`nexova-net`**, con nombre fijo, y se encuentran por **nombre de servicio**. Nunca por `localhost`: dentro de un contenedor, `localhost` es el propio contenedor.
- El navegador no puede resolver el nombre `api`, porque vive fuera de Docker. Por eso el backoffice llama a `/nexova-api/...` en su propio origen (`NEXT_PUBLIC_NEXOVA_API_URL=/nexova-api`). El servidor de Next lo reenvía a `NEXOVA_API_INTERNAL_URL=http://api:8000` con un `rewrite` de [`next.config.ts`](../uis/backoffice/next.config.ts).
- Efectos de ese proxy: no hay CORS, y en producción la API no tiene que estar expuesta a internet.
- **Límite de tamaño:** Next guarda en memoria el cuerpo de lo que pasa por el proxy. El límite está en 200 MB, el mismo que la API, para que quepan los CSV de incidencias de producción.

### Variables de entorno

Todas salen del `.env` de la raíz. En los YAML no hay ningún valor escrito a mano: solo `${VARIABLE}`. Cada servicio declara en su bloque `environment` las que necesita, y solo esas recibe. Los secretos de la API no llegan al contenedor de interfaces.

Fuera de Docker, cada app sigue leyendo su archivo de siempre: `services/api/.env` y `uis/backoffice/.env.local`.

### Producción en el VPS

| | |
| --- | --- |
| Servidor | VPS de DigitalOcean (Ubuntu 22.04, 1 vCPU, 1 GB de RAM y 2 GB de swap), compartido con OpenClaw |
| Sitio web | https://46-101-176-226.sslip.io |
| Backoffice | https://backoffice.46-101-176-226.sslip.io |
| Código | `/opt/nexova`, un clon del repositorio |
| Variables | `/opt/nexova/.env`, con permisos `600` y fuera de Git. Lleva su propio secreto JWT |

Qué cambia `docker-compose.prod.yml` respecto a desarrollo:

| | Desarrollo | Producción |
| --- | --- | --- |
| Interfaces | `next dev` y Tailwind en modo watch | Destino `prod`: `next build` al construir y `next start` al arrancar |
| API | `uvicorn --reload` | `uvicorn` sin recarga |
| Código | Bind mount del host | El de la imagen |
| Datos de TinyDB | Los del portátil (`services/api/storage/`) | Volumen `api-storage`, que sobrevive a cada despliegue |
| Puertos publicados | 3000, 3001 y 8000 | Solo 80 y 443 (Caddy) |
| Reinicio | No | `unless-stopped`: vuelven solos tras un fallo o un reinicio del servidor |

**Caddy** es la única entrada. Pide y renueva solo el certificado de Let's Encrypt, redirige HTTP a HTTPS y reenvía a `uis:3000` y `uis:3001` por nombre de servicio. También fija la caché del sitio web:

| Archivos | `Cache-Control` | Por qué |
| --- | --- | --- |
| Páginas, JavaScript y CSS | `no-cache` | El navegador pregunta siempre; si no han cambiado, recibe un `304` sin contenido. Un despliegue se ve al momento |
| Imágenes (`*.svg`) | `max-age=86400, stale-while-revalidate=604800` | Un día sin preguntar, y una semana más mostrando la copia mientras se actualiza |

Tras cambiar el `Caddyfile`, Caddy no lo recarga solo: `docker compose -f docker-compose.yml -f docker-compose.prod.yml restart caddy`.

Sin dominio propio se usa [sslip.io](https://sslip.io): un DNS público que resuelve `46-101-176-226.sslip.io` a esa IP. El HTTPS no es opcional, porque el backoffice tiene login y datos de personas.

**Desplegar una versión nueva**, por SSH en el VPS:

```bash
cd /opt/nexova
git pull
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
```

**Primer despliegue en un servidor nuevo:**
1. Instalar Docker Engine desde el [repositorio oficial](https://docs.docker.com/engine/install/ubuntu/).
2. Con menos de 2 GB de RAM, añadir swap: `next build` no cabe en 1 GB.
3. Clonar el repo en `/opt/nexova`.
4. Crear `/opt/nexova/.env` a partir de `.env.example`, con permisos `600`, un secreto JWT nuevo y las URLs públicas en `NEXOVA_API_FRONTEND_URL`, `NEXOVA_API_CORS_ORIGINS`, `NEXOVA_WEBSITE_HOST` y `NEXOVA_BACKOFFICE_HOST`.
5. Ejecutar el comando de arriba. Los puertos 80 y 443 tienen que estar abiertos para que Let's Encrypt valide el dominio.

### Limitaciones conocidas

- **El pipeline de negocio no está activado en el VPS.** Necesita unos 400 MiB y quedan 241 disponibles (medido el 27/12/2026). Se lanza a mano hasta tener un servidor con 2 GB o más.
- **Producción y desarrollo comparten el proyecto de Supabase.** Solo hay uno, así que el inventario es el mismo en los dos entornos. Lo correcto sería un proyecto por entorno.
- **El TinyDB de producción empieza vacío.** Las cuentas se crean desde «Crear una cuenta» o con `docker compose ... exec api python -m app.create_admin`.
- **Se construye en el propio VPS.** Con 1 vCPU, `next build` tarda unos minutos y tira de swap. El siguiente paso natural es construir las imágenes en CI y publicarlas en un registro.
- **La imagen de interfaces de producción lleva todas las dependencias** (unos 900 MB), también las de desarrollo. `output: "standalone"` de Next la reduciría mucho.
- **Las imágenes base usan etiquetas de versión mayor** (`node:24-alpine`, `python:3.12-slim`, `caddy:2-alpine`). Fijar el digest haría los builds totalmente reproducibles.

> _Instructions available in [English](./README.md) (summary)._
