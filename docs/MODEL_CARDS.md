# AEGIS City — ML & Optimization Model Cards

## 1. Anomaly Detector (`z-score + IsolationForest`)
- **Purpose:** Flag degraded telemetry vectors (`latency_ratio`, `error_ratio`, `cpu_delta`, `health_drop`) and collapse alert storms into topologically connected incident clusters.
- **Inputs:** Real-time node telemetry compared against node nominal baselines.
- **Outputs:** Per-node anomaly score `[0..1]`, cluster membership, alert compression ratio.
- **Limitations:** Thresholds calibrated on synthetic city topology; production onboarding uses 14-day rolling seasonal baselines.

## 2. Temporal Reconstruction Scorer (`PyTorch Autoencoder`)
- **Purpose:** Unsupervised multivariate anomaly confirmation signal.
- **Architecture:** Compact MLP Autoencoder (`4 → 8 → 2 → 8 → 4`, ReLU, MSE loss) trained on nominal reference telemetry. Graceful NumPy residual fallback if `torch` wheel is omitted.
- **Ethics/Safety:** No personal data; infrastructure telemetry only.

## 3. Causal Root-Cause Ranker (`Reverse Personalized PageRank + Causal Evidence`)
- **Purpose:** Separate upstream **origin** failures from downstream **symptom** cascades.
- **Method:** Reverses dependency DAG edges so mass flows from failing symptoms back to upstream root causes. Combines `no_anomalous_parent` invariant, reverse PPR mass, anomaly magnitude, downstream explanation ratio, change correlation, and onset timing.
- **Evaluation:** Benchmarked on 36+ labeled synthetic incidents vs threshold-alert baseline (`docs/BENCHMARK_REPORT.md`).

## 4. Cause Classifier (`Multi-Signal Probabilistic Attribution`)
- **Classes:** `internal_change`, `attack`, `hardware_capacity`, `third_party`.
- **Explainability:** Outputs exact probability vector and explicit signal citations (IDS score, traffic multiplier, auth anomaly, vendor health, correlated change event ID).

## 5. Microgrid & Service Load-Shedding Optimizer (`OR-Tools MIP`)
- **Objective:** Maximize criticality-weighted survival across solar, battery, and grid supply (with islanding mode) while minimizing unnecessary grid draw and battery depletion.
- **Hard Constraint:** Total served MW ≤ available supply MW; hospitals & 911 prioritized first.

## 6. Deepfake & Misinformation Ensemble (`C2PA + Artifact Scores + 64-bit SimHash`)
- **Purpose:** Prioritize triage of suspected manipulated crisis media linked to live outages.
- **Safeguards:** Always includes human-readable explanation and SLA timer; flags for human review & official counter-advisory rather than automated censorship.
