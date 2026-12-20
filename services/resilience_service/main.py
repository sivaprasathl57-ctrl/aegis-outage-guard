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

from app.deepfake.tracker import DeepfakeTracker
from app.microgrid.scheduler import MicrogridScheduler
from app.schemas import DeepfakeAnalyzeRequest, MicrogridOptimizeRequest
from services.common import IsolatedServiceFaultState

PORT = int(os.getenv("PORT", "8006"))
fault_state = IsolatedServiceFaultState(
    service_name="resilience-service",
    port=PORT,
    description="Isolated M4 Microgrid Load-Shedding + M7 Deepfake/Misinformation Tracker backend",
)
microgrid = MicrogridScheduler()
deepfake = DeepfakeTracker()

app = FastAPI(title="AEGIS Resilience & Trust Microservice", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(fault_state.build_router())


def _guard() -> None:
    fault_state.ensure_healthy()


@app.get("/api/v1/microgrid/status", dependencies=[Depends(_guard)])
def mg_status() -> dict[str, Any]:
    return {**microgrid.optimize(), "handled_by": "resilience-service"}


@app.post("/api/v1/microgrid/optimize", dependencies=[Depends(_guard)])
def mg_optimize(req: MicrogridOptimizeRequest) -> dict[str, Any]:
    return {
        **microgrid.optimize(
            solar_available_mw=req.solar_available_mw,
            battery_soc_pct=req.battery_soc_pct,
            grid_available_mw=req.grid_available_mw,
            islanding_mode=req.islanding_mode,
            service_demand_multiplier=req.service_demand_multiplier,
        ),
        "handled_by": "resilience-service",
    }


@app.get("/api/v1/deepfake/cases", dependencies=[Depends(_guard)])
def df_cases() -> dict[str, Any]:
    return {"cases": deepfake.list_cases(), "handled_by": "resilience-service"}


@app.post("/api/v1/deepfake/analyze", dependencies=[Depends(_guard)])
def df_analyze(req: DeepfakeAnalyzeRequest) -> dict[str, Any]:
    return {**deepfake.analyze_and_track(**req.model_dump()), "handled_by": "resilience-service"}


@app.post("/api/v1/deepfake/cases/{case_id}/resolve", dependencies=[Depends(_guard)])
def df_resolve(case_id: str, action: str = "takedown_requested") -> dict[str, Any]:
    try:
        return deepfake.resolve_case(case_id, action)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
