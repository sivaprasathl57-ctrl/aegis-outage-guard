# AEGIS City — Phase 1 Architecture & Design Specification

> **Pitch:** "Big outages start with one bad change and spread because nobody can see the blast radius or find the cause fast. AEGIS stops bad changes at 1%, contains failures, and finds the root cause in minutes, not days."

> **Public Incident Attribution Policy:** Scenarios inspired by public reports (e.g., Dec 2026 Azure Storage disruption, follow-on M365 / Azure Front Door disruption, multi-failure Outlook/Exchange outage) are modeled strictly as **synthetic replayable failure patterns**. AEGIS never claims a confirmed root cause for any real company's outage.

---

## 1. Requirements & Assumptions

### Functional Requirements
| ID | Module | Core Capability |
|---|---|---|
| FR-00 | M0 Core | Event bus (Redis Streams + fallback), PostgreSQL/TimescaleDB, FastAPI, React/TS/Tailwind, RBAC, hash-chained immutable audit log, OpenTelemetry, out-of-band status page |
| FR-01 | M1 Simulator | Synthetic city (`power → network → storage → compute → apps → citizen`), clock control (pause/speed/rewind/step), 7 replay scenarios, live judge fault-injection API |
| FR-02 | M2 Guard | Policy gate, enforced progressive rollout `1% → 5% → 25% → 100%` by region/fault domain, bypass prevention, auto-rollback, freeze windows, global kill switch |
| FR-03 | M3 Investigator | Multi-signal ingest, blast radius, "What changed?" ranker, z-score + IsolationForest anomaly & clustering, graph PageRank/random-walk RCA, cascade tracer, cause classifier, counterfactual simulator rerun, evidence-grounded timeline/runbook/PIR & cited Q&A, 30+ scenario benchmark vs baseline |
| FR-04 | M4 Microgrid | OR-Tools solar/battery/grid dispatch, islanding, priority load-shedding (hospitals first), shared service degradation engine |
| FR-05 | M5 Session Auth | Continuous behavioral/context rolling trust score, explainable step-up/lock protecting change approval, audited break-glass |
| FR-06 | M6 Digital ID | W3C-style VC using **SD-JWT** (issuer/holder/verifier, revocation list, role predicate, citizen alert verification). BBS+ noted as roadmap |
| FR-07 | M7 Deepfake | Ensemble scoring + explanation, C2PA-style provenance check, perceptual-hash re-upload match, SLA takedown cases linked to live incidents |
| FR-08 | Demo | One-click 6-beat "Run Demo" choreography, seeded offline fallback snapshot, live scoreboard |

### Non-Functional Requirements
- **Stage Reliability:** Full demo works offline with zero external API keys or map tile fetches.
- **Grounded AI:** Zero un-cited causal claims. Every sentence in runbook/PIR/chat links to event/metric/log/change IDs; unsupported queries return `"unknown"`.
- **Auditability:** SHA-256 hash-chained audit records detect tampering via `/api/v1/audit/verify`.
- **Safety:** All data synthetic, attacks purely defensive & simulator-contained.

### Key Architectural Decisions (1-line justifications)
- **FastAPI + Pydantic v2:** Rapid typed OpenAPI generation and clean async WebSocket streaming.
- **Go Telemetry Ingester:** Low-latency concurrent ingest worker publishing validated batches into Redis Streams.
- **NetworkX:** Transparent, deterministic dependency graph traversal, blast-radius BFS, and personalized PageRank RCA.
- **scikit-learn + PyTorch:** IsolationForest for unsupervised anomaly detection; optional compact PyTorch autoencoder for temporal reconstruction error (graceful NumPy fallback when wheel unavailable).
- **OR-Tools (CBC/SCIP LP):** Provably optimal microgrid dispatch and load-shedding constraints.
- **SD-JWT over Ed25519/HMAC:** Standards-aligned selective disclosure verifiable in milliseconds with zero pairing-library fragility.
- **Offline-Safe Animated SVG Graph:** Guaranteed 60fps animated cascade graph and city schematic without CDN tile dependencies.

---

## 2. System Architecture

