# FinFlow — one-command local serve (production-style, single origin).
# Builds the frontend once, then serves the SPA + API from FastAPI on one port.
# Open http://localhost:8000
#
# Usage (from repo root):  ./scripts/serve.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

if (-not $env:FINFLOW_DATA_SOURCE) { $env:FINFLOW_DATA_SOURCE = "auto" }

if (-not (Test-Path "$root/web/dist")) {
    Write-Host "Building frontend (first run)..." -ForegroundColor Cyan
    Push-Location "$root/web"
    if (-not (Test-Path "node_modules")) { npm install }
    npm run build
    Pop-Location
}

Write-Host "Serving FinFlow on http://localhost:8000" -ForegroundColor Green
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
