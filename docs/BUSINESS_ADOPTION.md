# AEGIS City — Business Model & Real-World Adoption Path

## Target Customers
1. **Mid-to-large SaaS & FinTech SRE teams** running multi-region cloud platforms with strict uptime SLAs.
2. **Smart-city / critical-infrastructure operators** (hospitals, transit, utilities, emergency dispatch).
3. **Regulated enterprises** needing immutable change-audit trails and verified crisis communications.

## Pricing Model
- **Open-Core (Free):** City Simulator, Chaos Lab, OpenTelemetry schema, local Investigator CLI.
- **Growth ($499/mo per cluster):** Safe Change Guard GitHub Actions gate, Slack/PagerDuty alert collapsing, 30-day TimescaleDB retention.
- **Enterprise / Civic Infra ($5K–$25K/mo):** Multi-region Kubernetes operator, immutable MinIO compliance vault, M5/M6 SSO + SD-JWT attestations, M7 crisis-comms tracking, 24/7 SLA.

## Zero-Rip-and-Replace Integration Path
| Existing Tool | AEGIS Integration |
| :--- | :--- |
| **Prometheus / OpenTelemetry** | Point OTLP exporter to `ingester-go:8090` — immediate topology correlation |
| **GitHub Actions / ArgoCD** | Call `POST /api/v1/guard/changes` as a required rollout gate (`1%→5%→25%→100%`) |
| **Kubernetes** | Admission webhook rejects unguarded direct production mutations; manifests provided in `k8s/` |
| **Slack / PagerDuty** | Replace 40 raw paging alerts with 1 clustered incident card containing origin + runbook + cited evidence |