```mermaid
flowchart LR
    subgraph Edge["Ingestion & Chaos Sources"]
        SIM["M1 City Simulator + Chaos Lab"]
        GO["Go Telemetry Ingester (:8090)"]
        JUDGE["Judge Fault-Injection API"]
    end

    subgraph Bus["Event Streaming"]
        REDIS["Redis Streams (metrics / logs / changes / alerts / audit)"]
    end

    subgraph Core["FastAPI Control Plane (:8000)"]
        GUARD["M2 Safe Change Guard"]
        INV["M3 Outage Investigator (Hero)"]
        M4["M4 Microgrid / Load-Shed"]
        M5["M5 Session Auth"]
        M6["M6 SD-JWT Digital ID"]
        M7["M7 Deepfake Tracker"]
        DEMO["6-Beat Demo Orchestrator"]
        AUDIT["RBAC + Hash-Chain Audit"]
    end

    subgraph Data["Persistence & Object Store"]
        PG["PostgreSQL + TimescaleDB"]
        MINIO["MinIO Evidence Store"]
    end

    subgraph UI["Presentation & Survival"]
        WEB["React + TS + Tailwind Dashboard (:3000)"]
        OOB["Out-of-Band Status Page (:8081)"]
    end

    SIM --> GO --> REDIS
    JUDGE --> SIM
    SIM --> Core
    REDIS --> INV
    REDIS --> GUARD
    Core --> PG
    INV --> MINIO
    GUARD --> SIM
    M4 --> SIM
    M5 --> GUARD
    M6 --> GUARD
    M7 --> INV
    Core -->|REST + WebSocket| WEB
    Core -->|Signed Status Snapshots| OOB
```

---

## 3. Dependency Graph Layers (M1 Synthetic City)

```mermaid
flowchart TD
    PWR["Power Layer (Substations, Solar, Battery, Grid)"] --> NET["Network Layer (Core Routers, DNS, Front Door / Edge)"]
    PWR --> STO["Storage Layer (Primary Cluster, Replica Pool, Blob Index)"]
    NET --> STO
    NET --> CMP["Compute Layer (Control Plane, Worker Pools, Queue)"]
    STO --> CMP
    CMP --> APP["Application Layer (Auth, Checkout, Transit API, Dispatch)"]
    APP --> CIT["Citizen Services (Hospital Ops, Emergency 911, Payments, Public Alerts)"]
```

Each node carries: `id`, `name`, `layer`, `district`, `region`, `fault_domain`, `criticality` (1–5), `base_latency_ms`, `base_error_rate`, `base_power_mw`, and `health_score` (0–100).

---

## 4. Failure-Mode Analysis (FMEA)

| Failure Mode | Impact | Mitigation |
|---|---|---|
| Redis or PostgreSQL down during live demo | Blank UI / failed API calls | Graceful in-process stream + SQLite fallback + seeded `fallbackDemo.ts` snapshot |
| Main platform outage knocks out status comms | Citizens/operators lose visibility | Separate **Out-of-Band Status Page** container (`:8081`) with cached signed snapshots |
| Tooling attempts to bypass 1% canary rollout | Global outage blast radius | M2 policy gate hard-rejects bypass attempts (HTTP 409) and writes immutable audit record |
| Alert storm hides root cause | Slow MTT-RC | M3 clusters correlated anomalies by topology + time window into root-cause incidents |
| LLM hallucinates wrong root cause | Misleading remediation | Deterministic citation verifier enforces evidence IDs; unsupported claims return `"unknown"` |
| Hijacked operator session approves bad deploy | Malicious/accidental blast radius | M5 continuous trust score forces step-up/lock + M6 SD-JWT role proof before approval |
| Fake "grid hacked" rumor amplifies panic | Social disruption during outage | M7 flags C2PA mismatch + pHash re-uploads and links verified citizen alert via M6 VC |

---

## 5. Canonical Event Schema

Every telemetry, change, alert, security, and audit event uses a common JSON envelope:

