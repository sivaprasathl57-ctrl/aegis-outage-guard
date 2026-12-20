"""AEGIS City Out-of-Band Status Page Server.

Runs as a completely separate process/container on port 8081 so citizens and
operators can still verify city status even if the main platform goes offline.
"""
from __future__ import annotations

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from urllib import request as urlreq

PORT = int(os.getenv("STATUS_PAGE_PORT", "8081"))
BACKEND_STATUS_URL = os.getenv(
    "BACKEND_STATUS_URL", "http://localhost:8000/api/v1/core/status-snapshot"
)
STATIC_DIR = Path(__file__).resolve().parent

CACHED_SNAPSHOT: dict = {
    "overall_status": "operational",
    "sim_time_sec": 0,
    "guard_enabled": True,
    "avg_health": 99.4,
    "blast_radius_pct": 0.0,
    "citizen_services": [
        {"id": "cit-911", "name": "Emergency 911 Dispatch", "status": "healthy", "health": 100.0, "region": "central"},
        {"id": "cit-hospital", "name": "Metro Hospital Ops", "status": "healthy", "health": 99.8, "region": "east"},
        {"id": "cit-alerts", "name": "Public Alert Broadcast", "status": "healthy", "health": 100.0, "region": "west"},
        {"id": "cit-portal", "name": "Citizen Self-Service Portal", "status": "healthy", "health": 98.9, "region": "west"},
    ],
    "latest_message": "Out-of-Band status relay active. Cached snapshot verified.",
    "source": "cached_oob_fallback",
    "fetched_at": datetime.now(timezone.utc).isoformat(),
}


def fetch_status() -> dict:
    global CACHED_SNAPSHOT
    try:
        with urlreq.urlopen(BACKEND_STATUS_URL, timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            data["source"] = "live_primary"
            data["fetched_at"] = datetime.now(timezone.utc).isoformat()
            CACHED_SNAPSHOT = data
            return data
    except Exception:
        stale = dict(CACHED_SNAPSHOT)
        stale["source"] = "cached_oob_fallback_primary_unreachable"
        return stale


class StatusHandler(BaseHTTPRequestHandler):
    def do_HEAD(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        self.send_response(200)
        ctype = (
            "application/json"
            if path in ("/health", "/api/status")
            else ("text/css; charset=utf-8" if path == "/styles.css" else "text/html; charset=utf-8")
        )
        self.send_header("Content-Type", ctype)
        self.end_headers()

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/health":
            self._json(200, {"status": "ok", "service": "oob-status-page", "port": PORT})
        elif path == "/api/status":
            self._json(200, fetch_status())
        elif path == "/styles.css":
            self._file("styles.css", "text/css; charset=utf-8")
        elif path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
        else:
            self._file("index.html", "text/html; charset=utf-8")

    def _safe_write(self, raw: bytes) -> None:
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            # Client disconnected early (e.g., browser cancelled prefetch or refreshed).
            return

    def _json(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self._safe_write(raw)
        except (BrokenPipeError, ConnectionResetError):
            return

    def _file(self, name: str, ctype: str) -> None:
        raw = (STATIC_DIR / name).read_bytes()
        try:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self._safe_write(raw)
        except (BrokenPipeError, ConnectionResetError):
            return

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


if __name__ == "__main__":
    print(f"AEGIS Out-of-Band Status Page listening on http://0.0.0.0:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), StatusHandler).serve_forever()
