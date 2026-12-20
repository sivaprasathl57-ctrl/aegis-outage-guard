from __future__ import annotations

from typing import Any

import networkx as nx

from ..simulator.topology import LAYER_ORDER, TopologyNode


def compute_blast_radius(
    graph: nx.DiGraph,
    nodes: dict[str, TopologyNode],
    origin_node: str,
) -> dict[str, Any]:
    if origin_node not in graph:
        return {
            "origin_node": origin_node,
            "reachable_nodes": [],
            "blast_radius_pct": 0.0,
            "fault_domains_at_risk": [],
            "critical_services_at_risk": [],
        }
    desc = nx.descendants(graph, origin_node)
    reachable = sorted({origin_node, *desc})
    all_fds = {n.fault_domain for n in nodes.values()}
    fds_at_risk = sorted({nodes[nid].fault_domain for nid in reachable})
    crit = sorted(
        [
            nid
            for nid in reachable
            if nodes[nid].layer == "citizen" and nodes[nid].criticality >= 4
        ]
    )
    return {
        "origin_node": origin_node,
        "reachable_nodes": reachable,
        "reachable_count": len(reachable),
        "total_nodes": len(nodes),
        "blast_radius_pct": round(len(fds_at_risk) / max(1, len(all_fds)) * 100.0, 1),
        "fault_domains_at_risk": fds_at_risk,
        "critical_services_at_risk": crit,
    }


