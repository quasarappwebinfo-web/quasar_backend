#!/bin/sh
# Arranca cron con las variables del contenedor. Sábado 19:00, hora de Colombia.
set -eu
python - <<'PY'
import os
import shlex
from pathlib import Path

lines = []
for key, value in os.environ.items():
    if not key or not (key[0].isalpha() or key[0] == "_"):
        continue
    if not all(char.isalnum() or char == "_" for char in key):
        continue
    lines.append(f"export {key}={shlex.quote(value)}")
Path("/etc/quasar-cron.env").write_text("\n".join(lines) + "\n")
PY
cp /app/docker/quasar-bitacora.cron /etc/cron.d/quasar-bitacora
chmod 644 /etc/cron.d/quasar-bitacora
chmod 755 /app/docker/run-bitacora-cron.sh
exec cron -f
