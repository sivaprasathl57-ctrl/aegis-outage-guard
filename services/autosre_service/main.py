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
from pydantic import BaseModel

from app.autosre.engine import AutoSREEngine
from services.common import IsolatedServiceFaultState

PORT = int(os.getenv("PORT", "8007"))
fault_state = IsolatedServiceFaultState(
    service_name="autosre-service",
    port=PORT,
    description="Isolated AWS-Scale Auto-SRE Engine (Shuffle Sharding, Metastable Retry Breaker, AZ Evacuation, Gray-Failure Detection, Closed-Loop Self-Healing)",
)
engine = AutoSREEngine()

app = FastAPI(title="AEGIS Auto-SRE & Cloud-Scale Resilience Microservice", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(fault_state.build_router())


class PatternRequest(BaseModel):
    pattern_id: str


class RemediationRequest(BaseModel):
    action: str
    target: str = "fd-west-1"


def _guard() -> None:
    fault_state.ensure_healthy()


@app.get("/api/v1/autosre/state", dependencies=[Depends(_guard)])
def get_state() -> dict[str, Any]:
    return {**engine.get_state(), "handled_by": "autosre-service", "port": PORT}


@app.get("/api/v1/autosre/shuffle-shard", dependencies=[Depends(_guard)])
def shuffle_shard(poisoned_tenant: str | None = None) -> dict[str, Any]:
    return {**engine.get_shuffle_shard_map(poisoned_tenant), "handled_by": "autosre-service"}


@app.post("/api/v1/autosre/pattern/trigger", dependencies=[Depends(_guard)])
def trigger_pattern(req: PatternRequest) -> dict[str, Any]:
    try:
        return {**engine.trigger_pattern(req.pattern_id), "handled_by": "autosre-service"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/autosre/remediate", dependencies=[Depends(_guard)])
def remediate(req: RemediationRequest) -> dict[str, Any]:
    try:
        return {**engine.execute_remediation(req.action, req.target), "handled_by": "autosre-service"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/autosre/reset", dependencies=[Depends(_guard)])
def reset() -> dict[str, Any]:
    return {**engine.reset(), "handled_by": "autosre-service"}
