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
from app.digital_id.vc import SDJWTIssuerVerifier
from app.schemas import (
    BreakGlassRequest,
    SessionEvaluateRequest,
    TokenRequest,
    VCIssueRequest,
    VCPresentRequest,
    VCRevokeRequest,
    VCVerifyRequest,
)
from app.security import DEMO_USERS, HashChainedAuditLog, issue_access_token, verify_access_token
from app.session_auth.engine import ContinuousSessionAuth
from services.common import IsolatedServiceFaultState

PORT = int(os.getenv("PORT", "8001"))
fault_state = IsolatedServiceFaultState(
    service_name="auth-service",
    port=PORT,
    description="Isolated Login / RBAC / M5 Continuous Session Auth / M6 SD-JWT Digital ID backend",
)
audit = HashChainedAuditLog()
session_auth = ContinuousSessionAuth(audit)
vc_engine = SDJWTIssuerVerifier(settings.secret_key, audit)

app = FastAPI(title="AEGIS Auth & Identity Microservice", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(fault_state.build_router())


def _guard() -> None:
    fault_state.ensure_healthy()


@app.post("/api/v1/auth/login", dependencies=[Depends(_guard)])
@app.post("/api/v1/core/auth/token", dependencies=[Depends(_guard)])
def login(req: TokenRequest) -> dict[str, Any]:
    if req.username not in DEMO_USERS:
        raise HTTPException(status_code=401, detail="Unknown demo user")
    tok = issue_access_token(req.username, settings.secret_key)
    audit.append(req.username, tok["user"]["role"], "auth.login", "auth-service", "ok")
    return {**tok, "handled_by": "auth-service", "port": PORT}


@app.get("/api/v1/auth/verify", dependencies=[Depends(_guard)])
def verify(token: str) -> dict[str, Any]:
    payload = verify_access_token(token, settings.secret_key)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return {"valid": True, "user": payload, "handled_by": "auth-service"}


@app.get("/api/v1/auth/users", dependencies=[Depends(_guard)])
def list_users() -> dict[str, Any]:
    return {"users": DEMO_USERS, "handled_by": "auth-service"}


@app.get("/api/v1/session/state", dependencies=[Depends(_guard)])
def session_state() -> dict[str, Any]:
    return {**session_auth.get_state(), "handled_by": "auth-service"}


@app.post("/api/v1/session/evaluate", dependencies=[Depends(_guard)])
def session_evaluate(req: SessionEvaluateRequest) -> dict[str, Any]:
    return session_auth.evaluate(**req.model_dump())


@app.post("/api/v1/session/simulate-hijack", dependencies=[Depends(_guard)])
def session_hijack() -> dict[str, Any]:
    return session_auth.simulate_hijack()


@app.post("/api/v1/session/reset", dependencies=[Depends(_guard)])
def session_reset() -> dict[str, Any]:
    return session_auth.reset_session()


@app.post("/api/v1/session/break-glass", dependencies=[Depends(_guard)])
def session_break_glass(req: BreakGlassRequest) -> dict[str, Any]:
    return session_auth.break_glass(req.session_id, req.actor, req.reason, req.ticket_id)


@app.get("/api/v1/vc/registry", dependencies=[Depends(_guard)])
def vc_registry() -> dict[str, Any]:
    return {"credentials": vc_engine.list_registry(), "handled_by": "auth-service"}


@app.post("/api/v1/vc/issue", dependencies=[Depends(_guard)])
def vc_issue(req: VCIssueRequest) -> dict[str, Any]:
    return vc_engine.issue_credential(**req.model_dump())


@app.post("/api/v1/vc/present", dependencies=[Depends(_guard)])
def vc_present(req: VCPresentRequest) -> dict[str, Any]:
    try:
        return vc_engine.present_selective(req.vc_id, req.disclosed_claims)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/v1/vc/verify", dependencies=[Depends(_guard)])
def vc_verify(req: VCVerifyRequest) -> dict[str, Any]:
    return vc_engine.verify_presentation(req.presentation_sd_jwt, req.required_claim, req.required_value)


@app.post("/api/v1/vc/revoke", dependencies=[Depends(_guard)])
def vc_revoke(req: VCRevokeRequest) -> dict[str, Any]:
    try:
        return vc_engine.revoke(req.vc_id, req.reason)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/v1/auth/audit", dependencies=[Depends(_guard)])
def auth_audit(limit: int = 50) -> dict[str, Any]:
    return {"entries": audit.list_entries(limit), "integrity": audit.verify_integrity()}
