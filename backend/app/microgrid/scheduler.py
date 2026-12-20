from __future__ import annotations

from typing import Any


# Priority load catalog (power MW) + mapped city service nodes for shared priority engine
CITY_LOADS = [
    {"id": "load-hospital", "name": "Metro Hospital Ops", "node_id": "cit-hospital", "priority": 1, "critical": True, "demand_mw": 14.0},
    {"id": "load-911", "name": "Emergency 911 Dispatch", "node_id": "cit-911", "priority": 1, "critical": True, "demand_mw": 9.0},
    {"id": "load-dns", "name": "Global DNS & Core Auth", "node_id": "app-identity", "priority": 2, "critical": True, "demand_mw": 10.0},
    {"id": "load-alerts", "name": "Public Alert Broadcast", "node_id": "cit-alerts", "priority": 2, "critical": True, "demand_mw": 6.0},
    {"id": "load-storage", "name": "Primary Storage & Vault", "node_id": "sto-primary-west", "priority": 3, "critical": True, "demand_mw": 16.0},
    {"id": "load-messaging", "name": "City Mail & Collaboration", "node_id": "app-messaging", "priority": 4, "critical": False, "demand_mw": 12.0},
    {"id": "load-checkout", "name": "Payments & Checkout", "node_id": "app-checkout", "priority": 4, "critical": False, "demand_mw": 11.0},
    {"id": "load-transit", "name": "Smart Transit Telemetry", "node_id": "app-transit", "priority": 5, "critical": False, "demand_mw": 9.0},
    {"id": "load-portal", "name": "Citizen Self-Service Portal", "node_id": "cit-portal", "priority": 6, "critical": False, "demand_mw": 10.0},
]


class MicrogridScheduler:
    """OR-Tools LP/MIP optimizer for solar/battery/grid dispatch and priority load/service shedding."""

    def optimize(
        self,
        solar_available_mw: float = 42.0,
        battery_soc_pct: float = 68.0,
        grid_available_mw: float = 30.0,
        islanding_mode: bool = False,
        service_demand_multiplier: float = 1.25,
    ) -> dict[str, Any]:
        battery_max_dispatch_mw = round((battery_soc_pct / 100.0) * 28.0, 2)
        grid_cap = 0.0 if islanding_mode else grid_available_mw
        total_supply_mw = round(solar_available_mw + battery_max_dispatch_mw + grid_cap, 2)

        loads = [
            {**l, "scaled_demand_mw": round(l["demand_mw"] * service_demand_multiplier, 2)}
            for l in CITY_LOADS
        ]

        solver_used = "priority_knapsack_fallback"
        served_flags: dict[str, bool] = {}
        solar_used = 0.0
        batt_used = 0.0
        grid_used = 0.0

        try:
            from ortools.linear_solver import pywraplp  # type: ignore

            solver = pywraplp.Solver.CreateSolver("SCIP") or pywraplp.Solver.CreateSolver("CBC")
            if solver is None:
                raise RuntimeError("No OR-Tools MIP solver available")

            x_solar = solver.NumVar(0.0, solar_available_mw, "solar")
            x_batt = solver.NumVar(0.0, battery_max_dispatch_mw, "battery")
            x_grid = solver.NumVar(0.0, grid_cap, "grid")
            serve_vars = {l["id"]: solver.BoolVar(f"serve_{l['id']}") for l in loads}

            # Supply >= served demand
            solver.Add(
                x_solar + x_batt + x_grid
                >= sum(serve_vars[l["id"]] * l["scaled_demand_mw"] for l in loads)
            )
            # Objective: maximize weighted priority served, lightly penalize grid cost & battery drain
            objective = solver.Objective()
            for l in loads:
                weight = (7 - l["priority"]) * 1000.0 + (2000.0 if l["critical"] else 0.0)
                objective.SetCoefficient(serve_vars[l["id"]], weight)
            objective.SetCoefficient(x_solar, -1.0)
            objective.SetCoefficient(x_batt, -6.0)
            objective.SetCoefficient(x_grid, -14.0)
            objective.SetMaximization()

            status = solver.Solve()
            if status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
                solver_used = "ortools_mip_scip"
                solar_used = round(x_solar.solution_value(), 2)
                batt_used = round(x_batt.solution_value(), 2)
                grid_used = round(x_grid.solution_value(), 2)
                for l in loads:
                    served_flags[l["id"]] = serve_vars[l["id"]].solution_value() > 0.5
            else:
                raise RuntimeError(f"Solver infeasible status={status}")
        except Exception:
            # Deterministic priority greedy fallback (exact for ordered criticality)
            remaining = total_supply_mw
            for l in sorted(loads, key=lambda item: (0 if item["critical"] else 1, item["priority"])):
                if l["scaled_demand_mw"] <= remaining + 1e-6:
                    served_flags[l["id"]] = True
                    remaining -= l["scaled_demand_mw"]
                else:
                    served_flags[l["id"]] = False
            needed = sum(l["scaled_demand_mw"] for l in loads if served_flags[l["id"]])
            solar_used = round(min(solar_available_mw, needed), 2)
            rem_n = max(0.0, needed - solar_used)
            batt_used = round(min(battery_max_dispatch_mw, rem_n), 2)
            rem_n = max(0.0, rem_n - batt_used)
            grid_used = round(min(grid_cap, rem_n), 2)

        served_loads = []
        shed_loads = []
        shed_node_ids = []
        for l in loads:
            is_served = served_flags.get(l["id"], False)
            rec = {**l, "status": "served" if is_served else "shed"}
            if is_served:
                served_loads.append(rec)
            else:
                shed_loads.append(rec)
                shed_node_ids.append(l["node_id"])

        crit_total = sum(1 for l in loads if l["critical"])
        crit_served = sum(1 for l in served_loads if l["critical"])

        return {
            "solver": solver_used,
            "islanding_mode": islanding_mode,
            "supply": {
                "solar_available_mw": solar_available_mw,
                "solar_used_mw": solar_used,
                "battery_soc_pct": battery_soc_pct,
                "battery_max_mw": battery_max_dispatch_mw,
                "battery_used_mw": batt_used,
                "grid_available_mw": grid_cap,
                "grid_used_mw": grid_used,
                "total_supply_mw": total_supply_mw,
            },
            "total_demand_mw": round(sum(l["scaled_demand_mw"] for l in loads), 2),
            "served_demand_mw": round(sum(l["scaled_demand_mw"] for l in served_loads), 2),
            "critical_kept_up": f"{crit_served}/{crit_total}",
            "critical_survival_pct": round(crit_served / max(1, crit_total) * 100.0, 1),
            "served_loads": served_loads,
            "shed_loads": shed_loads,
            "shed_node_ids": shed_node_ids,
        }
