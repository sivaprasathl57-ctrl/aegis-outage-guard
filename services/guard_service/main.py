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
from app.guard.rollout import SafeChangeGuard
from app.schemas import BypassAttemptRequest, ChangeCreateRequest, FreezeWindowRequest, KillSwitchRequest
from app.security import HashChainedAuditLog
from app.simulator.engine import CitySimulator
from services.common import IsolatedServiceFaultState

PORT = int(os.getenv("PORT", "8004"))
fault_state = IsolatedServiceFaultState(
    service_name="guard-service",
    port=PORT,
    description="Isolated M2 Safe Change Guard backend (1%->5%->25%->100%, kill switch, freeze, bypass prevention)",
)
bus = EventBus(settings.redis_url, infra_mode=settings.infra_mode)
audit = HashChainedAuditLog()
local_sim_mirror = CitySimulator(bus, seed=42)
guard = SafeChangeGuard(local_sim_mirror, bus, audit)

app = FastAPI(title="AEGIS Safe Change Guard Microservice", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(fault_state.build_router())


def _guard() -> None:
    fault_state.ensure_healthy()


@app.get("/api/v1/guard/state", dependencies=[Depends(_guard)])
def guard_state() -> dict[str, Any]:
    return {**guard.get_state(), "handled_by": "guard-service"}


@app.get("/api/v1/guard/changes", dependencies=[Depends(_guard)])
def guard_changes() -> dict[str, Any]:
    return {"changes": guard.list_changes(), "handled_by": "guard-service"}


@app.post("/api/v1/guard/changes", dependencies=[Depends(_guard)])
def guard_create(req: ChangeCreateRequest) -> dict[str, Any]:
    chg = guard.create_change(
        title=req.title,
        change_type=req.change_type,
        target_node=req.target_node,
        region=req.region,
        fault_domain=req.fault_domain,
        risk_level=req.risk_level,
        author=req.author,
        is_bad=req.is_bad,
        bypass_gradual_rollout=req.bypass_gradual_rollout,
        vc_verified=bool(req.vc_presentation_id),
        metadata=req.metadata,
    )
    if req.bypass_gradual_rollout:
        raise HTTPException(status_code=409, detail={"blocked": True, "change": chg})
    return chg


@app.post("/api/v1/guard/changes/{change_id}/advance", dependencies=[Depends(_guard)])
def guard_advance(change_id: str) -> dict[str, Any]:
    try:
        return guard.advance_change(change_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/v1/guard/changes/{change_id}/rollback", dependencies=[Depends(_guard)])
def guard_rollback(change_id: str) -> dict[str, Any]:
    try:
        return guard.rollback_change(change_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/v1/guard/bypass-attempt", dependencies=[Depends(_guard)])
def guard_bypass(req: BypassAttemptRequest) -> dict[str, Any]:
    chg = guard.create_change(
        title=req.title,
        change_type="config",
        target_node=req.target_node,
        region="west",
        fault_domain="fd-west-1",
        risk_level="critical",
        author=req.actor,
        is_bad=True,
        bypass_gradual_rollout=True,
    )
    raise HTTPException(status_code=409, detail={"blocked": True, "change": chg})


@app.post("/api/v1/guard/kill-switch", dependencies=[Depends(_guard)])
def guard_kill_switch(req: KillSwitchRequest) -> dict[str, Any]:
    return guard.set_kill_switch(req.engaged, req.reason)


@app.post("/api/v1/guard/freeze", dependencies=[Depends(_guard)])
def guard_freeze(req: FreezeWindowRequest) -> dict[str, Any]:
    return guard.set_freeze_window(req.active, req.label)


@app.get("/api/v1/guard/audit", dependencies=[Depends(_guard)])
def guard_audit(limit: int = 50) -> dict[str, Any]:
    return {"entries": audit.list_entries(limit), "integrity": audit.verify_integrity()}
