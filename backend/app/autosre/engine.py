from __future__ import annotations

import hashlib
import math
import threading
from typing import Any

from ..schemas import new_id, utc_now_iso


# Classic hyperscaler / AWS Builders' Library outage patterns (synthetic models)
CLOUD_OUTAGE_PATTERNS: dict[str, dict[str, Any]] = {
    "metastable-retry-storm": {
        "id": "metastable-retry-storm",
        "title": "Metastable Retry Storm (Queue Death Spiral)",
        "category": "Amplification",
        "symptom": "Transient 10s latency spike causes aggressive client retries (4.5x load), pinning queues at 100% even after origin recovers.",
        "auto_fix": "trip_retry_breaker",
        "manual_mttr_min": 140,
        "aegis_mttr_sec": 8,
        "blast_domain": "global-queue",
    },
    "az-partition-gray-failure": {
        "id": "az-partition-gray-failure",
        "title": "Availability Zone Gray Failure (Partial Packet Loss)",
        "category": "Infrastructure",
        "symptom": "AZ fd-west-1 drops 18% of packets intermittently — binary ping health checks still pass, slowly bleeding error budget across callers.",
        "auto_fix": "evacuate_az",
        "manual_mttr_min": 185,
        "aegis_mttr_sec": 6,
        "blast_domain": "fd-west-1",
    },
    "poison-pill-noisy-neighbor": {
        "id": "poison-pill-noisy-neighbor",
        "title": "Poison-Pill Request / Noisy Neighbor",
        "category": "Multi-Tenancy",
        "symptom": "One malformed tenant query exhausts CPU/memory on shared workers, degrading unrelated customers.",
        "auto_fix": "shuffle_shard_isolate",
        "manual_mttr_min": 95,
        "aegis_mttr_sec": 4,
        "blast_domain": "shared-worker-pool",
    },
    "control-plane-deadlock": {
        "id": "control-plane-deadlock",
        "title": "Control-Plane / Data-Plane Circular Dependency",
        "category": "Architecture",
        "symptom": "Control plane relies on data plane storage/auth to restart unhealthy nodes, preventing cold recovery during large disruption.",
        "auto_fix": "activate_static_stability",
        "manual_mttr_min": 310,
        "aegis_mttr_sec": 12,
        "blast_domain": "control-plane",
    },
    "bgp-anycast-route-leak": {
        "id": "bgp-anycast-route-leak",
        "title": "Regional Edge / Anycast Route Leak",
        "category": "Networking",
        "symptom": "Bad routing advertisement pulls excessive traffic into a single edge PoP, saturating TLS termination.",
        "auto_fix": "withdraw_bgp_and_failover",
        "manual_mttr_min": 120,
        "aegis_mttr_sec": 7,
        "blast_domain": "edge-pop-west",
    },
    "split-brain-leader-election": {
        "id": "split-brain-leader-election",
        "title": "Distributed Consensus / Leader Election Storm",
        "category": "Storage & State",
        "symptom": "Network jitter triggers continuous Raft/Paxos re-elections, stalling metadata writes and cascading auth timeouts.",
        "auto_fix": "pin_quorum_lease",
        "manual_mttr_min": 160,
        "aegis_mttr_sec": 9,
        "blast_domain": "fd-central-2",
    },
}


