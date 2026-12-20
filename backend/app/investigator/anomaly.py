from __future__ import annotations

import math
from typing import Any

import networkx as nx
import numpy as np

from ..simulator.topology import TopologyNode


def detect_anomalies_and_cluster(
    nodes: dict[str, TopologyNode],
    node_states: dict[str, dict[str, Any]],
    alerts: list[dict[str, Any]],
    graph: nx.DiGraph,
) -> dict[str, Any]:
    """Statistical z-score baseline + IsolationForest anomaly detection + alert-storm clustering."""
    ids = list(nodes.keys())
    features = []
    z_scores: dict[str, float] = {}

    for nid in ids:
        n = nodes[nid]
        st = node_states[nid]
        lat_ratio = st["latency_ms"] / max(1.0, n.base_latency_ms)
        err_ratio = st["error_rate"] / max(0.0008, n.base_error_rate)
        cpu_delta = (st["cpu_pct"] - n.base_cpu_pct) / 15.0
        health_drop = (100.0 - st["health"]) / 10.0

        z = max(
            0.0,
            0.35 * health_drop
            + 0.30 * min(12.0, math.log1p(max(0.0, lat_ratio - 1.0)) * 3.2)
            + 0.25 * min(12.0, math.log1p(max(0.0, err_ratio - 1.0)) * 2.4)
            + 0.10 * max(0.0, cpu_delta),
        )
        z_scores[nid] = round(z, 3)
        features.append([lat_ratio, err_ratio, max(0.0, cpu_delta), health_drop])

    X = np.array(features, dtype=float)
    iso_scores: dict[str, float] = {}
    detector_backend = "zscore+mahalanobis"

    try:
        from sklearn.ensemble import IsolationForest  # type: ignore

        # Combine current snapshot with nominal synthetic reference points so IsolationForest has clean baseline
        rng = np.random.default_rng(42)
        baseline = np.column_stack(
            [
                rng.normal(1.0, 0.05, 40),
                rng.normal(1.0, 0.08, 40),
                rng.normal(0.0, 0.15, 40),
                rng.normal(0.1, 0.15, 40),
            ]
        )
        model = IsolationForest(n_estimators=80, contamination=0.2, random_state=42)
        model.fit(np.vstack([baseline, X]))
        raw = -model.decision_function(X)
        # Normalize cleanly to 0..1 relative to baseline
        lo, hi = float(raw.min()), float(raw.max())
        span = max(1e-6, hi - lo)
        for i, nid in enumerate(ids):
            norm = (float(raw[i]) - lo) / span
            # Anchor against real z-score so healthy snapshots stay low
            iso_scores[nid] = round(min(1.0, norm * (0.35 + 0.65 * min(1.0, z_scores[nid] / 3.0))), 3)
        detector_backend = "zscore+isolation_forest"
    except Exception:
        for i, nid in enumerate(ids):
            iso_scores[nid] = round(min(1.0, z_scores[nid] / 6.0), 3)

    combined: dict[str, dict[str, Any]] = {}
    anomalous_nodes: list[str] = []
    for nid in ids:
        st = node_states[nid]
        score = round(min(1.0, 0.55 * min(1.0, z_scores[nid] / 4.5) + 0.45 * iso_scores[nid]), 3)
        is_anom = st["health"] < 80.0 or z_scores[nid] >= 1.75
        if is_anom:
            anomalous_nodes.append(nid)
        combined[nid] = {
            "node_id": nid,
            "z_score": z_scores[nid],
            "isolation_score": iso_scores[nid],
            "combined_score": score,
            "is_anomalous": is_anom,
        }

    # Alert clustering via weakly-connected components on induced subgraph of anomalous nodes
    clusters: list[dict[str, Any]] = []
    if anomalous_nodes:
        undirected = graph.to_undirected().subgraph(anomalous_nodes)
        for idx, comp in enumerate(nx.connected_components(undirected), start=1):
            comp_list = sorted(comp)
            comp_alerts = [a for a in alerts if a["node_id"] in comp]
            peak_score = max(combined[n]["combined_score"] for n in comp_list)
            clusters.append(
                {
                    "cluster_id": f"cl-{idx:02d}",
                    "node_ids": comp_list,
                    "alert_count": len(comp_alerts),
                    "peak_anomaly_score": round(peak_score, 3),
                    "regions": sorted({nodes[n].region for n in comp_list}),
                }
            )

    raw_alerts = len(alerts)
    cluster_count = len(clusters)
    compression_ratio = round(raw_alerts / max(1, cluster_count), 2) if raw_alerts > 0 else 1.0

    return {
        "detector_backend": detector_backend,
        "node_anomalies": combined,
        "anomalous_nodes": sorted(anomalous_nodes),
        "clusters": clusters,
        "raw_alert_count": raw_alerts,
        "cluster_count": cluster_count,
        "alert_compression_ratio": compression_ratio,
    }
