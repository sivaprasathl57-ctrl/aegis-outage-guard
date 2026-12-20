from __future__ import annotations

import threading
from typing import Any

from ..event_bus import EventBus
from ..schemas import CanonicalEvent, new_id, utc_now_iso
from ..security import HashChainedAuditLog
from ..simulator.engine import CitySimulator
from .policy import PolicyState, evaluate_change_policy


class SafeChangeGuard:
    """M2 Safe Change Guard: progressive 1%->5%->25%->100% rollout, health gates, auto-rollback."""

    STAGES = [1, 5, 25, 100]

    def __init__(
        self,
        simulator: CitySimulator,
        event_bus: EventBus,
        audit_log: HashChainedAuditLog,
    ) -> None:
        self.sim = simulator
        self.bus = event_bus
        self.audit = audit_log
        self._lock = threading.RLock()
        self.policy = PolicyState()
        self.changes: dict[str, dict[str, Any]] = {}
        self.bypass_attempts_blocked = 0
        self.rollbacks_executed = 0

    def create_change(
        self,
        title: str,
        change_type: str,
        target_node: str,
        region: str,
        fault_domain: str,
        risk_level: str,
        author: str,
        is_bad: bool = False,
        bypass_gradual_rollout: bool = False,
        session_trust: float = 92.0,
        vc_verified: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            eval_res = evaluate_change_policy(
                self.policy,
                risk_level=risk_level,
                bypass_gradual_rollout=bypass_gradual_rollout,
                session_trust=session_trust,
                vc_verified=vc_verified,
            )
            cid = new_id("chg")
            if bypass_gradual_rollout:
                self.bypass_attempts_blocked += 1

            status = "canary_1pct" if eval_res["passed"] else "blocked_by_policy"
            stage_pct = 1 if eval_res["passed"] else 0

            record: dict[str, Any] = {
                "change_id": cid,
                "title": title,
                "change_type": change_type,
                "target_node": target_node,
                "region": region,
                "fault_domain": fault_domain,
                "risk_level": risk_level,
                "author": author,
                "is_bad": is_bad,
                "bypass_requested": bypass_gradual_rollout,
                "stage_pct": stage_pct,
                "stages_history": [
                    {
                        "stage_pct": stage_pct,
                        "status": status,
                        "ts": utc_now_iso(),
                        "error_rate": 0.002,
                        "latency_ms": 19.0,
                        "note": "Initial policy gate passed — deployed to 1% canary fault domain"
                        if eval_res["passed"]
                        else "; ".join(eval_res["reasons"]),
                    }
                ],
                "status": status,
                "policy": eval_res,
                "metadata": metadata or {},
                "created_at": utc_now_iso(),
                "updated_at": utc_now_iso(),
            }
            self.changes[cid] = record

            self.bus.publish(
                CanonicalEvent(
                    stream="aegis.changes",
                    event_type="guard.change_created" if eval_res["passed"] else "guard.change_blocked",
                    sim_time_sec=self.sim.sim_time_sec,
                    source_module="m2.guard",
                    node_id=target_node,
                    region=region,
                    fault_domain=fault_domain,
                    severity="critical" if bypass_gradual_rollout else ("high" if not eval_res["passed"] else "info"),
                    payload=record,
                )
            )
            self.audit.append(
                actor=author,
                role="operator",
                action="guard.bypass_attempt" if bypass_gradual_rollout else "guard.change_submit",
                target=f"{cid}:{target_node}",
                outcome="blocked" if not eval_res["passed"] else "allowed_1pct",
                details={"title": title, "reasons": eval_res["reasons"]},
            )
            self.sim.emit_change_event(
                title=title,
                target_node=target_node,
                change_type=change_type,
                region=region,
                fault_domain=fault_domain,
                is_bad=is_bad,
                stage_pct=stage_pct,
                status=status,
                change_id=cid,
            )
            return dict(record)

    def advance_change(self, change_id: str) -> dict[str, Any]:
        with self._lock:
            if change_id not in self.changes:
                raise KeyError(f"Unknown change: {change_id}")
            chg = self.changes[change_id]
            if chg["status"] in ("rolled_back", "blocked_by_policy", "completed"):
                return dict(chg)
            if self.policy.kill_switch_engaged:
                return self.rollback_change(change_id, reason="Global kill switch engaged")

            # Health gate evaluation at current canary stage
            if chg["is_bad"]:
                self.rollbacks_executed += 1
                err_rate = 0.24
                latency = 340.0
                chg["status"] = "rolled_back"
                chg["stages_history"].append(
                    {
                        "stage_pct": chg["stage_pct"],
                        "status": "rolled_back",
                        "ts": utc_now_iso(),
                        "error_rate": err_rate,
                        "latency_ms": latency,
                        "note": f"Health gate FAILED at {chg['stage_pct']}% (err=24.0% > 5.0%, lat=340ms). Auto-rolled back in 48s; blast radius contained to {chg['fault_domain']}.",
                    }
                )
                chg["updated_at"] = utc_now_iso()
                self.sim.emit_change_event(
                    title=chg["title"],
                    target_node=chg["target_node"],
                    change_type=chg["change_type"],
                    region=chg["region"],
                    fault_domain=chg["fault_domain"],
                    is_bad=True,
                    stage_pct=chg["stage_pct"],
                    status="rolled_back",
                    change_id=change_id,
                )
                # Keep node lightly marked as contained
                if chg["target_node"] in self.sim.node_states:
                    self.sim.node_states[chg["target_node"]]["health"] = 97.4
                    self.sim.node_states[chg["target_node"]]["status"] = "contained"
                self.audit.append(
                    actor="safe-change-guard",
                    role="system",
                    action="guard.auto_rollback",
                    target=f"{change_id}:{chg['target_node']}",
                    outcome="contained",
                    details={"stage_pct": chg["stage_pct"], "error_rate": err_rate, "latency_ms": latency},
                )
                self.bus.publish(
                    CanonicalEvent(
                        stream="aegis.changes",
                        event_type="guard.auto_rollback",
                        sim_time_sec=self.sim.sim_time_sec,
                        source_module="m2.guard",
                        node_id=chg["target_node"],
                        region=chg["region"],
                        fault_domain=chg["fault_domain"],
                        severity="high",
                        payload={"change_id": change_id, "stage_pct": chg["stage_pct"], "error_rate": err_rate},
                    )
                )
                return dict(chg)

            # Healthy promotion to next stage
            curr = chg["stage_pct"]
            next_idx = self.STAGES.index(curr) + 1 if curr in self.STAGES else 0
            if next_idx >= len(self.STAGES):
                chg["status"] = "completed"
                chg["updated_at"] = utc_now_iso()
                return dict(chg)
            next_stage = self.STAGES[next_idx]
            chg["stage_pct"] = next_stage
            chg["status"] = "completed" if next_stage == 100 else f"rolling_{next_stage}pct"
            chg["stages_history"].append(
                {
                    "stage_pct": next_stage,
                    "status": chg["status"],
                    "ts": utc_now_iso(),
                    "error_rate": 0.002,
                    "latency_ms": 21.0,
                    "note": f"Health gate PASSED — promoted to {next_stage}% across fault domains.",
                }
            )
            chg["updated_at"] = utc_now_iso()
            self.sim.emit_change_event(
                title=chg["title"],
                target_node=chg["target_node"],
                change_type=chg["change_type"],
                region=chg["region"],
                fault_domain=chg["fault_domain"],
                is_bad=False,
                stage_pct=next_stage,
                status=chg["status"],
                change_id=change_id,
            )
            return dict(chg)

    def rollback_change(self, change_id: str, reason: str = "Manual operator rollback") -> dict[str, Any]:
        with self._lock:
            if change_id not in self.changes:
                raise KeyError(f"Unknown change: {change_id}")
            chg = self.changes[change_id]
            chg["status"] = "rolled_back"
            self.rollbacks_executed += 1
            chg["stages_history"].append(
                {
                    "stage_pct": chg["stage_pct"],
                    "status": "rolled_back",
                    "ts": utc_now_iso(),
                    "error_rate": 0.01,
                    "latency_ms": 28.0,
                    "note": f"Rolled back: {reason}",
                }
            )
            chg["updated_at"] = utc_now_iso()
            self.audit.append(
                actor="operator",
                role="approver",
                action="guard.manual_rollback",
                target=change_id,
                outcome="rolled_back",
                details={"reason": reason},
            )
            return dict(chg)

    def set_kill_switch(self, engaged: bool, reason: str, actor: str = "admin") -> dict[str, Any]:
        with self._lock:
            self.policy.kill_switch_engaged = engaged
            self.policy.kill_switch_reason = reason if engaged else ""
            rolled_back = []
            if engaged:
                for cid, chg in self.changes.items():
                    if chg["status"].startswith("canary") or chg["status"].startswith("rolling"):
                        self.rollback_change(cid, reason=f"Kill switch: {reason}")
                        rolled_back.append(cid)
            self.audit.append(
                actor=actor,
                role="admin",
                action="guard.kill_switch",
                target="global",
                outcome="engaged" if engaged else "released",
                details={"reason": reason, "rolled_back": rolled_back},
            )
            return self.get_state()

    def set_freeze_window(self, active: bool, label: str, actor: str = "approver") -> dict[str, Any]:
        with self._lock:
            self.policy.freeze_active = active
            self.policy.freeze_label = label if active else ""
            self.audit.append(
                actor=actor,
                role="approver",
                action="guard.freeze_window",
                target="global",
                outcome="active" if active else "lifted",
                details={"label": label},
            )
            return self.get_state()

    def list_changes(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(c) for c in reversed(list(self.changes.values()))]

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            return {
                "policy": {
                    "freeze_active": self.policy.freeze_active,
                    "freeze_label": self.policy.freeze_label,
                    "kill_switch_engaged": self.policy.kill_switch_engaged,
                    "kill_switch_reason": self.policy.kill_switch_reason,
                    "require_vc_for_critical": self.policy.require_vc_for_critical,
                    "min_session_trust": self.policy.min_session_trust,
                    "allowed_stages": self.policy.allowed_stages,
                },
                "bypass_attempts_blocked": self.bypass_attempts_blocked,
                "rollbacks_executed": self.rollbacks_executed,
                "changes": self.list_changes(),
            }
