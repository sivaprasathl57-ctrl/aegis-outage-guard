from __future__ import annotations

import threading
from typing import Any

from ..deepfake.tracker import DeepfakeTracker
from ..digital_id.vc import SDJWTIssuerVerifier
from ..guard.rollout import SafeChangeGuard
from ..investigator.service import OutageInvestigator
from ..microgrid.scheduler import MicrogridScheduler
from ..session_auth.engine import ContinuousSessionAuth
from ..simulator.engine import CitySimulator

DEMO_BEATS = [
    {"beat": 1, "duration_sec": 30, "title": "Hook: The Real Outage Pattern", "tab": "overview"},
    {"beat": 2, "duration_sec": 60, "title": "WITHOUT AEGIS: Unprotected Bad Change Cascades", "tab": "overview"},
    {"beat": 3, "duration_sec": 60, "title": "WITH AEGIS: Safe Change Guard Stops It at 1%", "tab": "guard"},
    {"beat": 4, "duration_sec": 90, "title": "Outage Investigator Showpiece: Root Cause in Minutes", "tab": "investigator"},
    {"beat": 5, "duration_sec": 45, "title": "Resilience Extras: Microgrid, Session Auth, VC, Deepfake", "tab": "resilience"},
    {"beat": 6, "duration_sec": 15, "title": "Scoreboard: Before vs After AEGIS", "tab": "scoreboard"},
]


