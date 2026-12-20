from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .investigator.evaluator import run_benchmark
from .logging_cfg import configure_logging
from .runtime import AegisRuntime
from .schemas import (
    AskIncidentRequest,
    BreakGlassRequest,
    BypassAttemptRequest,
    ChangeCreateRequest,
    ClockControlRequest,
    CounterfactualRequest,
    DeepfakeAnalyzeRequest,
    DemoStartRequest,
    FaultInjectRequest,
    FreezeWindowRequest,
    KillSwitchRequest,
    MicrogridOptimizeRequest,
    ScenarioLoadRequest,
    SessionEvaluateRequest,
    TokenRequest,
    VCIssueRequest,
    VCPresentRequest,
    VCRevokeRequest,
    VCVerifyRequest,
)
from .security import DEMO_USERS, issue_access_token
from .simulator.scenarios import list_scenarios

configure_logging(settings.log_level)


def create_app(infra_mode: str | None = None) -> FastAPI:
    rt = AegisRuntime(infra_mode=infra_mode)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield

    app = FastAPI(
        title="AEGIS City Unified API (Test & Direct Mode)",
        version="1.0.0",
        description=(
            "AEGIS City: The Outage-Proof Platform. In multi-service deployment, use the isolated "
            "microservices behind services/api_gateway (:8000) so a fault in one service (e.g. search) "
            "cannot crash auth, simulator, guard, investigator, or resilience services."
        ),
        lifespan=lifespan,
    )
    app.state.rt = rt

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ---------------- CORE (M0) ----------------
    @app.get("/health")
    @app.get("/api/v1/core/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "aegis-unified-backend",
            "infra": {
                "bus": rt.bus.backend,
                "db": rt.db.backend,
                "storage": rt.store.backend,
                "otel_enabled": rt.otel.enabled,
            },
        }

    @app.get("/api/v1/core/ready")
    def ready() -> dict[str, Any]:
        return {"ready": True, "bus": rt.bus.stats(), "db": rt.db.status()}

    @app.post("/api/v1/core/auth/token")
    @app.post("/api/v1/auth/login")
    def auth_token(req: TokenRequest) -> dict[str, Any]:
        if req.username not in DEMO_USERS:
            raise HTTPException(status_code=401, detail="Unknown user")
        tok = issue_access_token(req.username, settings.secret_key)
        entry = rt.audit.append(req.username, tok["user"]["role"], "auth.login", "console", "ok")
        rt.db.save_audit(entry)
        return tok

    @app.get("/api/v1/core/audit")
    def get_audit(limit: int = 80) -> dict[str, Any]:
        return {"entries": rt.audit.list_entries(limit=limit), "integrity": rt.audit.verify_integrity()}

    @app.get("/api/v1/core/audit/verify")
    def verify_audit() -> dict[str, Any]:
        return rt.audit.verify_integrity()

    @app.get("/api/v1/core/scoreboard")
    def scoreboard() -> dict[str, Any]:
        sb = rt.demo.get_scoreboard()
        if rt.benchmark_cache:
            sb["with_aegis"]["top1_rca_accuracy_pct"] = rt.benchmark_cache["aegis"]["top1_accuracy_pct"]
            sb["with_aegis"]["false_positive_rate_pct"] = rt.benchmark_cache["aegis"]["false_positive_rate_pct"]
            sb["without_aegis"]["top1_rca_accuracy_pct"] = rt.benchmark_cache["baseline_threshold_triage"]["top1_accuracy_pct"]
            sb["without_aegis"]["false_positive_rate_pct"] = rt.benchmark_cache["baseline_threshold_triage"]["false_positive_rate_pct"]
        return sb

    @app.get("/api/v1/core/status-snapshot")
    def status_snapshot() -> dict[str, Any]:
        return rt.sim.get_status_snapshot()

    # ---------------- SEARCH ----------------
    @app.get("/api/v1/search")
    def search_all(q: str = "") -> dict[str, Any]:
        query = q.strip().lower()
        results: list[dict[str, Any]] = []
        for n in rt.sim.nodes.values():
            if not query or query in n.name.lower() or query in n.id.lower() or query in n.layer.lower() or query in n.district.lower():
                results.append({"type": "node", "id": n.id, "title": n.name, "snippet": f"{n.layer} · {n.district} · {n.region}"})
        for sc in list_scenarios():
            if not query or query in sc["title"].lower() or query in sc["description"].lower():
                results.append({"type": "scenario", "id": sc["id"], "title": sc["title"], "snippet": sc["description"]})
        for inc in rt.investigator.list_incidents():
            if not query or query in inc["title"].lower() or query in str(inc.get("origin_node", "")).lower():
                results.append({"type": "incident", "id": inc["incident_id"], "title": inc["title"], "snippet": f"origin={inc.get('origin_node')} cause={inc.get('cause_classification', {}).get('category')}"})
        for l in rt.sim.logs[-30:]:
            if not query or query in l["message"].lower():
                results.append({"type": "log", "id": l["event_id"], "title": l["node_id"], "snippet": l["message"]})
        return {"query": q, "count": len(results), "results": results[:40], "service": "search-service"}

    # ---------------- SIMULATOR (M1) ----------------
    @app.get("/api/v1/sim/topology")
    def sim_topology() -> dict[str, Any]:
        return rt.sim.get_topology()

    @app.get("/api/v1/sim/state")
    def sim_state() -> dict[str, Any]:
        return rt.sim.get_state()

    @app.get("/api/v1/sim/scenarios")
    def sim_scenarios() -> dict[str, Any]:
        return {"scenarios": list_scenarios()}

    @app.post("/api/v1/sim/clock")
    def sim_clock(req: ClockControlRequest) -> dict[str, Any]:
        return rt.sim.control_clock(req.action, speed=req.speed, steps=req.steps, target_sim_time_sec=req.target_sim_time_sec)

    @app.post("/api/v1/sim/scenario/load")
    def sim_load(req: ScenarioLoadRequest) -> dict[str, Any]:
        try:
            st = rt.sim.load_scenario(req.scenario_id, req.guard_enabled, req.auto_advance_ticks)
            entry = rt.audit.append("operator", "operator", "sim.load_scenario", req.scenario_id, "ok", {"guard_enabled": req.guard_enabled})
            rt.db.save_audit(entry)
            return st
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/sim/inject")
    def sim_inject(req: FaultInjectRequest) -> dict[str, Any]:
        try:
            fault = rt.sim.inject_fault(req.node_id, req.fault_type, req.severity, req.description)
            entry = rt.audit.append("judge", "operator", "sim.inject_fault", req.node_id, "injected", {"fault_type": req.fault_type})
            rt.db.save_audit(entry)
            return {"fault": fault, "state": rt.sim.get_state()}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/sim/reset")
    def sim_reset() -> dict[str, Any]:
        return rt.sim.reset(seed=42)

    # ---------------- SAFE CHANGE GUARD (M2) ----------------
    @app.get("/api/v1/guard/state")
    def guard_state() -> dict[str, Any]:
        return rt.guard.get_state()

    @app.get("/api/v1/guard/changes")
    def guard_changes() -> dict[str, Any]:
        return {"changes": rt.guard.list_changes()}

    @app.post("/api/v1/guard/changes")
    def guard_create(req: ChangeCreateRequest) -> dict[str, Any]:
        trust = rt.session_auth.get_trust()
        chg = rt.guard.create_change(
            title=req.title,
            change_type=req.change_type,
            target_node=req.target_node,
            region=req.region,
            fault_domain=req.fault_domain,
            risk_level=req.risk_level,
            author=req.author,
            is_bad=req.is_bad,
            bypass_gradual_rollout=req.bypass_gradual_rollout,
            session_trust=trust,
            vc_verified=bool(req.vc_presentation_id),
            metadata=req.metadata,
        )
        if req.bypass_gradual_rollout:
            raise HTTPException(status_code=409, detail={"message": "Gradual rollout bypass prohibited by policy", "change": chg})
        return chg

    @app.post("/api/v1/guard/changes/{change_id}/advance")
    def guard_advance(change_id: str) -> dict[str, Any]:
        try:
            return rt.guard.advance_change(change_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/v1/guard/changes/{change_id}/rollback")
    def guard_rollback(change_id: str) -> dict[str, Any]:
        try:
            return rt.guard.rollback_change(change_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/v1/guard/bypass-attempt")
    def guard_bypass(req: BypassAttemptRequest) -> dict[str, Any]:
        chg = rt.guard.create_change(
            title=req.title,
            change_type="config",
            target_node=req.target_node,
            region="west",
            fault_domain="fd-west-1",
            risk_level="critical",
            author=req.actor,
            is_bad=True,
            bypass_gradual_rollout=True,
            session_trust=rt.session_auth.get_trust(),
        )
        raise HTTPException(status_code=409, detail={"blocked": True, "change": chg})

    @app.post("/api/v1/guard/kill-switch")
    def guard_kill_switch(req: KillSwitchRequest) -> dict[str, Any]:
        return rt.guard.set_kill_switch(req.engaged, req.reason)

    @app.post("/api/v1/guard/freeze")
    def guard_freeze(req: FreezeWindowRequest) -> dict[str, Any]:
        return rt.guard.set_freeze_window(req.active, req.label)

    # ---------------- OUTAGE INVESTIGATOR (M3 HERO) ----------------
    @app.post("/api/v1/investigator/analyze")
    def inv_analyze() -> dict[str, Any]:
        with rt.otel.span("m3.investigate"):
            return rt.investigator.analyze_current_state()

    @app.get("/api/v1/investigator/incidents")
    def inv_incidents() -> dict[str, Any]:
        return {"incidents": rt.investigator.list_incidents()}

    @app.get("/api/v1/investigator/incidents/{incident_id}")
    def inv_incident_detail(incident_id: str) -> dict[str, Any]:
        inc = rt.investigator.get_incident(incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="Incident not found")
        return inc

    @app.post("/api/v1/investigator/ask")
    def inv_ask(req: AskIncidentRequest) -> dict[str, Any]:
        return rt.investigator.ask(req.question, req.incident_id)

    @app.post("/api/v1/investigator/counterfactual")
    def inv_counterfactual(req: CounterfactualRequest) -> dict[str, Any]:
        target = req.target_node or (
            rt.sim.active_faults[0]["node_id"] if rt.sim.active_faults else "sto-primary-west"
        )
        ft = req.fault_type or (
            rt.sim.active_faults[0]["fault_type"] if rt.sim.active_faults else "bad_config"
        )
        return rt.sim.simulate_counterfactual(target, ft)

    @app.get("/api/v1/investigator/benchmark")
    def inv_benchmark_get() -> dict[str, Any]:
        if rt.benchmark_cache is None:
            rt.benchmark_cache = run_benchmark(count=36)
        return rt.benchmark_cache

    @app.post("/api/v1/investigator/benchmark/run")
    def inv_benchmark_run(count: int = 36) -> dict[str, Any]:
        count = max(30, min(60, count))
        rt.benchmark_cache = run_benchmark(count=count)
        return rt.benchmark_cache

    # ---------------- M4 MICROGRID ----------------
    @app.get("/api/v1/microgrid/status")
    def microgrid_status() -> dict[str, Any]:
        return rt.microgrid.optimize()

    @app.post("/api/v1/microgrid/optimize")
    def microgrid_optimize(req: MicrogridOptimizeRequest) -> dict[str, Any]:
        res = rt.microgrid.optimize(
            solar_available_mw=req.solar_available_mw,
            battery_soc_pct=req.battery_soc_pct,
            grid_available_mw=req.grid_available_mw,
            islanding_mode=req.islanding_mode,
            service_demand_multiplier=req.service_demand_multiplier,
        )
        rt.sim.apply_load_shedding(res["shed_node_ids"])
        return res

    # ---------------- M5 CONTINUOUS SESSION AUTH ----------------
    @app.get("/api/v1/session/state")
    def session_state() -> dict[str, Any]:
        return rt.session_auth.get_state()

    @app.post("/api/v1/session/evaluate")
    def session_evaluate(req: SessionEvaluateRequest) -> dict[str, Any]:
        return rt.session_auth.evaluate(**req.model_dump())

    @app.post("/api/v1/session/simulate-hijack")
    def session_hijack() -> dict[str, Any]:
        return rt.session_auth.simulate_hijack()

    @app.post("/api/v1/session/reset")
    def session_reset() -> dict[str, Any]:
        return rt.session_auth.reset_session()

    @app.post("/api/v1/session/break-glass")
    def session_break_glass(req: BreakGlassRequest) -> dict[str, Any]:
        return rt.session_auth.break_glass(req.session_id, req.actor, req.reason, req.ticket_id)

    # ---------------- M6 SELECTIVE-DISCLOSURE VC ----------------
    @app.get("/api/v1/vc/registry")
    def vc_registry() -> dict[str, Any]:
        return {"credentials": rt.vc.list_registry()}

    @app.post("/api/v1/vc/issue")
    def vc_issue(req: VCIssueRequest) -> dict[str, Any]:
        return rt.vc.issue_credential(**req.model_dump())

    @app.post("/api/v1/vc/present")
    def vc_present(req: VCPresentRequest) -> dict[str, Any]:
        try:
            return rt.vc.present_selective(req.vc_id, req.disclosed_claims)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/v1/vc/verify")
    def vc_verify(req: VCVerifyRequest) -> dict[str, Any]:
        return rt.vc.verify_presentation(req.presentation_sd_jwt, req.required_claim, req.required_value)

    @app.post("/api/v1/vc/revoke")
    def vc_revoke(req: VCRevokeRequest) -> dict[str, Any]:
        try:
            return rt.vc.revoke(req.vc_id, req.reason)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ---------------- M7 DEEPFAKE TRACKER ----------------
    @app.get("/api/v1/deepfake/cases")
    def deepfake_cases() -> dict[str, Any]:
        return {"cases": rt.deepfake.list_cases()}

    @app.post("/api/v1/deepfake/analyze")
    def deepfake_analyze(req: DeepfakeAnalyzeRequest) -> dict[str, Any]:
        return rt.deepfake.analyze_and_track(**req.model_dump())

    @app.post("/api/v1/deepfake/cases/{case_id}/resolve")
    def deepfake_resolve(case_id: str, action: str = "takedown_requested") -> dict[str, Any]:
        try:
            return rt.deepfake.resolve_case(case_id, action)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ---------------- M8 AWS-SCALE AUTO-SRE ----------------
    @app.get("/api/v1/autosre/state")
    def autosre_state() -> dict[str, Any]:
        return rt.autosre.get_state()

    @app.get("/api/v1/autosre/shuffle-shard")
    def autosre_shard(poisoned_tenant: str | None = None) -> dict[str, Any]:
        return rt.autosre.get_shuffle_shard_map(poisoned_tenant)

    @app.post("/api/v1/autosre/pattern/trigger")
    def autosre_trigger(payload: dict[str, Any]) -> dict[str, Any]:
        try:
            return rt.autosre.trigger_pattern(str(payload.get("pattern_id", "")))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/autosre/remediate")
    def autosre_remediate(payload: dict[str, Any]) -> dict[str, Any]:
        try:
            return rt.autosre.execute_remediation(
                str(payload.get("action", "")), str(payload.get("target", "fd-west-1"))
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/autosre/reset")
    def autosre_reset() -> dict[str, Any]:
        return rt.autosre.reset()

    # ---------------- DEMO ORCHESTRATOR ----------------
    @app.get("/api/v1/demo/state")
    def demo_state() -> dict[str, Any]:
        return rt.demo.get_state()

    @app.post("/api/v1/demo/start")
    def demo_start(req: DemoStartRequest) -> dict[str, Any]:
        return rt.demo.run_beat(req.beat)

    @app.post("/api/v1/demo/step")
    def demo_step(beat: int) -> dict[str, Any]:
        beat = max(1, min(6, beat))
        return rt.demo.run_beat(beat)

    @app.post("/api/v1/demo/reset")
    def demo_reset() -> dict[str, Any]:
        rt.sim.reset(seed=42)
        rt.demo.current_beat = 0
        return rt.demo.get_state()

    @app.get("/api/v1/demo/fallback-snapshot")
    def demo_fallback() -> dict[str, Any]:
        return {
            "topology": rt.sim.get_topology(),
            "scoreboard": rt.demo.get_scoreboard(),
            "scenarios": list_scenarios(),
        }

    # ---------------- WEBSOCKET ----------------
    @app.websocket("/ws/live")
    async def ws_live(ws: WebSocket) -> None:
        await ws.accept()
        try:
            while True:
                if rt.sim.playing:
                    rt.sim.step(1)
                await ws.send_json({"type": "tick", "sim": rt.sim.get_state(), "guard": rt.guard.get_state()})
                await asyncio.sleep(max(0.4, 1.5 / max(0.5, rt.sim.speed)))
        except WebSocketDisconnect:
            return

    return app


app = create_app()
