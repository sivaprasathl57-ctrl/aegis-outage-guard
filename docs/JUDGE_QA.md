# AEGIS City — Judge Q&A Cheat Sheet

**Q1: How is this different from Datadog, PagerDuty, or Grafana?**
Datadog alerts you *after* metrics break, and PagerDuty pages humans into the alert storm. AEGIS closes the **full loop**: (1) prevents bad rollouts at 1% with unbypassable progressive gates, (2) isolates every functional backend behind circuit breakers so one service crash never cascades, and (3) runs causal graph RCA + counterfactual simulation + strictly cited Q&A to turn alert storms into one verified root cause in minutes.

**Q2: How does your architecture avoid a single point of failure?**
Every major function runs as its own independent microservice (`auth-service:8001`, `search-service:8002`, `simulator-service:8003`, `guard-service:8004`, `investigator-service:8005`, `resilience-service:8006`, `ingester-go:8090`, and `status-page:8081`) behind an API Gateway with per-service circuit breakers and strict timeouts. Even if `search-service` crashes completely, Login (`auth-service`), Safe Change Guard, Investigator, and the out-of-band status page stay online.

**Q3: How do you avoid hallucinations in the AI Investigator?**
Every sentence in the timeline, runbook, PIR, and "Ask the incident" Q&A must cite retrieved evidence IDs (`evt-*`, `log-*`, `sig-*`). Queries outside retrieved telemetry (e.g., *"What is the stock price tomorrow?"*) deterministically return `unknown` with zero citations.

**Q4: How do you avoid false alarms / alert fatigue?**
We combine z-score baseline + `IsolationForest` anomaly scoring with topology-aware connected-component clustering, collapsing dozens of cascading symptom alerts into a single root-cause incident cluster.

**Q5: How does it scale in the real world?**
Telemetry enters through our stateless **Go ingester** into partitioned **Redis Streams / Kafka**, time-series metrics land in **TimescaleDB**, and every microservice scales horizontally as independent Kubernetes Deployments with readiness probes and memory/CPU limits.

**Q6: Did you claim to know the root cause of the Dec 2026 Azure/M365 outages?**
No. Public reports conflict, so AEGIS explicitly models them as **synthetic replayable patterns** inspired by public reports — never asserting confirmed causes for any real company's incident.

**Q7: What's the business model?**
Open-core adoption (simulator + guard + OTel connector free), with **Team ($499/mo)** and **Enterprise / Municipal Critical-Infra ($5k–$25k/mo)** tiers adding SSO, compliance audit exports, multi-region Kubernetes operator, and SLA support.
