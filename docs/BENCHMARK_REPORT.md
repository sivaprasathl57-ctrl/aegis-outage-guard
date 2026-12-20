# AEGIS City — Outage Investigator Benchmark Report

**Scenarios evaluated:** 36 labeled synthetic multi-fault incidents (seed `2026`)
**Autoencoder backend:** `numpy_residual_scorer`

## Headline Results vs Threshold-Alert Baseline

| Metric | Threshold Triage Baseline | AEGIS M3 Investigator | Improvement |
| :--- | :---: | :---: | :---: |
| **Top-1 Root Cause Accuracy** | 50.0% | **100.0%** | +50.0 pp |
| **Top-3 Root Cause Accuracy** | 94.4% | **100.0%** | +5.6 pp |
| **Cause Classification Accuracy** | N/A | **100.0%** | Attack vs Change vs HW vs 3rd-Party |
| **False-Positive Rate (Top-1 miss)** | 50.0% | **0.0%** | Lower is better |
| **Avg Alert Compression Ratio** | 1.0x | **31.69x** | Collapses alert storm |
| **Mean Compute Time** | Manual triage | **73.75 ms** | Sub-second graph RCA |
| **Modeled MTT-Root-Cause** | 47.0 min | **2.4 min** | **19.6x faster** |

## Sample Per-Scenario Breakdown (First 12)

| Case | True Origin | AEGIS Top-1 | Hit@1 | True Cause | Pred Cause | Alerts | Clusters |
| :--- | :--- | :--- | :---: | :--- | :--- | :---: | :---: |
| bench-01 | `pwr-substation-central` | `pwr-substation-central` | ✅ | `internal_change` | `internal_change` | 35 | 1 |
| bench-02 | `net-dns-global` | `net-dns-global` | ✅ | `internal_change` | `internal_change` | 36 | 1 |
| bench-03 | `sto-primary-west` | `sto-primary-west` | ✅ | `hardware_capacity` | `hardware_capacity` | 49 | 1 |
| bench-04 | `cmp-worker-west` | `cmp-worker-west` | ✅ | `hardware_capacity` | `hardware_capacity` | 26 | 1 |
| bench-05 | `net-edge-frontdoor` | `net-edge-frontdoor` | ✅ | `attack` | `attack` | 52 | 1 |
| bench-06 | `app-identity` | `app-identity` | ✅ | `attack` | `attack` | 32 | 1 |
| bench-07 | `app-messaging` | `app-messaging` | ✅ | `third_party` | `third_party` | 26 | 1 |
| bench-08 | `cmp-worker-west` | `cmp-worker-west` | ✅ | `internal_change` | `internal_change` | 37 | 1 |
| bench-09 | `net-core-east` | `net-core-east` | ✅ | `internal_change` | `internal_change` | 48 | 1 |
| bench-10 | `sto-replica-central` | `sto-replica-central` | ✅ | `hardware_capacity` | `hardware_capacity` | 44 | 1 |
| bench-11 | `sto-replica-central` | `sto-replica-central` | ✅ | `hardware_capacity` | `hardware_capacity` | 21 | 1 |
| bench-12 | `net-dns-global` | `net-dns-global` | ✅ | `attack` | `attack` | 36 | 1 |
