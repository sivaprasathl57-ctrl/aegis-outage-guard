from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PolicyState:
    freeze_active: bool = False
    freeze_label: str = ""
    kill_switch_engaged: bool = False
    kill_switch_reason: str = ""
    require_vc_for_critical: bool = False
    min_session_trust: float = 55.0
    max_error_rate_threshold: float = 0.05
    max_latency_multiplier: float = 2.5
    allowed_stages: list[int] = field(default_factory=lambda: [1, 5, 25, 100])


def evaluate_change_policy(
    policy: PolicyState,
    risk_level: str,
    bypass_gradual_rollout: bool,
    session_trust: float,
    vc_verified: bool,
) -> dict[str, Any]:
    reasons: list[str] = []
    checks: list[dict[str, Any]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "passed": passed, "detail": detail})
        if not passed:
            reasons.append(detail)

    add(
        "global_kill_switch",
        not policy.kill_switch_engaged,
        "Kill switch engaged — all changes halted" if policy.kill_switch_engaged else "Kill switch clear",
    )
    add(
        "freeze_window",
        not policy.freeze_active,
        f"Freeze window active ({policy.freeze_label})" if policy.freeze_active else "No active freeze window",
    )
    add(
        "enforce_progressive_rollout",
        not bypass_gradual_rollout,
        "Bypass attempt blocked: tooling cannot skip 1% -> 5% -> 25% -> 100% gradual rollout"
        if bypass_gradual_rollout
        else "Gradual rollout enforced (1% -> 5% -> 25% -> 100%)",
    )
    add(
        "session_trust_gate",
        session_trust >= policy.min_session_trust,
        f"Operator session trust {session_trust:.0f} below threshold {policy.min_session_trust:.0f}"
        if session_trust < policy.min_session_trust
        else f"Operator session trust verified ({session_trust:.0f}/100)",
    )
    if policy.require_vc_for_critical and risk_level == "critical":
        add(
            "verifiable_credential_role",
            vc_verified,
            "Critical change requires verified SD-JWT approver credential"
            if not vc_verified
            else "SD-JWT approver credential verified",
        )
    else:
        add("verifiable_credential_role", True, "Optional for current demo mode or non-critical risk")

    return {"passed": len(reasons) == 0, "reasons": reasons, "checks": checks}
