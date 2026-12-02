#!/usr/bin/env bash
# Desarrollo (Mac): el mismo ciclo de cada minuto que corre en produccion, con un Prefect local.
# Uso, desde la raiz y con el venv activo:  bash apps/worker/run_dev.sh
set -euo pipefail
export PREFECT_HOME="${PREFECT_HOME:-$HOME/.nidoguard-prefect}" PREFECT_LOGGING_TO_API_ENABLED=false PREFECT_SERVER_ANALYTICS_ENABLED=false
export PREFECT_API_URL=http://127.0.0.1:4200/api
prefect server start --host 127.0.0.1 --port 4200 > "$PREFECT_HOME.log" 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null' EXIT
for i in $(seq 1 40); do curl -fs "$PREFECT_API_URL/health" >/dev/null 2>&1 && break; sleep 1; done
cd apps/api && python ../worker/serve.py
