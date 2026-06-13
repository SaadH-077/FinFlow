#!/usr/bin/env bash
# FinFlow — one-command local serve (single origin). Builds the frontend once,
# then serves SPA + API from FastAPI on one port. Open http://localhost:8000
# Usage (from repo root): ./scripts/serve.sh
set -euo pipefail
cd "$(dirname "$0")/.."

export FINFLOW_DATA_SOURCE="${FINFLOW_DATA_SOURCE:-auto}"

if [ ! -d web/dist ]; then
  echo "Building frontend (first run)..."
  (cd web && { [ -d node_modules ] || npm install; } && npm run build)
fi

echo "Serving FinFlow on http://localhost:8000"
exec python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
