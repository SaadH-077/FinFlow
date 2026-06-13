# FinFlow — local development (hot reload).
# Starts the FastAPI backend and the Vite dev server together.
# Backend auto-detects Postgres (if `docker compose up postgres` is running),
# otherwise falls back to the bundled SQLite demo DB — so this works with zero
# Docker. Open http://localhost:5173
#
# Usage (from repo root):  ./scripts/dev.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

if (-not $env:FINFLOW_DATA_SOURCE) { $env:FINFLOW_DATA_SOURCE = "auto" }

if (-not (Test-Path "$root/web/node_modules")) {
    Write-Host "Installing frontend dependencies..." -ForegroundColor Cyan
    Push-Location "$root/web"; npm install; Pop-Location
}

Write-Host "Starting FastAPI backend on :8000 ..." -ForegroundColor Cyan
$api = Start-Process python -ArgumentList "-m", "uvicorn", "api.main:app", "--reload", "--port", "8000" -PassThru -NoNewWindow

try {
    Write-Host "Starting Vite dev server on :5173 ..." -ForegroundColor Cyan
    Push-Location "$root/web"
    npm run dev
} finally {
    Pop-Location
    if ($api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force }
}