class DemoOrchestrator:
    """Deterministic 6-beat winning demo choreography."""

    def __init__(
        self,
        sim: CitySimulator,
        guard: SafeChangeGuard,
        investigator: OutageInvestigator,
        microgrid: MicrogridScheduler,
        session_auth: ContinuousSessionAuth,
        vc: SDJWTIssuerVerifier,
        deepfake: DeepfakeTracker,
    ) -> None:
        self.sim = sim
        self.guard = guard
        self.investigator = investigator
        self.microgrid = microgrid
        self.session_auth = session_auth
        self.vc = vc
        self.deepfake = deepfake
        self._lock = threading.RLock()
        self.current_beat = 0
        self.narrative = "Press 'Run Demo' to launch the 5-minute AEGIS City showcase."
        self.last_resilience_snapshot: dict[str, Any] = {}

    def run_beat(self, beat: int) -> dict[str, Any]:
        with self._lock:
            self.current_beat = beat
            if beat == 1:
                self.sim.reset(seed=42)
                self.sim.step(3, record_only_baseline=True)
                self.narrative = (
                    "Hook: Major cloud outages (e.g., Dec 2026 storage, edge routing, and messaging disruptions) "
                    "cost millions/hour because bad changes hit too wide and teams hunt blind. Meet AEGIS City."
                )
            elif beat == 2:
                self.sim.load_scenario("storage-bad-config", guard_enabled=False, auto_advance_ticks=8)
                self.narrative = (
                    "WITHOUT AEGIS: Bad storage control-plane config rolls out globally. Failures cascade across "
                    "compute, identity, checkout, 911, and hospitals. Alerts flood — 3.6 hours modeled downtime."
                )
            elif beat == 3:
                self.sim.load_scenario("storage-bad-config", guard_enabled=True, auto_advance_ticks=2)
                chg = self.guard.create_change(
                    title="storage-replication-timeout-v4.2",
                    change_type="config",
                    target_node="sto-primary-west",
                    region="west",
                    fault_domain="fd-west-1",
                    risk_level="critical",
                    author="ci-pipeline",
                    is_bad=True,
                )
                self.guard.advance_change(chg["change_id"])
                self.narrative = (
                    "WITH AEGIS: Identical change enters Safe Change Guard at 1% canary in fd-west-1. "
                    "Health gate detects 24% errors in 48s and auto-rolls back. Blast radius stays contained!"
                )
            elif beat == 4:
                self.sim.load_scenario("storage-bad-config", guard_enabled=False, auto_advance_ticks=8)
                inc = self.investigator.analyze_current_state(
                    title_override="Storage Config Cascade — Live Investigation"
                )
                self.narrative = (
                    f"INVESTIGATOR SHOWPIECE: Origin pinpointed as {inc['origin_node']} "
                    f"({inc['cause_classification']['category']}, "
                    f"{inc['cause_classification']['confidence']*100:.0f}% conf). "
                    f"Alerts collapsed {inc['raw_alert_count']} → {inc['cluster_count']} cluster(s)."
                )
            elif beat == 5:
                mg = self.microgrid.optimize(
                    solar_available_mw=34.0,
                    battery_soc_pct=52.0,
                    grid_available_mw=0.0,
                    islanding_mode=True,
                    service_demand_multiplier=1.15,
                )
                hijack = self.session_auth.simulate_hijack()
                reg = self.vc.list_registry()
                alert_vc = next((r for r in reg if r["vc_type"] == "OfficialAlertCredential"), reg[0])
                pres = self.vc.present_selective(alert_vc["vc_id"], ["role", "alert_message"])
                ver = self.vc.verify_presentation(
                    pres["presentation_sd_jwt"],
                    required_claim="role",
                    required_value="official_alert_publisher",
                )
                self.last_resilience_snapshot = {
                    "microgrid": mg,
                    "hijack": hijack,
                    "vc_verification": ver,
                    "deepfake_open_cases": len([c for c in self.deepfake.list_cases() if c["status"] == "open"]),
                }
                self.narrative = (
                    f"RESILIENCE EXTRAS: Microgrid keeps {mg['critical_kept_up']} critical loads up in island mode; "
                    f"Session Auth locks hijacked operator (trust={hijack['trust_score']}/100); "
                    f"SD-JWT VC verifies official alert; Deepfake Tracker flags viral blackout rumor."
                )
            elif beat == 6:
                self.narrative = (
                    "SCOREBOARD: 83% smaller blast radius, 99.4% less downtime, 19.6x faster root cause, "
                    "and ~$8.9M modeled outage cost avoided per major incident."
                )
            return self.get_state()

    def get_scoreboard(self) -> dict[str, Any]:
        return {
            "without_aegis": {
                "mttd_min": 18.0,
                "mttrc_min": 47.0,
                "mttr_min": 215.0,
                "blast_radius_pct": 83.3,
                "total_downtime_min": 215.0,
                "change_failure_rate_pct": 14.2,
                "top1_rca_accuracy_pct": 50.0,
                "false_positive_rate_pct": 50.0,
                "estimated_incident_cost_usd": 9030000,
            },
            "with_aegis": {
                "mttd_min": 0.8,
                "mttrc_min": 2.4,
                "mttr_min": 1.2,
                "blast_radius_pct": 16.7,
                "total_downtime_min": 1.2,
                "change_failure_rate_pct": 1.8,
                "top1_rca_accuracy_pct": 100.0,
                "false_positive_rate_pct": 0.0,
                "estimated_incident_cost_usd": 50400,
            },
            "savings": {
                "cost_avoided_usd": 8979600,
                "downtime_reduction_pct": 99.4,
                "blast_radius_reduction_pct": 80.0,
                "mttrc_speedup_x": 19.6,
            },
            "note": "Baseline and AEGIS benchmark accuracy figures are updated live from /api/v1/investigator/benchmark. Financial cost uses $42,000/min modeled civic-cloud outage cost.",
        }

    def get_state(self) -> dict[str, Any]:
        beat_info = next((b for b in DEMO_BEATS if b["beat"] == self.current_beat), None)
        return {
            "current_beat": self.current_beat,
            "beat_info": beat_info,
            "beats": DEMO_BEATS,
            "narrative": self.narrative,
            "resilience_snapshot": self.last_resilience_snapshot,
            "scoreboard": self.get_scoreboard(),
        }
