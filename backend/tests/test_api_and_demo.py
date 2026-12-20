from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from app.main import create_app
from services.auth_service.main import app as auth_app
from services.search_service.main import app as search_app


def test_unified_api_e2e_demo_beats():
    app = create_app(infra_mode="memory")
    client = TestClient(app)

    assert client.get("/api/v1/core/health").status_code == 200
    assert client.post("/api/v1/demo/step?beat=2").status_code == 200
    assert client.post("/api/v1/demo/step?beat=3").status_code == 200
    assert client.post("/api/v1/demo/step?beat=4").status_code == 200

    # Ask grounded + anti-hallucination trap question
    r_ok = client.post("/api/v1/investigator/ask", json={"question": "What changed before the outage?"})
    assert r_ok.status_code == 200
    assert len(r_ok.json()["citations"]) >= 1

    r_trap = client.post("/api/v1/investigator/ask", json={"question": "What is the stock price tomorrow?"})
    assert r_trap.status_code == 200
    assert r_trap.json()["answer"].startswith("unknown")

    # Bypass policy enforced with HTTP 409
    r_bypass = client.post("/api/v1/guard/bypass-attempt", json={})
    assert r_bypass.status_code == 409

    assert client.get("/api/v1/core/audit/verify").json()["valid"] is True


def test_separate_search_and_auth_backends_are_isolated():
    search_client = TestClient(search_app)
    auth_client = TestClient(auth_app)

    # Both healthy initially
    assert search_client.get("/api/v1/search?q=storage").status_code == 200
    assert auth_client.post("/api/v1/auth/login", json={"username": "approver"}).status_code == 200

    # Crash ONLY search-service
    assert search_client.post("/chaos/fail").status_code == 200
    assert search_client.get("/api/v1/search?q=storage").status_code == 503
    assert search_client.get("/health").status_code == 503

    # auth-service (Login) remains 100% healthy!
    assert auth_client.get("/health").status_code == 200
    login_res = auth_client.post("/api/v1/auth/login", json={"username": "approver"})
    assert login_res.status_code == 200
    assert login_res.json()["handled_by"] == "auth-service"

    # Recover search-service
    assert search_client.post("/chaos/recover").status_code == 200
    assert search_client.get("/api/v1/search?q=storage").status_code == 200
