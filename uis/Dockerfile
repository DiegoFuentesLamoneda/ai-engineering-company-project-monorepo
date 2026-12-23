# syntax=docker/dockerfile:1
#
# Imagen de interfaces de Nexova: el sitio web público (uis/website) y el
# backoffice (uis/backoffice) en un solo contenedor. start.sh arranca los dos:
#   - website en el puerto 3000: HTML estático con Tailwind (no es Next.js);
#     Tailwind recompila styles.css al cambiar el HTML o src/input.css, y
#     http-server lo sirve sin caché;
#   - backoffice en el puerto 3001: next dev, con recarga en caliente.
#
# Ningún secreto entra en la imagen: las variables llegan en tiempo de
# ejecución desde docker-compose.yml y el .env de la raíz.

# Imagen oficial de Node, en su variante Alpine (pequeña). La misma versión
# mayor que en los portátiles del equipo.
FROM node:24-alpine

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

CMD ["sh", "start.sh"]
