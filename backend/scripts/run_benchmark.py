from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.investigator.evaluator import run_benchmark  # noqa: E402


def main() -> None:
    results = run_benchmark(count=36, seed=2026)
    out_dir = ROOT / "benchmark"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / "benchmark_results.json"
    out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")

    md_lines = [
        "# AEGIS City — Outage Investigator Benchmark Report",
        "",
        f"**Scenarios evaluated:** {results['total_scenarios']} labeled synthetic multi-fault incidents (seed `{results['seed']}`)",
        f"**Autoencoder backend:** `{results['autoencoder_backend']}`",
        "",
        "## Headline Results vs Threshold-Alert Baseline",
        "",
        "| Metric | Threshold Triage Baseline | AEGIS M3 Investigator | Improvement |",
        "| :--- | :---: | :---: | :---: |",
        f"| **Top-1 Root Cause Accuracy** | {results['baseline_threshold_triage']['top1_accuracy_pct']}% | **{results['aegis']['top1_accuracy_pct']}%** | +{results['improvement']['top1_gain_pp']} pp |",
        f"| **Top-3 Root Cause Accuracy** | {results['baseline_threshold_triage']['top3_accuracy_pct']}% | **{results['aegis']['top3_accuracy_pct']}%** | +{results['improvement']['top3_gain_pp']} pp |",
        f"| **Cause Classification Accuracy** | N/A | **{results['aegis']['cause_accuracy_pct']}%** | Attack vs Change vs HW vs 3rd-Party |",
        f"| **False-Positive Rate (Top-1 miss)** | {results['baseline_threshold_triage']['false_positive_rate_pct']}% | **{results['aegis']['false_positive_rate_pct']}%** | Lower is better |",
        f"| **Avg Alert Compression Ratio** | 1.0x | **{results['aegis']['avg_alert_compression_ratio']}x** | Collapses alert storm |",
        f"| **Mean Compute Time** | Manual triage | **{results['aegis']['mean_compute_ms']} ms** | Sub-second graph RCA |",
        f"| **Modeled MTT-Root-Cause** | {results['baseline_threshold_triage']['mean_time_to_root_cause_min']} min | **{results['aegis']['mean_time_to_root_cause_min']} min** | **{results['improvement']['mttrc_speedup_x']}x faster** |",
        "",
        "## Sample Per-Scenario Breakdown (First 12)",
        "",
        "| Case | True Origin | AEGIS Top-1 | Hit@1 | True Cause | Pred Cause | Alerts | Clusters |",
        "| :--- | :--- | :--- | :---: | :--- | :--- | :---: | :---: |",
    ]
    for c in results["cases"][:12]:
        md_lines.append(
            f"| {c['case_id']} | `{c['origin_true']}` | `{c['aegis_top1']}` | "
            f"{'✅' if c['aegis_hit1'] else '❌'} | `{c['cause_true']}` | `{c['cause_pred']}` | {c['alerts']} | {c['clusters']} |"
        )

    out_md = ROOT / "docs" / "BENCHMARK_REPORT.md"
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in results.items() if k != "cases"}, indent=2))


if __name__ == "__main__":
    main()
