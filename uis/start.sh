#!/bin/sh
#
# Arranca las dos interfaces de Nexova dentro del contenedor de interfaces
# (lo invoca el CMD de uis/Dockerfile):
#   - website, sitio público estático, en el puerto 3000;
#   - backoffice, Next.js con next dev, en el puerto 3001.
#
# Todo escucha en 0.0.0.0: dentro de un contenedor, 127.0.0.1 solo es
# accesible desde el propio contenedor y el navegador del host no llegaría.
#
# Si cualquiera de los procesos se para, el script para los demás y sale con
# error: así el contenedor aparece como caído en `docker compose ps` y no se
# queda a medias, con una de las dos apps muerta sin que nadie lo vea.
#
# POSIX sh y no bash: la imagen es Alpine y no trae bash.

set -eu

cd "$(dirname "$0")"

# --- website: Tailwind en modo watch + servidor estático ----------------------
# --minify, como `npm run build:css`: styles.css está versionado minificado y
# así el contenedor no lo reescribe con otro formato. --watch=always porque el
# contenedor no tiene terminal: con --watch a secas, Tailwind sale en cuanto
# se cierra la entrada estándar.
(cd website && exec npx tailwindcss -i src/input.css -o styles.css --minify --watch=always) &
TAILWIND=$!

# -c-1: sin caché, para que recargar el navegador enseñe siempre lo último.
(cd website && exec http-server . -p 3000 -a 0.0.0.0 -c-1) &
WEBSITE=$!

# --- backoffice: Next.js en modo desarrollo ----------------------------------
(cd backoffice && exec npx next dev --port 3001 --hostname 0.0.0.0) &
BACKOFFICE=$!

parar() {
  kill "$TAILWIND" "$WEBSITE" "$BACKOFFICE" 2>/dev/null || true
}

# docker compose stop manda SIGTERM: se reparte a los tres procesos.
trap 'parar; exit 0' INT TERM

while kill -0 "$TAILWIND" 2>/dev/null \
  && kill -0 "$WEBSITE" 2>/dev/null \
  && kill -0 "$BACKOFFICE" 2>/dev/null; do
  sleep 2
done

echo "start.sh: una de las interfaces se ha parado; se para el contenedor." >&2
parar
exit 1
