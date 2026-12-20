from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from app.autosre.engine import AutoSREEngine
from services.auth_service.main import app as auth_app
from services.autosre_service.main import app as autosre_app


def test_shuffle_sharding_contains_poison_pill():
    eng = AutoSREEngine()
    res = eng.get_shuffle_shard_map(poisoned_tenant="tenant-03")
    assert res["unique_cells"] == 28
    assert res["blast_radius_without_sharding_pct"] == 100.0
    assert res["blast_radius_with_sharding_pct"] < 20.0
    assert res["customers_protected_pct"] > 80.0


def test_gray_failure_az_evacuation_and_metastable_breaker():
    eng = AutoSREEngine()
    eng.trigger_pattern("az-partition-gray-failure")
    grays = eng.detect_gray_failures()
    assert len(grays) == 1
    assert grays[0]["az"] == "fd-west-1"
    evac = eng.execute_remediation("evacuate_az", "fd-west-1")
    assert evac["status"] == "healed"
    assert eng.az_status["fd-west-1"]["traffic_pct"] == 0.0
    assert len(eng.detect_gray_failures()) == 0

    eng.trigger_pattern("metastable-retry-storm")
    assert eng.retry_state["metastable_risk"] == "critical"
    assert eng.retry_state["retry_amplification"] > 4.0
    brk = eng.execute_remediation("trip_retry_breaker", "global-queue")
    assert brk["status"] == "healed"
    assert eng.retry_state["queue_depth_pct"] < 30.0
    assert eng.retry_state["jitter_backoff_active"] is True


def test_autosre_microservice_isolated_from_auth():
    sre_client = TestClient(autosre_app)
    auth_client = TestClient(auth_app)

    assert sre_client.get("/api/v1/autosre/state").status_code == 200
    assert sre_client.post("/api/v1/autosre/pattern/trigger", json={"pattern_id": "metastable-retry-storm"}).status_code == 200
    assert sre_client.post("/api/v1/autosre/remediate", json={"action": "trip_retry_breaker", "target": "global-queue"}).status_code == 200

    # Crash ONLY autosre-service; auth-service stays healthy
    assert sre_client.post("/chaos/fail").status_code == 200
    assert sre_client.get("/api/v1/autosre/state").status_code == 503
    assert auth_client.get("/health").status_code == 200
    assert sre_client.post("/chaos/recover").status_code == 200
