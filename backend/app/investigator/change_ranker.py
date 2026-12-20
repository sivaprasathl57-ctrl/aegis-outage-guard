from __future__ import annotations

import math
from typing import Any

import networkx as nx


def rank_recent_changes(
    change_events: list[dict[str, Any]],
    anomalous_nodes: list[str],
    graph: nx.DiGraph,
    incident_time_sec: int,
) -> list[dict[str, Any]]:
    """Rank recent changes by temporal proximity, scope overlap with failing nodes, and risk similarity."""
    anom_set = set(anomalous_nodes)
    ranked: list[dict[str, Any]] = []

    for ev in change_events:
        tn = ev.get("target_node", "")
        ev_t = int(ev.get("sim_time_sec", 0))
        delta = max(0, incident_time_sec - ev_t)

        # Temporal proximity decays exponentially over ~10 min window
        temporal = math.exp(-delta / 240.0)

        # Scope overlap: direct hit or upstream of anomalous cluster
        scope = 0.0
        if tn in anom_set:
            desc = nx.descendants(graph, tn) if tn in graph else set()
            overlap_ratio = len((desc | {tn}) & anom_set) / max(1, len(anom_set))
            scope = 0.65 + 0.35 * overlap_ratio
        elif tn in graph:
            desc = nx.descendants(graph, tn)
            overlap_ratio = len(desc & anom_set) / max(1, len(anom_set))
            scope = 0.45 * overlap_ratio

        # Past failure pattern similarity heuristic (config/routing/storage changes correlate highest)
        ct = ev.get("change_type", "deploy")
        similarity = {
            "config": 0.90,
            "deploy": 0.68,
            "agent_update": 0.62,
            "security_scan": 0.30,
        }.get(ct, 0.50)

        status_boost = 0.10 if "unprotected" in str(ev.get("status", "")) or ev.get("is_bad") else 0.0
        score = min(1.0, 0.38 * temporal + 0.44 * scope + 0.18 * similarity + status_boost)

        ranked.append(
            {
                "change_id": ev.get("change_id"),
                "event_id": ev.get("event_id"),
                "title": ev.get("title"),
                "target_node": tn,
                "change_type": ct,
                "status": ev.get("status"),
                "stage_pct": ev.get("stage_pct", 100),
                "time_delta_sec": delta,
                "score": round(score, 3),
                "factors": {
                    "temporal_proximity": round(temporal, 3),
                    "scope_overlap": round(scope, 3),
                    "failure_similarity": round(similarity, 3),
                },
            }
        )

    ranked.sort(key=lambda r: r["score"], reverse=True)
    return ranked
