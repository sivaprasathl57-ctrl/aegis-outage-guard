from __future__ import annotations

import threading
import time
from typing import Any

from fastapi import APIRouter, HTTPException


class IsolatedServiceFaultState:
    """Allows live fault-isolation drills on a single microservice without touching peers."""

    def __init__(self, service_name: str, port: int, description: str) -> None:
        self.service_name = service_name
        self.port = port
        self.description = description
        self._lock = threading.Lock()
        self.failed = False
        self.failure_reason = ""
        self.latency_ms = 0
        self.requests_served = 0
        self.errors_returned = 0
        self.started_at = time.time()

    def ensure_healthy(self) -> None:
        with self._lock:
            if self.failed:
                self.errors_returned += 1
                raise HTTPException(
                    status_code=503,
                    detail={
                        "service": self.service_name,
                        "status": "isolated_failure",
                        "reason": self.failure_reason or "Service fault injected",
                        "message": f"{self.service_name} is down, but ALL OTHER AEGIS backend services remain healthy and isolated.",
                    },
                )
            self.requests_served += 1
            delay = self.latency_ms
        if delay > 0:
            time.sleep(delay / 1000.0)

    def build_router(self) -> APIRouter:
        router = APIRouter()

        @router.get("/health")
        def health() -> dict[str, Any]:
            with self._lock:
                if self.failed:
                    raise HTTPException(
                        status_code=503,
                        detail={"status": "down", "service": self.service_name, "reason": self.failure_reason},
                    )
                return {
                    "status": "ok",
                    "service": self.service_name,
                    "port": self.port,
                    "description": self.description,
                    "uptime_sec": round(time.time() - self.started_at, 1),
                    "requests_served": self.requests_served,
                    "errors_returned": self.errors_returned,
                }

        @router.post("/chaos/fail")
        def chaos_fail(reason: str = "Simulated unhandled crash in isolated backend") -> dict[str, Any]:
            with self._lock:
                self.failed = True
                self.failure_reason = reason
            return {"service": self.service_name, "failed": True, "reason": reason}

        @router.post("/chaos/recover")
        def chaos_recover() -> dict[str, Any]:
            with self._lock:
                self.failed = False
                self.failure_reason = ""
                self.latency_ms = 0
            return {"service": self.service_name, "failed": False, "status": "recovered"}

        return router


class CircuitBreaker:
    """Per-service circuit breaker inside the API Gateway for strict blast-radius isolation."""

    def __init__(self, name: str, failure_threshold: int = 2, reset_timeout_sec: float = 15.0) -> None:
        self.name = name
        self.failure_threshold = failure_threshold
        self.reset_timeout_sec = reset_timeout_sec
        self._lock = threading.Lock()
        self.state = "CLOSED"  # CLOSED | OPEN | HALF_OPEN
        self.failures = 0
        self.last_failure_ts = 0.0
        self.total_requests = 0
        self.total_failures = 0

    def allow_request(self) -> bool:
        with self._lock:
            self.total_requests += 1
            if self.state == "CLOSED":
                return True
            if self.state == "OPEN":
                if (time.time() - self.last_failure_ts) >= self.reset_timeout_sec:
                    self.state = "HALF_OPEN"
                    return True
                return False
            return True

    def record_success(self) -> None:
        with self._lock:
            self.failures = 0
            self.state = "CLOSED"

    def record_failure(self) -> None:
        with self._lock:
            self.failures += 1
            self.total_failures += 1
            self.last_failure_ts = time.time()
            if self.failures >= self.failure_threshold:
                self.state = "OPEN"

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "service": self.name,
                "breaker_state": self.state,
                "consecutive_failures": self.failures,
                "total_requests": self.total_requests,
                "total_failures": self.total_failures,
            }
