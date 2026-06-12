#!/bin/bash
# DocEngine AI - Backend Server Startup Script
#
# Usage:
#   ./scripts/run.sh              # Start in development mode
#   ./scripts/run.sh --reload     # Start with auto-reload (development)
#   ./scripts/run.sh --prod       # Start in production mode

set -e

APP="app.main:app"
HOST="${BACKEND_HOST:-0.0.0.0}"
PORT="${BACKEND_PORT:-8000}"

echo "🚀 Starting DocEngine AI Backend..."
echo "   Host: $HOST:$PORT"

if [[ "$*" == *"--prod"* ]]; then
    echo "   Mode: Production"
    exec uvicorn $APP --host $HOST --port $PORT --workers 4
elif [[ "$*" == *"--reload"* ]] || [[ "$APP_ENV" == "development" ]]; then
    echo "   Mode: Development (with reload)"
    exec uvicorn $APP --host $HOST --port $PORT --reload --reload-dir app
else
    echo "   Mode: Development"
    exec uvicorn $APP --host $HOST --port $PORT
fi
