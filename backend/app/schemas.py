from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
import uuid

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


class CanonicalEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: new_id("evt"))
    stream: str
    event_type: str
    timestamp: str = Field(default_factory=utc_now_iso)
    sim_time_sec: int = 0
    source_module: str
    node_id: str | None = None
    region: str | None = None
    fault_domain: str | None = None
    severity: Literal["info", "low", "medium", "high", "critical"] = "info"
    trace_id: str = Field(default_factory=lambda: new_id("tr"))
    payload: dict[str, Any] = Field(default_factory=dict)


class ClockControlRequest(BaseModel):
    action: Literal["play", "pause", "step", "speed", "rewind", "fast_forward"]
    speed: float = Field(default=1.0, ge=0.25, le=60.0)
    steps: int = Field(default=1, ge=1, le=200)
    target_sim_time_sec: int | None = Field(default=None, ge=0)


class ScenarioLoadRequest(BaseModel):
    scenario_id: str
    guard_enabled: bool = False
    auto_advance_ticks: int = Field(default=0, ge=0, le=120)


class FaultInjectRequest(BaseModel):
    node_id: str
    fault_type: Literal[
        "bad_config",
        "storage_corruption",
        "dns_failure",
        "power_trip",
        "ddos_spike",
        "latency_surge",
        "packet_loss",
        "hardware_degrade",
        "third_party_outage",
    ]
    severity: float = Field(default=0.85, ge=0.1, le=1.0)
    description: str = "Live injected fault"


class ChangeCreateRequest(BaseModel):
    title: str
    change_type: Literal["deploy", "config", "security_scan", "agent_update"] = "config"
    target_node: str
    region: str = "west"
    fault_domain: str = "fd-west-1"
    risk_level: Literal["low", "medium", "high", "critical"] = "high"
    author: str = "operator"
    is_bad: bool = False
    bypass_gradual_rollout: bool = False
    vc_presentation_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class BypassAttemptRequest(BaseModel):
    title: str = "Hotfix Global Push (Bypass Gradual Rollout)"
    target_node: str = "sto-primary-west"
    actor: str = "ci-bot"


class KillSwitchRequest(BaseModel):
    engaged: bool
    reason: str = "Operator triggered global safety kill switch"


class FreezeWindowRequest(BaseModel):
    active: bool
    label: str = "Peak City Traffic Freeze"


class AskIncidentRequest(BaseModel):
    incident_id: str | None = None
    question: str = Field(..., min_length=2, max_length=500)


class CounterfactualRequest(BaseModel):
    scenario_id: str | None = None
    target_node: str | None = None
    fault_type: str | None = None


class MicrogridOptimizeRequest(BaseModel):
    solar_available_mw: float = Field(default=42.0, ge=0, le=200)
    battery_soc_pct: float = Field(default=68.0, ge=0, le=100)
    grid_available_mw: float = Field(default=30.0, ge=0, le=200)
    islanding_mode: bool = False
    service_demand_multiplier: float = Field(default=1.25, ge=0.5, le=3.0)


class SessionEvaluateRequest(BaseModel):
    session_id: str = "sess-ops-001"
    user_id: str = "approver"
    typing_dwell_delta_ms: float = Field(default=5.0, ge=0, le=500)
    mouse_entropy_score: float = Field(default=0.88, ge=0, le=1.0)
    geo_velocity_kmh: float = Field(default=0.0, ge=0, le=20000)
    device_known: bool = True
    impossible_travel: bool = False
    off_hours: bool = False
    new_ip_asn: bool = False


class BreakGlassRequest(BaseModel):
    session_id: str = "sess-ops-001"
    actor: str = "admin"
    reason: str = Field(..., min_length=8, max_length=300)
    ticket_id: str = "INC-EMERGENCY-001"


class VCIssueRequest(BaseModel):
    subject_id: str = "approver"
    subject_name: str = "Marcus Chen"
    role: str = "authorized_change_approver"
    clearance_level: int = Field(default=3, ge=1, le=5)
    region_scope: str = "all"
    vc_type: Literal["OperatorRoleCredential", "OfficialAlertCredential"] = (
        "OperatorRoleCredential"
    )
    alert_message: str | None = None


class VCPresentRequest(BaseModel):
    vc_id: str
    disclosed_claims: list[str] = Field(default_factory=lambda: ["role"])


class VCVerifyRequest(BaseModel):
    presentation_sd_jwt: str
    required_claim: str = "role"
    required_value: str | None = "authorized_change_approver"


class VCRevokeRequest(BaseModel):
    vc_id: str
    reason: str = "Operator role rotated"


class DeepfakeAnalyzeRequest(BaseModel):
    title: str
    media_text: str
    source_account: str = "unknown_viral_acct"
    c2pa_signed: bool = False
    c2pa_issuer_trusted: bool = False
    audio_artifact_score: float = Field(default=0.72, ge=0, le=1)
    frame_inconsistency_score: float = Field(default=0.68, ge=0, le=1)
    media_fingerprint_seed: str = ""
    incident_id: str | None = None


class TokenRequest(BaseModel):
    username: str = "admin"
    password: str = "aegis-demo"


class DemoStartRequest(BaseModel):
    auto_play: bool = False
    beat: int = Field(default=1, ge=1, le=6)
