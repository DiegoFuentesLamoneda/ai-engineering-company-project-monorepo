#!/bin/sh
# Arranque del servicio `scheduler`: guarda la conexión y deja el cron en marcha.
#
#   sh scheduler.sh <crontab>
#
# Al parar el contenedor, supercronic espera a que acabe el trabajo en curso, pero no lo
# avisa: Docker lo mataría y la fila se quedaría en `processing`. Por eso este script
# reparte la señal a todos los procesos (`-1`), y el nocturno anota `failed`.
set -eu

# Guarda la conexión en el Prefect de este contenedor. Si falla, no arranca.
python -m business_performance.database

trap 'kill -TERM -1' TERM INT

# Con -passthrough-logs, las líneas del proceso salen tal cual, con su hora y su estado.
supercronic -passthrough-logs "$1" &
cron=$!
# La señal interrumpe el primer `wait`; el segundo espera a que todo se cierre.
wait "$cron" || wait "$cron"
