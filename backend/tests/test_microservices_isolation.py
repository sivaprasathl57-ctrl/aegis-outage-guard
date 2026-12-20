from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from services.common import CircuitBreaker, IsolatedServiceFaultState


def test_circuit_breaker_isolates_failing_service():
    search_cb = CircuitBreaker("search-service", failure_threshold=2, reset_timeout_sec=60.0)
    auth_cb = CircuitBreaker("auth-service", failure_threshold=2, reset_timeout_sec=60.0)

    search_cb.record_failure()
    search_cb.record_failure()
    assert search_cb.state == "OPEN"
    assert search_cb.allow_request() is False

    # Unrelated auth-service breaker remains CLOSED and completely unaffected!
    assert auth_cb.state == "CLOSED"
    assert auth_cb.allow_request() is True


def test_isolated_service_fault_toggle():
    search_state = IsolatedServiceFaultState("search-service", 8002, "Search backend")
    auth_state = IsolatedServiceFaultState("auth-service", 8001, "Login backend")

    search_state.failed = True
    try:
        search_state.ensure_healthy()
        raise AssertionError("Expected HTTPException 503")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 503

    # Auth backend stays completely healthy
    auth_state.ensure_healthy()
    assert auth_state.requests_served == 1
