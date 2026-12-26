# syntax=docker/dockerfile:1
#
# Imagen de interfaces de Nexova: el sitio web público (uis/website) y el
# backoffice (uis/backoffice) en un solo contenedor. start.sh arranca los dos:
#   - website en el puerto 3000: HTML estático con Tailwind (no es Next.js);
#   - backoffice en el puerto 3001: Next.js.
#
# Dos destinos de build:
#   - dev (el de por defecto, docker-compose.yml): next dev con recarga en
#     caliente y Tailwind en modo watch, con el código del host montado;
#   - prod (docker-compose.prod.yml, en el VPS): el backoffice compilado con
#     next build y servido con next start, y el CSS del sitio web incrustado
#     en sus páginas, sin nada en modo watch.
#
# Ningún secreto entra en la imagen. Las únicas variables que se fijan al
# construir son las NEXT_PUBLIC_* y la URL interna de la API, que no son
# secretas: Next las escribe dentro del JavaScript que llega al navegador.

# --- deps: Node y las dependencias de las dos apps --------------------------

# Imagen oficial de Node, en su variante Alpine (pequeña). La misma versión
# mayor que en los portátiles del equipo.
FROM node:24-alpine AS deps

ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /repo/uis

# El servidor estático del sitio web. Su script `npm run dev` lo descarga con
# npx en cada arranque; en la imagen va instalado y con versión fijada, para
# que arrancar no dependa de la red.
RUN npm install --global http-server@14.1.1 && npm cache clean --force

# Las dependencias de cada app, por separado y antes que el código: mientras
# no cambien su package.json y su package-lock.json, Docker reutiliza estas
# capas y un cambio en el código no reinstala nada. npm ci instala
# exactamente lo que fija el lockfile.
COPY website/package.json website/package-lock.json website/
RUN npm ci --prefix website && npm cache clean --force

COPY backoffice/package.json backoffice/package-lock.json backoffice/
RUN npm ci --prefix backoffice && npm cache clean --force

# El código. En desarrollo, el bind mount de docker-compose.yml lo tapa con
# la carpeta del host (salvo node_modules y .next, que siguen siendo los de
# la imagen) y cada cambio se ve sin reconstruir.
COPY . .

EXPOSE 3000 3001

# --- prod: el backoffice compilado ------------------------------------------

FROM deps AS prod

# Next escribe las NEXT_PUBLIC_* dentro del JavaScript al compilar, y calcula
# los rewrites del proxy (NEXOVA_API_INTERNAL_URL) en ese mismo momento: en
# producción tienen que estar presentes al construir, no solo al arrancar.
ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_NEXOVA_API_URL
ARG NEXOVA_API_INTERNAL_URL
ARG NEXT_PUBLIC_TELEMETRY_ENDPOINT
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    NEXT_PUBLIC_NEXOVA_API_URL=$NEXT_PUBLIC_NEXOVA_API_URL \
    NEXOVA_API_INTERNAL_URL=$NEXOVA_API_INTERNAL_URL \
    NEXT_PUBLIC_TELEMETRY_ENDPOINT=$NEXT_PUBLIC_TELEMETRY_ENDPOINT

RUN npm run build --prefix backoffice

# El CSS del sitio web, dentro de sus páginas: una petición menos antes del
# primer pintado. Solo aquí; en desarrollo siguen enlazando styles.css.
RUN node website/src/inline-css.mjs website

ENV NODE_ENV=production \
    UIS_MODE=production

CMD ["sh", "start.sh"]

# --- dev: el destino por defecto (el último del archivo) --------------------

FROM deps AS dev

CMD ["sh", "start.sh"]
