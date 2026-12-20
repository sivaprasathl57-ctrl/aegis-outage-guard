from __future__ import annotations

import random
from typing import Any

from .topology import build_city_nodes


def generate_labeled_benchmark_suite(count: int = 36, seed: int = 2026) -> list[dict[str, Any]]:
    """Generate 36+ diverse labeled synthetic incident scenarios for evaluating M3 Outage Investigator."""
    rng = random.Random(seed)
    nodes = build_city_nodes()
    node_ids = [n.id for n in nodes]
    node_map = {n.id: n for n in nodes}

    templates = [
        ("internal_change", "bad_config", ["pwr-solar-west", "pwr-substation-central", "net-dns-global", "net-edge-frontdoor", "sto-primary-west", "sto-replica-central", "cmp-control-plane", "cmp-worker-west"]),
        ("internal_change", "dns_failure", ["net-dns-global", "net-edge-frontdoor", "net-core-east"]),
        ("hardware_capacity", "storage_corruption", ["sto-primary-west", "sto-replica-central", "sto-archive-east"]),
        ("hardware_capacity", "hardware_degrade", ["pwr-substation-central", "sto-primary-west", "sto-replica-central", "cmp-worker-west", "cmp-queue-east"]),
        ("attack", "ddos_spike", ["net-edge-frontdoor", "net-dns-global", "net-core-east", "app-identity"]),
        ("attack", "bad_config", ["cmp-control-plane", "app-identity", "net-dns-global"]),
        ("third_party", "third_party_outage", ["pwr-grid-east", "net-core-east", "app-checkout", "app-messaging"]),
    ]

    suite: list[dict[str, Any]] = []
    idx = 0
    while len(suite) < count:
        cause_cat, fault_type, candidates = templates[idx % len(templates)]
        origin = rng.choice(candidates)
        origin_node = node_map[origin]
        severity = round(rng.uniform(0.72, 0.96), 2)

        # Include realistic decoy changes on unrelated nodes
        decoys = []
        other_nodes = [nid for nid in node_ids if nid != origin]
        for d in range(rng.randint(1, 3)):
            dn = rng.choice(other_nodes)
            decoys.append(
                {
                    "title": f"decoy-change-{idx}-{d}",
                    "target_node": dn,
                    "change_type": rng.choice(["deploy", "config", "security_scan"]),
                    "offset_sec": -rng.randint(120, 720),
                    "is_bad": False,
                }
            )

        causal_change = None
        if cause_cat == "internal_change" or (cause_cat == "attack" and fault_type == "bad_config"):
            causal_change = {
                "title": f"rollout-{fault_type}-{idx}",
                "target_node": origin,
                "change_type": "config" if "config" in fault_type or "dns" in fault_type else "deploy",
                "offset_sec": -rng.randint(10, 60),
                "is_bad": True,
            }

        sec_ind = {
            "intrusion_score": round(rng.uniform(0.78, 0.96), 2) if cause_cat == "attack" else round(rng.uniform(0.02, 0.22), 2),
            "ddos_rps_multiplier": round(rng.uniform(9.0, 18.0), 1) if fault_type == "ddos_spike" else round(rng.uniform(0.9, 1.3), 2),
            "auth_anomaly": cause_cat == "attack" and fault_type == "bad_config",
        }
        tp_ind = {"upstream_vendor_down": cause_cat == "third_party"}

        suite.append(
            {
                "case_id": f"bench-{idx+1:02d}",
                "origin_node": origin,
                "origin_layer": origin_node.layer,
                "fault_type": fault_type,
                "severity": severity,
                "expected_cause_category": cause_cat,
                "causal_change": causal_change,
                "decoy_changes": decoys,
                "security_indicators": sec_ind,
                "third_party_indicators": tp_ind,
                "ticks": rng.randint(5, 9),
                "seed": seed + idx,
            }
        )
        idx += 1

    return suite
