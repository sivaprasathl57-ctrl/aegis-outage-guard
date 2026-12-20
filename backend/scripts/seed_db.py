from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.runtime import AegisRuntime  # noqa: E402


def main() -> None:
    rt = AegisRuntime()
    rt.sim.load_scenario("storage-bad-config", guard_enabled=False, auto_advance_ticks=8)
    inc = rt.investigator.analyze_current_state(title_override="Seeded Storage Config Cascade")
    print(f"Seeded DB backend={rt.db.backend}, bus={rt.bus.backend}, incident={inc['incident_id']}, origin={inc['origin_node']}")


if __name__ == "__main__":
    main()
