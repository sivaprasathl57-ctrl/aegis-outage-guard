from __future__ import annotations

from typing import Any


def classify_cause(
    origin_node: str | None,
    ranked_changes: list[dict[str, Any]],
    security_indicators: dict[str, Any],
    third_party_indicators: dict[str, Any],
    active_faults: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Classify incident cause: attack vs internal_change vs hardware_capacity vs third_party."""
    intrusion = float(security_indicators.get("intrusion_score", 0.0))
    ddos_mult = float(security_indicators.get("ddos_rps_multiplier", 1.0))
    auth_anom = bool(security_indicators.get("auth_anomaly", False))
    vendor_down = bool(third_party_indicators.get("upstream_vendor_down", False))

    top_change_score = 0.0
    matching_change = None
    if ranked_changes and origin_node:
        for ch in ranked_changes:
            if ch["target_node"] == origin_node:
                top_change_score = max(top_change_score, float(ch["score"]))
                if matching_change is None:
                    matching_change = ch
                break

    fault_types = [f.get("fault_type", "") for f in (active_faults or []) if f.get("node_id") == origin_node]

    scores = {
        "attack": 0.08,
        "internal_change": 0.12,
        "hardware_capacity": 0.18,
        "third_party": 0.06,
    }
    signals: list[str] = []

    if intrusion >= 0.6 or ddos_mult >= 5.0 or auth_anom:
        scores["attack"] += 0.68 + 0.15 * min(1.0, intrusion)
        if ddos_mult >= 5.0:
            signals.append(f"Edge traffic surged {ddos_mult:.1f}x baseline (volumetric anomaly)")
        if auth_anom:
            signals.append("Anomalous operator auth / impossible-travel indicator triggered")
        if intrusion >= 0.6:
            signals.append(f"IDS intrusion score elevated at {intrusion:.2f}")
    else:
        signals.append(f"No intrusion indicators (intrusion_score={intrusion:.2f}, traffic={ddos_mult:.2f}x)")

    if vendor_down:
        scores["third_party"] += 0.72
        signals.append("External upstream utility/vendor health check reports outage")

    if top_change_score >= 0.60 and not (vendor_down and intrusion < 0.6):
        scores["internal_change"] += 0.52 + 0.25 * top_change_score
        if matching_change:
            signals.append(
                f"High-correlation change '{matching_change['title']}' [{matching_change['event_id']}] on {origin_node} ({matching_change['time_delta_sec']}s prior)"
            )

    if any(ft in ("hardware_degrade", "storage_corruption") for ft in fault_types) or (
        top_change_score < 0.55 and intrusion < 0.5 and not vendor_down
    ):
        scores["hardware_capacity"] += 0.55
        signals.append("No matching change or intrusion signal; hardware/capacity degradation signature dominant")

    total = sum(scores.values()) or 1.0
    probs = {k: round(v / total, 3) for k, v in scores.items()}
    best = max(probs.items(), key=lambda kv: kv[1])

    reasoning_map = {
        "internal_change": "Change timing, scope overlap on the origin node, and absence of intrusion indicators point to an internal change.",
        "attack": "Elevated intrusion/traffic or authentication anomaly signals indicate a security/availability attack.",
        "third_party": "Upstream external vendor/utility failure signal aligns with origin onset without internal change correlation.",
        "hardware_capacity": "Absence of correlated deployments and security alerts suggests hardware degradation or capacity exhaustion.",
    }

    return {
        "category": best[0],
        "confidence": best[1],
        "probabilities": probs,
        "reasoning": reasoning_map[best[0]],
        "signals_used": signals,
    }