```json
{
  "event_id": "evt-01jxyz...",
  "stream": "aegis.changes",
  "event_type": "change.rollout_stage",
  "timestamp": "2026-12-20T05:30:00Z",
  "sim_time_sec": 120,
  "source_module": "m2.guard",
  "node_id": "sto-primary-west",
  "region": "west",
  "fault_domain": "fd-west-1",
  "severity": "info",
  "trace_id": "tr-9ab2...",
  "payload": {
    "change_id": "chg-0042",
    "stage_pct": 1,
    "status": "evaluating"
  }
}
```

Streams: `aegis.metrics`, `aegis.logs`, `aegis.traces`, `aegis.changes`, `aegis.alerts`, `aegis.security`, `aegis.audit`.

---

## 6. Entity-Relationship Diagram (PostgreSQL + TimescaleDB)

```mermaid
erDiagram
    USERS ||--o{ AUDIT_LOG : creates
    USERS ||--o{ CHANGES : submits
    CHANGES ||--o{ ROLLOUT_STAGES : progresses
    INCIDENTS ||--o{ ALERTS : clusters
    INCIDENTS ||--o{ INVESTIGATIONS : produces
    INCIDENTS ||--o{ TAKEDOWN_CASES : links
    MEDIA_ITEMS ||--o{ TAKEDOWN_CASES : triggers
    VC_ISSUANCES ||--o{ VC_REVOCATIONS : revokes
    SESSION_EVENTS }o--|| USERS : monitors
    TELEMETRY_HYPERTABLE }o--|| TOPOLOGY_NODES : measures
```

TimescaleDB hypertable: `telemetry_points(ts, node_id, metric_name, value, sim_time_sec, run_id)` partitioned on `ts`.

---

## 7. OpenAPI Contract Summary

| Prefix | Endpoints |
|---|---|
| `/api/v1/core` | `GET /health`, `GET /ready`, `POST /auth/token`, `GET /audit`, `GET /audit/verify`, `GET /scoreboard`, `GET /status-snapshot` |
| `/api/v1/sim` | `GET /topology`, `GET /state`, `POST /clock`, `GET /scenarios`, `POST /scenario/load`, `POST /inject`, `POST /reset` |
| `/api/v1/guard` | `GET /state`, `GET /changes`, `POST /changes`, `POST /changes/{id}/advance`, `POST /changes/{id}/rollback`, `POST /bypass-attempt`, `POST /kill-switch`, `POST /freeze` |
| `/api/v1/investigator` | `POST /analyze`, `GET /incidents`, `GET /incidents/{id}`, `POST /ask`, `POST /counterfactual`, `GET /benchmark`, `POST /benchmark/run` |
| `/api/v1/microgrid` | `GET /status`, `POST /optimize` |
| `/api/v1/session` | `GET /state`, `POST /evaluate`, `POST /simulate-hijack`, `POST /break-glass` |
| `/api/v1/vc` | `POST /issue`, `POST /present`, `POST /verify`, `POST /revoke`, `GET /registry` |
| `/api/v1/deepfake` | `GET /cases`, `POST /analyze`, `POST /cases/{id}/resolve` |
| `/api/v1/demo` | `GET /state`, `POST /start`, `POST /step`, `POST /reset`, `GET /fallback-snapshot` |
| `/ws/live` | Bidirectional WebSocket streaming live simulation ticks, alerts, guard events, and demo beats |

Full machine-readable OpenAPI 3.1 schema is served live at `/openapi.json` and `/docs`.

---

## 8. Milestones & Risks

| Milestone | Scope | Risk | Mitigation |
|---|---|---|---|
| M1 | Core + M1 Simulator | Topology drift between sim & UI | Single source of truth JSON served from `/api/v1/sim/topology` |
| M2 | Safe Change Guard | Rollout deadlocks during demo | Deterministic tick progression + manual step override |
| M3 | Outage Investigator + 36-scenario benchmark | Weak baseline separation | Real multi-signal graph PageRank + change overlap + temporal scoring validated across 36 labeled scenarios |
| M4 | M4–M7 Resilience Modules | Scope sprawl | Clean, focused engines wired directly into Beat #5 |
| M5 | Dashboard + OOB Status + Go Ingester + Phase 3 | Cold-start errors | Automated tests + build checks + CI workflow + offline fallback |