def rank_root_causes(
    graph: nx.DiGraph,
    nodes: dict[str, TopologyNode],
    node_states: dict[str, dict[str, Any]],
    anomalies: dict[str, Any],
    ranked_changes: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    ae_scores: dict[str, float] | None = None,
    top_n: int = 5,
) -> dict[str, Any]:
    """Graph-based causal RCA using reverse Personalized PageRank + upstream-origin evidence."""
    anom_map = anomalies["node_anomalies"]
    anom_nodes = anomalies["anomalous_nodes"]

    if not anom_nodes:
        return {
            "candidates": [],
            "origin_node": None,
            "symptom_nodes": [],
            "cascade_edges": [],
            "method": "reverse_personalized_pagerank+causal_evidence",
        }

    # Earliest alert timestamp per node
    first_alert: dict[str, int] = {}
    for a in alerts:
        nid = a["node_id"]
        t = int(a.get("sim_time_sec", 0))
        if nid not in first_alert or t < first_alert[nid]:
            first_alert[nid] = t
    min_t = min(first_alert.values()) if first_alert else 0
    max_t = max(first_alert.values()) if first_alert else 1
    t_span = max(1, max_t - min_t)

    # Reverse graph so mass flows from DOWNSTREAM SYMPTOMS -> UPSTREAM CAUSES
    rev = graph.reverse(copy=True)
    personalization = {}
    for nid in nodes:
        if nid in anom_nodes:
            personalization[nid] = max(0.05, float(anom_map[nid]["combined_score"]))
        else:
            personalization[nid] = 0.001

    ppr = nx.pagerank(rev, alpha=0.82, personalization=personalization, weight="weight")
    ppr_max = max(ppr.values()) if ppr else 1.0

    change_boost_map: dict[str, float] = {}
    for chg in ranked_changes:
        tn = chg["target_node"]
        change_boost_map[tn] = max(change_boost_map.get(tn, 0.0), float(chg["score"]))

    candidates: list[dict[str, Any]] = []
    for nid in anom_nodes:
        st = node_states[nid]
        an = anom_map[nid]
        preds = list(graph.predecessors(nid))
        anomalous_preds = [p for p in preds if p in anom_nodes]
        succs = list(graph.successors(nid))
        anomalous_succs = [s for s in succs if s in anom_nodes]

        # Key causal invariant: ORIGIN nodes have high anomaly + NO anomalous upstream parents
        no_anom_parent_bonus = 1.0 if len(anomalous_preds) == 0 else max(0.08, 0.45 / (1 + len(anomalous_preds)))
        downstream_explain = len(anomalous_succs) / max(1, len(succs))
        ppr_norm = ppr.get(nid, 0.0) / max(1e-6, ppr_max)
        change_sig = change_boost_map.get(nid, 0.0)
        onset_sig = 1.0 - ((first_alert.get(nid, max_t) - min_t) / t_span) if nid in first_alert else 0.3
        ae_sig = ae_scores.get(nid, 0.0) if ae_scores else 0.0
        # Slight tie-break favoring higher layers (smaller LAYER_ORDER) when anomalies equal
        layer_prior = 1.0 - (LAYER_ORDER[nodes[nid].layer] / 8.0)

        raw_score = (
            0.30 * no_anom_parent_bonus
            + 0.20 * float(an["combined_score"])
            + 0.16 * ppr_norm
            + 0.12 * downstream_explain
            + 0.12 * change_sig
            + 0.06 * onset_sig
            + 0.04 * ae_sig
            + 0.03 * layer_prior
        )

        # Build exact auditable evidence list
        evidence: list[dict[str, Any]] = [
            {
                "id": f"sig-health-{nid}",
                "kind": "metric",
                "summary": f"Health dropped to {st['health']:.1f}% (latency {st['latency_ms']:.1f}ms, error {st['error_rate']*100:.1f}%)",
            }
        ]
        if len(anomalous_preds) == 0:
            evidence.append(
                {
                    "id": f"sig-topo-{nid}",
                    "kind": "topology",
                    "summary": "Zero anomalous upstream dependencies (topological origin candidate)",
                }
            )
        else:
            evidence.append(
                {
                    "id": f"sig-parent-{nid}",
                    "kind": "topology",
                    "summary": f"Has {len(anomalous_preds)} anomalous upstream parent(s): {', '.join(anomalous_preds)}",
                }
            )
        if anomalous_succs:
            evidence.append(
                {
                    "id": f"sig-down-{nid}",
                    "kind": "cascade",
                    "summary": f"Explains downstream degradation in: {', '.join(anomalous_succs)}",
                }
            )
        matching_changes = [c for c in ranked_changes if c["target_node"] == nid and c["score"] >= 0.35]
        for mc in matching_changes[:1]:
            evidence.append(
                {
                    "id": mc["event_id"],
                    "kind": "change",
                    "summary": f"Correlated change '{mc['title']}' (score {mc['score']:.2f}, offset {mc['time_delta_sec']}s)",
                }
            )

        candidates.append(
            {
                "node_id": nid,
                "node_name": nodes[nid].name,
                "layer": nodes[nid].layer,
                "region": nodes[nid].region,
                "fault_domain": nodes[nid].fault_domain,
                "raw_score": round(raw_score, 4),
                "confidence": 0.0,  # filled via softmax normalization
                "components": {
                    "no_anomalous_parent": round(no_anom_parent_bonus, 3),
                    "anomaly_score": round(float(an["combined_score"]), 3),
                    "reverse_pagerank": round(ppr_norm, 3),
                    "downstream_explained": round(downstream_explain, 3),
                    "change_correlation": round(change_sig, 3),
                    "onset_priority": round(onset_sig, 3),
                },
                "evidence": evidence,
            }
        )

    candidates.sort(key=lambda c: c["raw_score"], reverse=True)
    total = sum(c["raw_score"] for c in candidates[:top_n]) or 1.0
    for c in candidates:
        c["confidence"] = round(min(0.98, c["raw_score"] / total), 3)

    origin = candidates[0]["node_id"]
    # Cascade trace from origin through anomalous subgraph
    cascade_edges: list[dict[str, Any]] = []
    visited = {origin}
    queue = [(origin, 0)]
    symptom_nodes: list[str] = []
    while queue:
        curr, hop = queue.pop(0)
        for nxt in graph.successors(curr):
            if nxt in anom_nodes and nxt not in visited:
                visited.add(nxt)
                symptom_nodes.append(nxt)
                cascade_edges.append(
                    {
                        "source": curr,
                        "target": nxt,
                        "hop": hop + 1,
                        "edge_type": graph.edges[curr, nxt].get("edge_type", "depends_on"),
                    }
                )
                queue.append((nxt, hop + 1))

    return {
        "candidates": candidates[:top_n],
        "origin_node": origin,
        "symptom_nodes": symptom_nodes,
        "cascade_edges": cascade_edges,
        "method": "reverse_personalized_pagerank+causal_evidence",
    }
