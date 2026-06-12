# DocEngine AI - Backend Server Startup Script (PowerShell)
#
# Usage:
#   .\scripts\run.ps1                  # Start in development mode
#   .\scripts\run.ps1 -Reload          # Start with auto-reload
#   .\scripts\run.ps1 -Prod            # Start in production mode

param(
    [switch]$Reload,
    [switch]$Prod
)

$HostAddr = if ($env:BACKEND_HOST) { $env:BACKEND_HOST } else { "0.0.0.0" }
$Port = if ($env:BACKEND_PORT) { $env:BACKEND_PORT } else { "8000" }

Write-Host "🚀 Starting DocEngine AI Backend..." -ForegroundColor Green
Write-Host "   Host: $HostAddr`:$Port"

$app = "app.main:app"

if ($Prod) {
    Write-Host "   Mode: Production" -ForegroundColor Yellow
    uvicorn $app --host $HostAddr --port $Port --workers 4
} elseif ($Reload -or $env:APP_ENV -eq "development") {
    Write-Host "   Mode: Development (with reload)" -ForegroundColor Cyan
    uvicorn $app --host $HostAddr --port $Port --reload --reload-dir app
} else {
    Write-Host "   Mode: Development" -ForegroundColor Cyan
    uvicorn $app --host $HostAddr --port $Port
}
