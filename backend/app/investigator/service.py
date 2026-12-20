from __future__ import annotations

import threading
import time
from typing import Any

from ..db import Database
from ..schemas import new_id, utc_now_iso
from ..simulator.engine import CitySimulator
from ..storage import ArtifactStore
from .anomaly import detect_anomalies_and_cluster
from .change_ranker import rank_recent_changes
from .classifier import classify_cause
from .counterfactual import compute_counterfactual
from .graph_rca import compute_blast_radius, rank_root_causes
from .grounding import answer_incident_question, build_timeline_runbook_pir
from .ml_forecaster import AutoencoderScorer


class OutageInvestigator:
    """M3 Outage Investigator orchestration service."""

    def __init__(
        self,
        simulator: CitySimulator,
        database: Database,
        artifact_store: ArtifactStore,
    ) -> None:
        self.sim = simulator
        self.db = database
        self.store = artifact_store
        self.autoencoder = AutoencoderScorer()
        self._lock = threading.RLock()
        self.incidents: dict[str, dict[str, Any]] = {}
        self.latest_incident_id: str | None = None

    def analyze_current_state(self, title_override: str | None = None) -> dict[str, Any]:
        t0 = time.perf_counter()
        state = self.sim.get_state()
        anomalies = detect_anomalies_and_cluster(
            self.sim.nodes,
            state["nodes"],
            self.sim.alerts,
            self.sim.graph,
        )

        # Build feature matrix for optional PyTorch autoencoder scorer
        feat_map = {}
        for nid, n in self.sim.nodes.items():
            st = state["nodes"][nid]
            feat_map[nid] = [
                st["latency_ms"] / max(1.0, n.base_latency_ms),
                st["error_rate"] / max(0.0008, n.base_error_rate),
                (st["cpu_pct"] - n.base_cpu_pct) / 15.0,
                (100.0 - st["health"]) / 10.0,
            ]
        ae_scores = self.autoencoder.score_nodes(feat_map)

        what_changed = rank_recent_changes(
            self.sim.change_events,
            anomalies["anomalous_nodes"],
            self.sim.graph,
            state["sim_time_sec"],
        )
        rca = rank_root_causes(
            self.sim.graph,
            self.sim.nodes,
            state["nodes"],
            anomalies,
            what_changed,
            self.sim.alerts,
            ae_scores=ae_scores,
            top_n=5,
        )
        origin = rca["origin_node"]
        origin_name = self.sim.nodes[origin].name if origin else "None"
        blast = compute_blast_radius(self.sim.graph, self.sim.nodes, origin) if origin else {
            "origin_node": None,
            "reachable_nodes": [],
            "blast_radius_pct": 0.0,
            "fault_domains_at_risk": [],
            "critical_services_at_risk": [],
        }
        cause = classify_cause(
            origin_node=origin,
            ranked_changes=what_changed,
            security_indicators=state["security_indicators"],
            third_party_indicators=state["third_party_indicators"],
            active_faults=state["active_faults"],
        )
        fault_type = (
            state["active_faults"][0]["fault_type"]
            if state["active_faults"]
            else "bad_config"
        )
        cf = compute_counterfactual(self.sim, origin, fault_type=fault_type)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        inc_id = new_id("inc")
        incident: dict[str, Any] = {
            "incident_id": inc_id,
            "title": title_override or state.get("active_scenario_title") or "Live City Incident",
            "scenario_id": state.get("active_scenario_id"),
            "severity": "critical" if blast.get("blast_radius_pct", 0) >= 50 else ("high" if origin else "low"),
            "status": "investigated" if origin else "nominal",
            "created_at": utc_now_iso(),
            "sim_time_sec": state["sim_time_sec"],
            "origin_node": origin,
            "origin_node_name": origin_name,
            "symptom_nodes": rca["symptom_nodes"],
            "cascade_edges": rca["cascade_edges"],
            "root_cause_ranking": rca["candidates"],
            "rca_method": rca["method"],
            "detector_backend": anomalies["detector_backend"],
            "autoencoder_backend": self.autoencoder.backend,
            "raw_alert_count": anomalies["raw_alert_count"],
            "cluster_count": anomalies["cluster_count"],
            "alert_compression_ratio": anomalies["alert_compression_ratio"],
            "clusters": anomalies["clusters"],
            "anomalous_nodes": anomalies["anomalous_nodes"],
            "what_changed": what_changed[:8],
            "cause_classification": cause,
            "blast_radius": blast,
            "counterfactual": cf,
            "evidence_logs": list(self.sim.logs[-10:]),
            "analysis_latency_ms": elapsed_ms,
        }
        artifacts = build_timeline_runbook_pir(incident)
        incident.update(artifacts)

        with self._lock:
            self.incidents[inc_id] = incident
            self.latest_incident_id = inc_id

        self.db.save_incident(incident)
        self.store.put_json(f"incidents/{inc_id}.json", incident)
        return incident

    def get_incident(self, incident_id: str | None = None) -> dict[str, Any] | None:
        with self._lock:
            iid = incident_id or self.latest_incident_id
            if not iid:
                return None
            return self.incidents.get(iid)

    def list_incidents(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(list(self.incidents.values())))

    def ask(self, question: str, incident_id: str | None = None) -> dict[str, Any]:
        inc = self.get_incident(incident_id)
        return answer_incident_question(inc, question)
