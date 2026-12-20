from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from app.deepfake.tracker import DeepfakeTracker
from app.digital_id.vc import SDJWTIssuerVerifier
from app.event_bus import EventBus
from app.guard.rollout import SafeChangeGuard
from app.investigator.evaluator import run_benchmark
from app.investigator.grounding import answer_incident_question
from app.investigator.service import OutageInvestigator
from app.microgrid.scheduler import MicrogridScheduler
from app.security import HashChainedAuditLog
from app.session_auth.engine import ContinuousSessionAuth
from app.simulator.engine import CitySimulator
from app.db import Database
from app.storage import ArtifactStore


def test_hash_chain_audit_detects_tampering():
    audit = HashChainedAuditLog()
    audit.append("admin", "admin", "guard.kill_switch", "global", "engaged")
    audit.append("operator", "operator", "guard.change", "sto-primary-west", "blocked")
    assert audit.verify_integrity()["valid"] is True
    audit._entries[0]["outcome"] = "tampered"
    res = audit.verify_integrity()
    assert res["valid"] is False
    assert res["broken_seq"] == 1


def test_simulator_and_safe_change_guard_containment():
    bus = EventBus("", infra_mode="memory")
    audit = HashChainedAuditLog()
    sim = CitySimulator(bus, seed=42)
    guard = SafeChangeGuard(sim, bus, audit)

    # Bypass must be blocked
    blocked = guard.create_change(
        "global-push", "config", "sto-primary-west", "west", "fd-west-1", "critical", "ci-bot", is_bad=True, bypass_gradual_rollout=True
    )
    assert blocked["status"] == "blocked_by_policy"
    assert guard.bypass_attempts_blocked == 1

    # Bad change enters 1% canary and auto-rolls back
    chg = guard.create_change(
        "bad-timeout", "config", "sto-primary-west", "west", "fd-west-1", "critical", "ops", is_bad=True
    )
    assert chg["stage_pct"] == 1
    rolled = guard.advance_change(chg["change_id"])
    assert rolled["status"] == "rolled_back"
    assert guard.rollbacks_executed == 1


def test_investigator_rca_and_anti_hallucination():
    bus = EventBus("", infra_mode="memory")
    db = Database("", "./data/test_aegis.db", infra_mode="memory")
    store = ArtifactStore("", "", "", "test", local_dir="./data/test_artifacts", infra_mode="memory")
    sim = CitySimulator(bus, seed=42)
    inv = OutageInvestigator(sim, db, store)

    sim.load_scenario("storage-bad-config", guard_enabled=False, auto_advance_ticks=8)
    inc = inv.analyze_current_state()
    assert inc["origin_node"] == "sto-primary-west"
    assert inc["cause_classification"]["category"] == "internal_change"
    assert inc["raw_alert_count"] > inc["cluster_count"]

    cited = answer_incident_question(inc, "What changed before the outage?")
    assert cited["citations"]
    assert "unknown" not in cited["answer"].lower()

    trap = answer_incident_question(inc, "What is the stock price tomorrow?")
    assert trap["answer"].startswith("unknown")
    assert trap["citations"] == []


def test_resilience_modules_m4_m5_m6_m7():
    audit = HashChainedAuditLog()
    mg = MicrogridScheduler().optimize(solar_available_mw=34, battery_soc_pct=52, grid_available_mw=0, islanding_mode=True)
    assert len(mg["served_loads"]) >= 1
    assert any(l["id"] == "load-hospital" for l in mg["served_loads"])

    sa = ContinuousSessionAuth(audit)
    hijack = sa.simulate_hijack()
    assert hijack["decision"] == "lock"
    assert hijack["trust_score"] < 45

    vc = SDJWTIssuerVerifier("test-secret", audit)
    reg = vc.list_registry()
    op_vc = next(r for r in reg if r["vc_type"] == "OperatorRoleCredential")
    pres = vc.present_selective(op_vc["vc_id"], ["role"])
    assert "employee_badge" in pres["hidden_claim_names"]
    ver = vc.verify_presentation(pres["presentation_sd_jwt"], "role", "authorized_change_approver")
    assert ver["valid"] is True
    vc.revoke(op_vc["vc_id"], "compromised")
    ver2 = vc.verify_presentation(pres["presentation_sd_jwt"], "role", "authorized_change_approver")
    assert ver2["valid"] is False

    dt = DeepfakeTracker()
    cases = dt.list_cases()
    assert len(cases) >= 2
    assert any(c["reupload_match"] is not None for c in cases)


def test_benchmark_beats_baseline():
    res = run_benchmark(count=36, seed=2026)
    assert res["total_scenarios"] == 36
    assert res["aegis"]["top1_accuracy_pct"] > res["baseline_threshold_triage"]["top1_accuracy_pct"]
    assert res["aegis"]["top3_accuracy_pct"] >= 85.0