class AutoSREEngine:
    """Hyperscaler-grade self-healing primitives inspired by AWS Builders' Library."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.num_workers = 8
        self.shard_size = 2  # C(8,2) = 28 unique shuffle-sharded cells
        self.tenants = [f"tenant-{i:02d}" for i in range(1, 21)]
        self.workers: dict[str, dict[str, Any]] = {
            f"w-{i}": {"id": f"w-{i}", "healthy": True, "az": "fd-west-1" if i < 3 else ("fd-central-1" if i < 6 else "fd-east-1"), "cpu_pct": 28.0}
            for i in range(self.num_workers)
        }
        self.az_status: dict[str, dict[str, Any]] = {
            "fd-west-1": {"az": "fd-west-1", "region": "west", "traffic_pct": 34.0, "packet_loss_pct": 0.08, "p99_ms": 22.0, "status": "healthy", "evacuated": False},
            "fd-central-1": {"az": "fd-central-1", "region": "central", "traffic_pct": 33.0, "packet_loss_pct": 0.05, "p99_ms": 19.0, "status": "healthy", "evacuated": False},
            "fd-east-1": {"az": "fd-east-1", "region": "east", "traffic_pct": 33.0, "packet_loss_pct": 0.06, "p99_ms": 20.0, "status": "healthy", "evacuated": False},
        }
        self.retry_state: dict[str, Any] = {
            "base_rps": 1000,
            "incoming_rps": 1040,
            "retry_amplification": 1.04,
            "queue_depth_pct": 18.0,
            "metastable_risk": "low",
            "breaker_mode": "adaptive_normal",  # adaptive_normal | backoff_jitter | shed_retries
            "token_bucket_pct": 100.0,
            "jitter_backoff_active": False,
        }
        self.static_stability_active = False
        self.active_pattern_id: str | None = None
        self.remediation_log: list[dict[str, Any]] = []

    def _shuffle_shard(self, tenant_id: str) -> list[str]:
        """Deterministic virtual shuffle-sharding assigning each tenant k of n workers."""
        digest = hashlib.sha256(tenant_id.encode("utf-8")).digest()
        chosen: list[int] = []
        idx = 0
        while len(chosen) < self.shard_size:
            cand = digest[idx % len(digest)] % self.num_workers
            if cand not in chosen:
                chosen.append(cand)
            idx += 1
        return [f"w-{i}" for i in sorted(chosen)]

    def get_shuffle_shard_map(self, poisoned_tenant: str | None = None) -> dict[str, Any]:
        with self._lock:
            assignments = {t: self._shuffle_shard(t) for t in self.tenants}
            poisoned_workers = set(assignments[poisoned_tenant]) if poisoned_tenant and poisoned_tenant in assignments else set()
            # Without shuffle sharding: 100% of tenants hit!
            # With shuffle sharding: only tenants sharing ALL workers with poisoned tenant lose full capacity
            fully_impacted = []
            partially_impacted = []
            completely_unaffected = []
            for t, ws in assignments.items():
                overlap = len(set(ws) & poisoned_workers)
                if overlap == self.shard_size and poisoned_workers:
                    fully_impacted.append(t)
                elif overlap > 0 and poisoned_workers:
                    partially_impacted.append(t)
                else:
                    completely_unaffected.append(t)
            total = len(self.tenants)
            blast_without_pct = 100.0 if poisoned_tenant else 0.0
            blast_with_pct = round(len(fully_impacted) / max(1, total) * 100.0, 1)
            return {
                "workers": self.num_workers,
                "shard_size": self.shard_size,
                "unique_cells": math.comb(self.num_workers, self.shard_size),
                "poisoned_tenant": poisoned_tenant,
                "poisoned_workers": sorted(poisoned_workers),
                "assignments": assignments,
                "fully_impacted_tenants": fully_impacted,
                "partially_impacted_tenants": partially_impacted,
                "unaffected_tenants": completely_unaffected,
                "blast_radius_without_sharding_pct": blast_without_pct,
                "blast_radius_with_sharding_pct": blast_with_pct,
                "customers_protected_pct": round(100.0 - blast_with_pct, 1),
            }

    def trigger_pattern(self, pattern_id: str) -> dict[str, Any]:
        if pattern_id not in CLOUD_OUTAGE_PATTERNS:
            raise ValueError(f"Unknown cloud outage pattern: {pattern_id}")
        pat = CLOUD_OUTAGE_PATTERNS[pattern_id]
        with self._lock:
            self.active_pattern_id = pattern_id
            if pattern_id == "metastable-retry-storm":
                self.retry_state.update(
                    {
                        "incoming_rps": 4650,
                        "retry_amplification": 4.65,
                        "queue_depth_pct": 97.4,
                        "metastable_risk": "critical",
                        "breaker_mode": "adaptive_normal",
                        "token_bucket_pct": 12.0,
                        "jitter_backoff_active": False,
                    }
                )
            elif pattern_id == "az-partition-gray-failure":
                self.az_status["fd-west-1"].update(
                    {"packet_loss_pct": 18.4, "p99_ms": 1480.0, "status": "gray_failure", "evacuated": False}
                )
            elif pattern_id == "poison-pill-noisy-neighbor":
                for wid in self._shuffle_shard("tenant-03"):
                    self.workers[wid]["cpu_pct"] = 99.0
                    self.workers[wid]["healthy"] = False
            elif pattern_id == "control-plane-deadlock":
                self.static_stability_active = False
            self._log("pattern.triggered", pattern_id, "warning", pat["symptom"])
            return self.get_state()

    def detect_gray_failures(self) -> list[dict[str, Any]]:
        """Spot subtle partial failures (high packet loss / tail p99) missed by binary ping checks."""
        findings = []
        with self._lock:
            for az, info in self.az_status.items():
                if not info["evacuated"] and (info["packet_loss_pct"] >= 3.0 or info["p99_ms"] >= 250.0):
                    findings.append(
                        {
                            "az": az,
                            "type": "gray_failure",
                            "ping_health": "PASS (MISLEADING)",
                            "packet_loss_pct": info["packet_loss_pct"],
                            "p99_ms": info["p99_ms"],
                            "recommended_action": f"evacuate_az:{az}",
                            "severity": "critical",
                        }
                    )
        return findings

    def execute_remediation(self, action: str, target: str = "fd-west-1") -> dict[str, Any]:
        """Closed-loop automated self-healing actions that cut MTTR from hours to seconds."""
        with self._lock:
            if action == "evacuate_az":
                if target not in self.az_status:
                    raise ValueError(f"Unknown AZ: {target}")
                self.az_status[target]["traffic_pct"] = 0.0
                self.az_status[target]["evacuated"] = True
                self.az_status[target]["status"] = "evacuated_safe"
                others = [k for k in self.az_status if k != target and not self.az_status[k]["evacuated"]]
                share = round(100.0 / max(1, len(others)), 1)
                for o in others:
                    self.az_status[o]["traffic_pct"] = share
                detail = f"Evacuated {target} in 6.0s; shifted 100% traffic cleanly to {', '.join(others)} using pre-provisioned static-stability capacity."
                self._log("remediation.evacuate_az", target, "healed", detail)
            elif action == "trip_retry_breaker":
                self.retry_state.update(
                    {
                        "incoming_rps": 1080,
                        "retry_amplification": 1.08,
                        "queue_depth_pct": 21.0,
                        "metastable_risk": "contained",
                        "breaker_mode": "shed_retries",
                        "token_bucket_pct": 85.0,
                        "jitter_backoff_active": True,
                    }
                )
                detail = "Tripped adaptive retry-storm breaker + exponential backoff with full jitter in 8.0s. Queue drained 97.4% -> 21.0%."
                self._log("remediation.trip_retry_breaker", "global-queue", "healed", detail)
            elif action == "shuffle_shard_isolate":
                for w in self.workers.values():
                    w["cpu_pct"] = 28.0
                    w["healthy"] = True
                detail = "Poisoned tenant quarantined into isolated 2-worker cell; 96%+ unrelated tenants remained completely healthy throughout."
                self._log("remediation.shuffle_shard_isolate", "tenant-03", "healed", detail)
            elif action == "activate_static_stability":
                self.static_stability_active = True
                detail = "Decoupled data plane from degraded control plane using pre-baked static routing & DNS snapshots."
                self._log("remediation.activate_static_stability", "control-plane", "healed", detail)
            elif action in ("withdraw_bgp_and_failover", "pin_quorum_lease"):
                detail = f"Executed automated playbook '{action}' in < 9s; regional SLAs restored."
                self._log(f"remediation.{action}", target, "healed", detail)
            else:
                raise ValueError(f"Unknown remediation action: {action}")

            self.active_pattern_id = None
            return {"action": action, "target": target, "status": "healed", "detail": detail, "state": self.get_state()}

    def reset(self) -> dict[str, Any]:
        with self._lock:
            self.__init__()
            return self.get_state()

    def _log(self, event: str, target: str, status: str, detail: str) -> None:
        self.remediation_log.insert(
            0,
            {
                "id": new_id("sre"),
                "ts": utc_now_iso(),
                "event": event,
                "target": target,
                "status": status,
                "detail": detail,
            },
        )
        self.remediation_log = self.remediation_log[:40]

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            poisoned = "tenant-03" if self.active_pattern_id == "poison-pill-noisy-neighbor" else None
            return {
                "active_pattern_id": self.active_pattern_id,
                "patterns": list(CLOUD_OUTAGE_PATTERNS.values()),
                "az_status": list(self.az_status.values()),
                "gray_failures": self.detect_gray_failures(),
                "retry_breaker": dict(self.retry_state),
                "static_stability_active": self.static_stability_active,
                "shuffle_sharding": self.get_shuffle_shard_map(poisoned_tenant=poisoned),
                "remediation_log": list(self.remediation_log),
            }
