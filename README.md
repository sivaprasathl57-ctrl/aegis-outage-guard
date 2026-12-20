# AEGIS City (`aegis-outage-guard`)

**The Outage-Proof Platform — Stop bad changes at 1%, isolate failing services, and pinpoint root causes in minutes instead of days.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Microservices-009688?logo=fastapi&logoColor=white)
![Go](https://img.shields.io/badge/Go-1.23_Ingester-00ADD8?logo=go&logoColor=white)
![React](https://img.shields.io/badge/React-18_%2B_TypeScript-61DAFB?logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![CI](https://img.shields.io/badge/CI-GitHub_Actions-2088FF?logo=githubactions&logoColor=white)

> **Attribution Notice:** Scenarios inspired by public cloud outage reports (such as storage disruptions, edge/front-door outages, and multi-failure messaging incidents) are modeled strictly as **synthetic, replayable failure patterns**. AEGIS does not assert a confirmed root cause for any real company's outage.

---

## Why AEGIS City?

Large outages rarely start big—they start with **one bad change** and spread because:
1. Changes roll out too wide, too fast.
2. Services share failure domains, so one crash cascades everywhere.
3. Alert storms bury the actual root cause.

```mermaid
flowchart LR
    subgraph Without["Without AEGIS"]
        W1["Bad Change"] --> W2["Global Rollout (100%)"]
        W2 --> W3["Cascading Outage"]
        W3 --> W4["Alert Storm & Slow Triage"]
    end

    subgraph With["With AEGIS"]
        A1["Bad Change"] --> A2["1% Canary Gate"]
        A2 --> A3["Auto-Rollback in 48s"]
        A4["Service Crash"] --> A5["Circuit Breaker Isolates Failure"]
        A5 --> A6["Healthy Services Stay UP"]
        A3 --> A7["Causal Graph RCA (Top-1 in 74ms)"]
    end
```

---

## Core Capabilities

| Module | Capability | What It Does |
| :--- | :--- | :--- |
| **Fault Isolation** | Resilient API Gateway | Routes 7 independent Python microservices with per-service circuit breakers (`CLOSED` / `OPEN` / `HALF_OPEN`) |
| **M1 Simulator** | City Simulator + Chaos Lab | Replays 7 synthetic failure scenarios across a 6-layer dependency graph with clock control and live fault injection |
| **M2 Safe Guard** | Progressive Change Guard | Enforces `1% -> 5% -> 25% -> 100%` rollouts, blocks bypass attempts (`HTTP 409`), supports freeze windows, kill switch & auto-rollback |
| **M3 Investigator** | Causal Root-Cause Engine | Clusters alert storms (`31.69x` compression), runs anomaly + graph PageRank RCA, counterfactual reruns, and evidence-cited Q&A |
| **M4 Microgrid** | Cyber-Physical Resilience | Optimal solar/battery/grid dispatch, islanding mode, and priority load-shedding (hospitals & emergency services first) |
| **M5 Session Auth** | Continuous Trust Scoring | Rolling behavioral/context trust score that locks or steps up hijacked operator sessions before approving risky changes |
| **M6 Digital ID** | SD-JWT Verifiable Credentials | Standards-aligned selective disclosure credentials, revocation registry, and verified citizen alert signing |
| **M7 Deepfake** | Rumor & Media Takedown | Ensemble scoring, C2PA-style provenance check, perceptual-hash re-upload matching, and SLA takedown tracking |
| **Auto-SRE** | Cloud-Scale Resilience | Shuffle sharding, metastable retry breaker, AZ evacuation, gray-failure detection, and closed-loop self-healing |
| **OOB Status** | Out-of-Band Status Page | Standalone status container (`:8081`) serving cached signed snapshots even if the main platform goes down |

---

## System Architecture

Every functional domain runs as its **own separate process, port, container, and circuit breaker** behind the API Gateway.

```mermaid
flowchart LR
    subgraph Clients["Users & Operators"]
        UI["React Command Center (:3000)"]
        OOB["Out-of-Band Status Page (:8081)"]
    end

    subgraph Edge["Gateway & Telemetry"]
        GW["API Gateway (:8000) - Circuit Breakers"]
        GO["Go Telemetry Ingester (:8090)"]
    end

    subgraph Services["Isolated Microservices (1 process per domain)"]
        AUTH["auth-service (:8001) - RBAC, M5, M6"]
        SRCH["search-service (:8002) - Search & Index"]
        SIM["simulator-service (:8003) - M1 & Chaos Lab"]
        GRD["guard-service (:8004) - M2 Change Guard"]
        INV["investigator-service (:8005) - M3 RCA"]
        RES["resilience-service (:8006) - M4 & M7"]
        SRE["autosre-service (:8007) - Auto-SRE"]
    end

    subgraph Data["Storage & Event Bus"]
        REDIS["Redis Streams (:6379)"]
        PG["PostgreSQL + TimescaleDB (:5432)"]
        MINIO["MinIO Evidence Store (:9000)"]
    end

    UI -->|REST + WebSocket| GW
    GW --> AUTH
    GW --> SRCH
    GW --> SIM
    GW --> GRD
    GW --> INV
    GW --> RES
    GW --> SRE
    GW -.->|Cached Signed Snapshot| OOB

    GO --> REDIS
    SIM --> REDIS
    GRD --> REDIS
    INV --> REDIS
    INV --> PG
    INV --> MINIO
```

---

## How Fault Isolation Works

Crashing `search-service` trips **only** the `search-service` circuit breaker. Login, simulation, change guard, and RCA remain completely unaffected.

```mermaid
sequenceDiagram
    actor User
    participant GW as API Gateway (:8000)
    participant SRCH as search-service (:8002)
    participant AUTH as auth-service (:8001)

    User->>GW: GET /api/v1/search?q=storage
    GW->>SRCH: Forward request
    SRCH--xGW: 503 Failure (crashed)
    Note over GW: search-service breaker trips OPEN
    GW-->>User: 503 Isolated Error (search-service only)

    User->>GW: POST /api/v1/auth/login
    GW->>AUTH: Forward request (breaker CLOSED)
    AUTH-->>GW: 200 OK
    GW-->>User: 200 OK (Login stays 100% UP)
```

---

## Progressive Change Safety & City Dependency Graph

### M2 Safe Change Guard Flow

```mermaid
flowchart LR
    C["New Change Submitted"] --> P{"Policy & Auth Gate (M5 + M6)"}
    P -- "Bypass / Hijacked" --> B["Blocked (HTTP 409) + Audit Log"]
    P -- "Approved" --> S1["1% Canary (fd-west-1)"]
    S1 --> H1{"SLO Healthy?"}
    H1 -- "No" --> RB["Auto-Rollback & Freeze"]
    H1 -- "Yes" --> S2["5%"]
    S2 --> S3["25%"]
    S3 --> S4["100% Rollout"]
```

### M1 Synthetic City Dependency Layers

```mermaid
flowchart TD
    PWR["Power Layer (Substations, Solar, Battery, Grid)"] --> NET["Network Layer (Core Routers, DNS, Front Door)"]
    PWR --> STO["Storage Layer (Primary Cluster, Replicas, Blob Index)"]
    NET --> STO
    NET --> CMP["Compute Layer (Control Plane, Worker Pools, Queue)"]
    STO --> CMP
    CMP --> APP["Application Layer (Auth, Checkout, Transit API, Dispatch)"]
    APP --> CIT["Citizen Services (Hospitals, 911, Payments, Public Alerts)"]
```

---

## Microservices Directory

| Service | Port | Responsibility | Failure Impact |
| :--- | :---: | :--- | :--- |
| `api-gateway` | `8000` | Routing, timeouts, per-service circuit breakers | Protects healthy peers from failing services |
| `auth-service` | `8001` | Login, RBAC, M5 Continuous Session Auth, M6 SD-JWT VC | Isolated |
| `search-service` | `8002` | Search & indexing (nodes, scenarios, runbooks) | Isolated — crashing Search keeps Auth & City UP |
| `simulator-service` | `8003` | M1 City Simulator + Chaos Lab | Isolated |
| `guard-service` | `8004` | M2 Safe Change Guard (`1% -> 5% -> 25% -> 100%`) | Isolated |
| `investigator-service` | `8005` | M3 Outage Investigator (RCA, cascade, cited Q&A) | Isolated |
| `resilience-service` | `8006` | M4 Microgrid Load-Shedding + M7 Deepfake Tracker | Isolated |
| `autosre-service` | `8007` | Shuffle sharding, metastable breaker, AZ evacuation | Isolated |
| `ingester-go` | `8090` | High-throughput Go telemetry ingester | Isolated |
| `status-page` | `8081` | Out-of-band status page (cached signed snapshots) | Survives main platform outage |
| `frontend` | `3000` | React + TypeScript + Tailwind Command Center | Built-in offline fallback preview |

---

## Benchmark Results (36 Synthetic Multi-Fault Scenarios)

Measured by `python3 backend/scripts/run_benchmark.py` (seed `2026`, see [BENCHMARK_REPORT.md](docs/BENCHMARK_REPORT.md) and [benchmark_results.json](benchmark/benchmark_results.json)):

| Metric | Threshold-Alert Baseline | AEGIS M3 Investigator | Improvement |
| :--- | :---: | :---: | :---: |
| **Top-1 Root Cause Accuracy** | 50.0% | **100.0%** | **+50.0 pp** |
| **Top-3 Root Cause Accuracy** | 94.4% | **100.0%** | **+5.6 pp** |
| **Cause Classification Accuracy** | N/A | **100.0%** | Attack / Change / HW / 3rd-Party |
| **Top-1 False-Positive Rate** | 50.0% | **0.0%** | Lower is better |
| **Avg Alert Compression Ratio** | 1.0x | **31.69x** | Collapses alert storms |
| **Mean Compute Time** | Manual triage | **73.75 ms** | Sub-second graph RCA |
| **Modeled MTT-Root-Cause** | 47.0 min | **2.4 min** | **19.6x faster** |

> **Demo Scoreboard (modeled synthetic incident):** Downtime reduced by **99.4%** (`215 min -> 1.2 min`), blast radius reduced by **80.0%** (`83.3% -> 16.7%`).

---

## Quickstart

### Option A: Docker Compose (Recommended)
```bash
cp .env.example .env
docker compose up --build -d
```

| Endpoint | URL |
| :--- | :--- |
| Command Center Dashboard | http://localhost:3000 |
| API Gateway & Swagger Docs | http://localhost:8000/docs |
| Live Microservices Isolation Matrix | http://localhost:8000/api/v1/services/status |
| Out-of-Band Status Page | http://localhost:8081 |
| Go Telemetry Ingester | http://localhost:8090/health |
| MinIO Console | http://localhost:9001 |

### Option B: Run Locally Without Docker
```bash
pip install -r backend/requirements.txt
bash scripts/start_microservices.sh
python3 status-page/server.py &
cd frontend && npm install && npm run dev
```

Stop local Python microservices anytime with:
```bash
bash scripts/stop_microservices.sh
```

### Makefile Shortcuts
```bash
make up               # Start full Docker Compose stack
make down             # Stop Docker Compose stack
make start-services   # Launch all 8 Python microservices locally
make stop-services    # Stop local Python microservices
make test             # Run Python test suite
make benchmark        # Run 36-scenario RCA benchmark
make build-go         # Test & build Go telemetry ingester
make build-frontend   # Type-check & build React frontend
```

---

## Try Fault Isolation Live

With services running, crash **only** `search-service` and verify `auth-service` stays healthy:

```bash
# 1. Crash only search-service
curl -X POST http://localhost:8000/api/v1/services/search-service/chaos/fail

# 2. Search returns isolated 503
curl http://localhost:8000/api/v1/search?q=storage

# 3. Login still returns 200 OK
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"approver"}'

# 4. Recover search-service
curl -X POST http://localhost:8000/api/v1/services/search-service/chaos/recover
```

---

## 6-Beat Guided Demo

Trigger each beat via the **Dashboard UI** or `POST /api/v1/demo/step?beat=<1..6>`:

1. **Hook:** Introduces how a single bad change cascades and how AEGIS isolates both changes and services.
2. **Without AEGIS:** Bad storage config rolls out globally, cascading into checkout, 911, and hospitals.
3. **With AEGIS:** Safe Change Guard catches the bad change at `1%` in `fd-west-1` and auto-rolls back.
4. **Outage Investigator:** Pinpoints the root-cause node, traces the cascade, ranks *"What changed?"*, and cites every evidence ID.
5. **Resilience:** Microgrid islands critical loads, continuous session auth locks a hijacked session, and deepfake / SD-JWT protect public trust.
6. **Scoreboard:** Compares downtime, blast radius, MTT-RC, and cost avoided side by side.

---

## Tests, Benchmark & Builds

```bash
# Python unit, API, Auto-SRE & isolation tests
PYTHONPATH=backend:. pytest backend/tests -v

# 36-scenario RCA benchmark vs baseline
python3 backend/scripts/run_benchmark.py

# Go ingester tests & binary build
cd ingester-go && go test -v ./... && go build -o ingester .

# Frontend type-check & production build
cd frontend && npm run build
```

All three checks run automatically in GitHub Actions (see [`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

---

## Project Structure

```text
aegis-outage-guard/
├── services/                 # 8 isolated FastAPI apps (gateway + 7 microservices)
├── backend/
│   ├── app/                  # Core engines (simulator, guard, investigator, microgrid,
│   │                         #   session_auth, digital_id, deepfake, autosre, demo)
│   ├── migrations/           # PostgreSQL + TimescaleDB schema & seed SQL
│   ├── scripts/              # Benchmark runner & DB seeder
│   └── tests/                # Core, API, Auto-SRE & microservice isolation tests
├── ingester-go/              # High-throughput Go 1.23 telemetry ingester
├── status-page/              # Standalone out-of-band status page
├── frontend/                 # React 18 + TypeScript + Tailwind Command Center
├── k8s/                      # Kubernetes namespace, services & ingress manifests
├── scripts/                  # Local start/stop scripts for Python microservices
├── benchmark/                # Saved 36-scenario benchmark results JSON
├── docs/                     # Architecture, API, benchmark, demo & pitch docs
└── docker-compose.yml        # Full-stack local orchestration
```

---

## Documentation Pack

- [ARCHITECTURE.md](docs/ARCHITECTURE.md) — Diagrams, event schemas, ERD, FMEA & OpenAPI overview
- [API_REFERENCE.md](docs/API_REFERENCE.md) — Endpoint catalog across all microservices
- [BENCHMARK_REPORT.md](docs/BENCHMARK_REPORT.md) — 36-scenario RCA benchmark report vs baseline
- [MODEL_CARDS.md](docs/MODEL_CARDS.md) — Anomaly detection & optimization model cards
- [DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) — Step-by-step 5-minute demo script
- [JUDGE_QA.md](docs/JUDGE_QA.md) — Technical & judge Q&A guide
- [PITCH_DECK.md](docs/PITCH_DECK.md) — Slide-by-slide pitch deck outline
- [BUSINESS_ADOPTION.md](docs/BUSINESS_ADOPTION.md) — Go-to-market & integration roadmap
- [ETHICS_AND_PRIVACY.md](docs/ETHICS_AND_PRIVACY.md) — Synthetic data, defensive sim & privacy safeguards
# aegis-outage-guard
# aegis-outage-guard
