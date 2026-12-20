# AEGIS City — API Reference

All client traffic routes through **API Gateway (`http://localhost:8000`)**, which isolates every downstream microservice behind an independent circuit breaker.

| Gateway Path | Routed Backend | Key Operations |
| :--- | :--- | :--- |
| `GET /api/v1/services/status` | `api-gateway` | Live health, latency, and circuit-breaker state for all 6 services |
| `POST /api/v1/services/{name}/chaos/{fail\|recover}` | `api-gateway` | Trigger/recover isolated fault on one backend service |
| `POST /api/v1/auth/login` | `auth-service:8001` | Issue signed HS256 RBAC JWT |
| `GET /api/v1/session/state`, `POST /api/v1/session/simulate-hijack`, `POST /api/v1/session/break-glass` | `auth-service:8001` | M5 continuous behavioral trust score & audited break-glass |
| `GET /api/v1/vc/registry`, `POST /api/v1/vc/issue`, `POST /api/v1/vc/present`, `POST /api/v1/vc/verify`, `POST /api/v1/vc/revoke` | `auth-service:8001` | M6 SD-JWT selective-disclosure verifiable credentials |
| `GET /api/v1/search?q=...`, `POST /api/v1/search/index` | `search-service:8002` | Independent search backend across nodes, scenarios, runbooks |
| `GET /api/v1/sim/topology`, `GET /api/v1/sim/state`, `POST /api/v1/sim/scenario/load`, `POST /api/v1/sim/clock`, `POST /api/v1/sim/inject` | `simulator-service:8003` | M1 city twin, controllable clock, chaos injection |
| `GET /api/v1/guard/state`, `POST /api/v1/guard/changes`, `POST /api/v1/guard/changes/{id}/advance`, `POST /api/v1/guard/bypass-attempt`, `POST /api/v1/guard/kill-switch`, `POST /api/v1/guard/freeze` | `guard-service:8004` | M2 progressive `1%→5%→25%→100%` rollout & policy enforcement |
| `POST /api/v1/investigator/analyze`, `POST /api/v1/investigator/ask`, `POST /api/v1/investigator/counterfactual`, `GET /api/v1/investigator/benchmark` | `investigator-service:8005` | M3 causal RCA, grounded Q&A, counterfactual rerun, 36-scenario benchmark |
| `POST /api/v1/microgrid/optimize`, `GET /api/v1/deepfake/cases`, `POST /api/v1/deepfake/analyze` | `resilience-service:8006` | M4 OR-Tools microgrid load-shedding & M7 deepfake/misinfo tracker |
| `POST /ingest`, `GET /stats`, `GET /recent` | `ingester-go:8090` | Go high-throughput telemetry batch ingester |
| `GET /api/status` | `status-page:8081` | Out-of-band status page cached snapshot relay |
