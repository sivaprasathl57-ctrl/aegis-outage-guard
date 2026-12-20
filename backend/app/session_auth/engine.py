from __future__ import annotations

import threading
from typing import Any

from ..schemas import utc_now_iso
from ..security import HashChainedAuditLog


class ContinuousSessionAuth:
    """M5 Continuous behavioral & context trust scorer protecting change-approval actions."""

    def __init__(self, audit_log: HashChainedAuditLog) -> None:
        self.audit = audit_log
        self._lock = threading.RLock()
        self.sessions: dict[str, dict[str, Any]] = {
            "sess-ops-001": {
                "session_id": "sess-ops-001",
                "user_id": "approver",
                "trust_score": 93.0,
                "decision": "allow",  # allow | step_up | lock
                "reasons": ["Baseline typing cadence & known device verified"],
                "break_glass_active": False,
                "updated_at": utc_now_iso(),
            }
        }
        self.hijacks_blocked = 0

    def evaluate(
        self,
        session_id: str,
        user_id: str,
        typing_dwell_delta_ms: float = 5.0,
        mouse_entropy_score: float = 0.88,
        geo_velocity_kmh: float = 0.0,
        device_known: bool = True,
        impossible_travel: bool = False,
        off_hours: bool = False,
        new_ip_asn: bool = False,
    ) -> dict[str, Any]:
        score = 100.0
        reasons: list[str] = []

        if typing_dwell_delta_ms > 45:
            penalty = min(28.0, (typing_dwell_delta_ms - 45.0) * 0.35 + 8.0)
            score -= penalty
            reasons.append(f"Keystroke dwell drift +{typing_dwell_delta_ms:.0f}ms (-{penalty:.0f} pts)")
        if mouse_entropy_score < 0.45:
            penalty = (0.45 - mouse_entropy_score) * 55.0
            score -= penalty
            reasons.append(f"Robotic/unfamiliar pointer entropy {mouse_entropy_score:.2f} (-{penalty:.0f} pts)")
        if impossible_travel or geo_velocity_kmh > 900:
            score -= 42.0
            reasons.append(f"Impossible travel detected ({geo_velocity_kmh:.0f} km/h, -42 pts)")
        if not device_known:
            score -= 22.0
            reasons.append("Unrecognized device fingerprint (-22 pts)")
        if new_ip_asn:
            score -= 14.0
            reasons.append("New autonomous system / proxy IP (-14 pts)")
        if off_hours:
            score -= 6.0
            reasons.append("Change attempt outside normal operator shift (-6 pts)")

        score = round(max(0.0, min(100.0, score)), 1)
        if score >= 75.0:
            decision = "allow"
            if not reasons:
                reasons.append("All behavioral biometrics & context signals match operator baseline")
        elif score >= 45.0:
            decision = "step_up"
        else:
            decision = "lock"

        with self._lock:
            if decision == "lock":
                self.hijacks_blocked += 1
            record = {
                "session_id": session_id,
                "user_id": user_id,
                "trust_score": score,
                "decision": decision,
                "reasons": reasons,
                "break_glass_active": False,
                "signals": {
                    "typing_dwell_delta_ms": typing_dwell_delta_ms,
                    "mouse_entropy_score": mouse_entropy_score,
                    "geo_velocity_kmh": geo_velocity_kmh,
                    "device_known": device_known,
                    "impossible_travel": impossible_travel,
                    "off_hours": off_hours,
                    "new_ip_asn": new_ip_asn,
                },
                "updated_at": utc_now_iso(),
            }
            self.sessions[session_id] = record

        if decision in ("step_up", "lock"):
            self.audit.append(
                actor=user_id,
                role="operator",
                action=f"session.{decision}",
                target=session_id,
                outcome="protected",
                details={"trust_score": score, "reasons": reasons},
            )
        return record

    def simulate_hijack(self, session_id: str = "sess-ops-001", user_id: str = "approver") -> dict[str, Any]:
        return self.evaluate(
            session_id=session_id,
            user_id=user_id,
            typing_dwell_delta_ms=118.0,
            mouse_entropy_score=0.18,
            geo_velocity_kmh=4200.0,
            device_known=False,
            impossible_travel=True,
            off_hours=True,
            new_ip_asn=True,
        )

    def reset_session(self, session_id: str = "sess-ops-001", user_id: str = "approver") -> dict[str, Any]:
        return self.evaluate(session_id=session_id, user_id=user_id)

    def break_glass(self, session_id: str, actor: str, reason: str, ticket_id: str) -> dict[str, Any]:
        with self._lock:
            rec = {
                "session_id": session_id,
                "user_id": actor,
                "trust_score": 80.0,
                "decision": "allow",
                "reasons": [f"AUDITED BREAK-GLASS active ({ticket_id}): {reason}"],
                "break_glass_active": True,
                "ticket_id": ticket_id,
                "updated_at": utc_now_iso(),
            }
            self.sessions[session_id] = rec
        self.audit.append(
            actor=actor,
            role="admin",
            action="session.break_glass",
            target=session_id,
            outcome="override_audited",
            details={"reason": reason, "ticket_id": ticket_id},
        )
        return rec

    def get_trust(self, session_id: str = "sess-ops-001") -> float:
        with self._lock:
            return float(self.sessions.get(session_id, {}).get("trust_score", 93.0))

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            return {
                "hijacks_blocked": self.hijacks_blocked,
                "sessions": list(self.sessions.values()),
                "privacy_note": "Behavioral signals are processed ephemerally as numeric scores; raw keystroke text is never captured or stored.",
            }
