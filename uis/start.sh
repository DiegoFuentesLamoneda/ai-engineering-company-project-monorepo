#!/bin/sh
#
# Arranca las dos interfaces de Nexova dentro del contenedor de interfaces
# (lo invoca el CMD de uis/Dockerfile):
#   - website, sitio público estático, en el puerto 3000;
#   - backoffice, Next.js, en el puerto 3001.
#
# Dos modos, según UIS_MODE (lo fija la imagen):
#   - desarrollo (por defecto): next dev y Tailwind en modo watch, para que
#     cada cambio del código montado desde el host se vea al momento;
#   - production (destino prod de la imagen): next start sobre el build ya
#     compilado y el CSS versionado, sin nada en modo watch.
#
# Todo escucha en 0.0.0.0: dentro de un contenedor, 127.0.0.1 solo es
# accesible desde el propio contenedor y el navegador del host no llegaría.
#
# Si cualquiera de los procesos se para, el script para los demás y sale con
# error: así el contenedor aparece como caído en `docker compose ps` (y en
# producción Docker lo reinicia) en vez de quedarse con una app muerta sin
# que nadie lo vea.
#
# POSIX sh y no bash: la imagen es Alpine y no trae bash.

set -eu

cd "$(dirname "$0")"

MODO="${UIS_MODE:-development}"
TAILWIND=""

if [ "$MODO" = "production" ]; then
  # --- producción ----------------------------------------------------------
  # http-server solo admite una caducidad para todo el sitio. La que llega al
  # navegador la pone Caddy, por tipo de archivo (infra/caddy/Caddyfile).
  (cd website && exec http-server . -p 3000 -a 0.0.0.0 -c3600) &
  WEBSITE=$!
  (cd backoffice && exec npx next start --port 3001 --hostname 0.0.0.0) &
  BACKOFFICE=$!
else
  # --- desarrollo ----------------------------------------------------------
  # --minify, como `npm run build:css`: styles.css está versionado minificado
  # y así el contenedor no lo reescribe con otro formato. --watch=always
  # porque el contenedor no tiene terminal: con --watch a secas, Tailwind sale
  # en cuanto se cierra la entrada estándar.
  (cd website && exec npx tailwindcss -i src/input.css -o styles.css --minify --watch=always) &
  TAILWIND=$!
  # -c-1: sin caché, para que recargar el navegador enseñe siempre lo último.
  (cd website && exec http-server . -p 3000 -a 0.0.0.0 -c-1) &
  WEBSITE=$!
  (cd backoffice && exec npx next dev --port 3001 --hostname 0.0.0.0) &
  BACKOFFICE=$!
fi

echo "start.sh: interfaces en modo $MODO (website :3000, backoffice :3001)"

# Un proceso sigue vivo. Un PID vacío (Tailwind en producción) no cuenta.
vivo() {
  [ -z "$1" ] || kill -0 "$1" 2>/dev/null
}

parar() {
  for pid in $TAILWIND $WEBSITE $BACKOFFICE; do
    kill "$pid" 2>/dev/null || true
  done
}

# docker compose stop manda SIGTERM: se reparte a todos los procesos.
trap 'parar; exit 0' INT TERM

while vivo "$TAILWIND" && vivo "$WEBSITE" && vivo "$BACKOFFICE"; do
  sleep 2
done

echo "start.sh: una de las interfaces se ha parado; se para el contenedor." >&2
parar
exit 1
