from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.event_bus import EventBus
from app.schemas import ClockControlRequest, CounterfactualRequest, FaultInjectRequest, ScenarioLoadRequest
from app.simulator.engine import CitySimulator
from app.simulator.scenarios import list_scenarios
from services.common import IsolatedServiceFaultState

PORT = int(os.getenv("PORT", "8003"))
fault_state = IsolatedServiceFaultState(
    service_name="simulator-service",
    port=PORT,
    description="Isolated M1 City Simulator + Chaos Lab backend",
)
bus = EventBus(settings.redis_url, infra_mode=settings.infra_mode)
sim = CitySimulator(bus, seed=42)

app = FastAPI(title="AEGIS City Simulator Microservice", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(fault_state.build_router())


def _guard() -> None:
    fault_state.ensure_healthy()


@app.get("/api/v1/sim/topology", dependencies=[Depends(_guard)])
def topology() -> dict[str, Any]:
    return {**sim.get_topology(), "handled_by": "simulator-service"}


@app.get("/api/v1/sim/state", dependencies=[Depends(_guard)])
def state() -> dict[str, Any]:
    return {**sim.get_state(), "handled_by": "simulator-service"}


@app.get("/api/v1/sim/scenarios", dependencies=[Depends(_guard)])
def scenarios() -> dict[str, Any]:
    return {"scenarios": list_scenarios(), "handled_by": "simulator-service"}


@app.post("/api/v1/sim/clock", dependencies=[Depends(_guard)])
def clock(req: ClockControlRequest) -> dict[str, Any]:
    return sim.control_clock(req.action, speed=req.speed, steps=req.steps, target_sim_time_sec=req.target_sim_time_sec)


@app.post("/api/v1/sim/scenario/load", dependencies=[Depends(_guard)])
def load(req: ScenarioLoadRequest) -> dict[str, Any]:
    try:
        return sim.load_scenario(req.scenario_id, req.guard_enabled, req.auto_advance_ticks)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/sim/inject", dependencies=[Depends(_guard)])
def inject(req: FaultInjectRequest) -> dict[str, Any]:
    try:
        fault = sim.inject_fault(req.node_id, req.fault_type, req.severity, req.description)
        return {"fault": fault, "state": sim.get_state()}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/sim/reset", dependencies=[Depends(_guard)])
def reset() -> dict[str, Any]:
    return sim.reset(seed=42)


@app.post("/api/v1/sim/counterfactual", dependencies=[Depends(_guard)])
def counterfactual(req: CounterfactualRequest) -> dict[str, Any]:
    return sim.simulate_counterfactual(req.target_node or "sto-primary-west", req.fault_type or "bad_config")


@app.get("/api/v1/core/status-snapshot", dependencies=[Depends(_guard)])
def status_snapshot() -> dict[str, Any]:
    return sim.get_status_snapshot()


@app.post("/api/v1/sim/apply-shedding", dependencies=[Depends(_guard)])
def apply_shedding(payload: dict[str, Any]) -> dict[str, Any]:
    sim.apply_load_shedding(list(payload.get("shed_node_ids", [])))
    return sim.get_state()
