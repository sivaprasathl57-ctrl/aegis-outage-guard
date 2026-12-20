#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -d "${ROOT}/.pids" ]; then
  for pidfile in "${ROOT}/.pids"/*.pid; do
    [ -e "$pidfile" ] || continue
    pid="$(cat "$pidfile")"
    kill "$pid" 2>/dev/null || true
    rm -f "$pidfile"
    echo "Stopped $(basename "$pidfile" .pid) (pid ${pid})"
  done
fi
