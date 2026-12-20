from __future__ import annotations

from typing import Any

from ..simulator.engine import CitySimulator


def compute_counterfactual(
    simulator: CitySimulator,
    origin_node: str | None,
    fault_type: str = "bad_config",
    severity: float = 0.9,
) -> dict[str, Any]:
    target = origin_node or "sto-primary-west"
    return simulator.simulate_counterfactual(target, fault_type, severity)
