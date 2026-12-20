#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
export PYTHONPATH="${ROOT}/backend:${ROOT}"
mkdir -p "${ROOT}/.pids" "${ROOT}/logs"

start_svc() {
  local name="$1"
  local module="$2"
  local port="$3"
  PORT="$port" nohup "$PYTHON_BIN" -m uvicorn "$module" --host 127.0.0.1 --port "$port" \
    > "${ROOT}/logs/${name}.log" 2>&1 &
  echo $! > "${ROOT}/.pids/${name}.pid"
  echo "Started ${name} on http://127.0.0.1:${port} (pid $!)"
}

start_svc "auth-service"         "services.auth_service.main:app"         8001
start_svc "search-service"       "services.search_service.main:app"       8002
start_svc "simulator-service"    "services.simulator_service.main:app"    8003
start_svc "guard-service"        "services.guard_service.main:app"        8004
start_svc "investigator-service" "services.investigator_service.main:app" 8005
start_svc "resilience-service"   "services.resilience_service.main:app"   8006
start_svc "autosre-service"      "services.autosre_service.main:app"      8007
start_svc "api-gateway"          "services.api_gateway.main:app"          8000

echo ""
echo "All 8 isolated Python backend processes started!"
echo "Gateway isolation matrix: http://127.0.0.1:8000/api/v1/services/status"
