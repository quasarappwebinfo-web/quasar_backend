#!/bin/sh
set -eu
. /etc/quasar-cron.env
cd /app
exec python -m app.cli enviar-resumen-bitacora --programado
