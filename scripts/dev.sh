#!/usr/bin/env bash
# FinFlow — local development (hot reload).
# Starts the FastAPI backend and the Vite dev server together. Backend
# auto-detects Postgres, else falls back to the bundled SQLite demo DB.
# Open http://localhost:5173      Usage (from repo root): ./scripts/dev.sh
set -euo pipefail
cd "$(dirname "$0")/.."

export FINFLOW_DATA_SOURCE="${FINFLOW_DATA_SOURCE:-auto}"

if [ ! -d web/node_modules ]; then
  echo "Installing frontend dependencies..."
  (cd web && npm install)
fi

echo "Starting FastAPI backend on :8000 ..."
python -m uvicorn api.main:app --reload --port 8000 &
API_PID=$!
trap 'kill $API_PID 2>/dev/null || true' EXIT

echo "Starting Vite dev server on :5173 ..."
(cd web && npm run dev)
