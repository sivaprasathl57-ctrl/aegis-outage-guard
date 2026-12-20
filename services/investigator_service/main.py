from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import httpx

from app.config import settings
from app.db import Database
from app.event_bus import EventBus
from app.investigator.evaluator import run_benchmark
from app.investigator.service import OutageInvestigator
from app.schemas import AskIncidentRequest, CounterfactualRequest
from app.simulator.engine import CitySimulator
from app.storage import ArtifactStore
from services.common import IsolatedServiceFaultState

PORT = int(os.getenv("PORT", "8005"))
SIMULATOR_URL = os.getenv("SIMULATOR_SERVICE_URL", "http://localhost:8003")

fault_state = IsolatedServiceFaultState(
    service_name="investigator-service",
    port=PORT,
    description="Isolated M3 Outage Investigator backend (graph RCA, cascade tracer, grounded Q&A, benchmark)",
)
bus = EventBus(settings.redis_url, infra_mode=settings.infra_mode)
db = Database(settings.database_url, "./data/investigator_service.db", infra_mode=settings.infra_mode)
store = ArtifactStore(
    settings.minio_endpoint,
    settings.minio_access_key,
    settings.minio_secret_key,
    settings.minio_bucket,
    local_dir="./data/inv_artifacts",
    infra_mode=settings.infra_mode,
)
sim = CitySimulator(bus, seed=42)
investigator = OutageInvestigator(sim, db, store)

_bench_path = ROOT / "benchmark" / "benchmark_results.json"
_benchmark_cache: dict[str, Any] | None = (
    json.loads(_bench_path.read_text(encoding="utf-8")) if _bench_path.exists() else None
)

app = FastAPI(title="AEGIS Outage Investigator Microservice", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(fault_state.build_router())


def _guard() -> None:
    fault_state.ensure_healthy()


def _sync_from_simulator() -> None:
    """Pull live telemetry snapshot from simulator-service if reachable (non-blocking fallback)."""
    try:
        resp = httpx.get(f"{SIMULATOR_URL}/api/v1/sim/state", timeout=2.0)
        if resp.status_code == 200:
            st = resp.json()
            sim.sim_time_sec = st["sim_time_sec"]
            sim.active_scenario_id = st["active_scenario_id"]
            sim.guard_enabled = st["guard_enabled"]
            sim.node_states = st["nodes"]
            sim.alerts = st["alerts_recent"]
            sim.logs = st["logs_recent"]
            sim.change_events = st["change_events"]
            sim.active_faults = st["active_faults"]
            sim.security_indicators = st["security_indicators"]
            sim.third_party_indicators = st["third_party_indicators"]
    except Exception:
        # Keep operating on local snapshot if simulator temporarily unreachable
        pass


@app.post("/api/v1/investigator/analyze", dependencies=[Depends(_guard)])
def analyze() -> dict[str, Any]:
    _sync_from_simulator()
    return {**investigator.analyze_current_state(), "handled_by": "investigator-service"}


@app.get("/api/v1/investigator/incidents", dependencies=[Depends(_guard)])
def incidents() -> dict[str, Any]:
    return {"incidents": investigator.list_incidents(), "handled_by": "investigator-service"}


@app.get("/api/v1/investigator/incidents/{incident_id}", dependencies=[Depends(_guard)])
def detail(incident_id: str) -> dict[str, Any]:
    inc = investigator.get_incident(incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    return inc


@app.post("/api/v1/investigator/ask", dependencies=[Depends(_guard)])
def ask(req: AskIncidentRequest) -> dict[str, Any]:
    return {**investigator.ask(req.question, req.incident_id), "handled_by": "investigator-service"}


@app.post("/api/v1/investigator/counterfactual", dependencies=[Depends(_guard)])
def counterfactual(req: CounterfactualRequest) -> dict[str, Any]:
    _sync_from_simulator()
    target = req.target_node or (sim.active_faults[0]["node_id"] if sim.active_faults else "sto-primary-west")
    ft = req.fault_type or (sim.active_faults[0]["fault_type"] if sim.active_faults else "bad_config")
    return sim.simulate_counterfactual(target, ft)


@app.get("/api/v1/investigator/benchmark", dependencies=[Depends(_guard)])
def get_benchmark() -> dict[str, Any]:
    global _benchmark_cache
    if _benchmark_cache is None:
        _benchmark_cache = run_benchmark(count=36)
    return _benchmark_cache


@app.post("/api/v1/investigator/benchmark/run", dependencies=[Depends(_guard)])
def post_benchmark(count: int = 36) -> dict[str, Any]:
    global _benchmark_cache
    _benchmark_cache = run_benchmark(count=max(30, min(60, count)))
    return _benchmark_cache
