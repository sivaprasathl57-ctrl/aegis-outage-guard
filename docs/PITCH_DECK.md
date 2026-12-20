# AEGIS City — Pitch Deck Outline (10 Slides)

1. **Title:** AEGIS City — The Outage-Proof Platform. One-line pitch & live URL.
2. **The Problem:** Real-world multi-hour cloud outages (millions/hr lost) follow one pattern: wide bad change → cascading failures → slow blind RCA → panic/rumors.
3. **Why Current Tools Fail:** Alerting tells you *everything* is broken; monolith backends let one bug crash *everything*; ungrounded AI hallucinates causes.
4. **The AEGIS Solution:** 3 pillars — **Prevent (1% Canary Guard)** · **Isolate (Separate Microservices + Circuit Breakers)** · **Investigate (Causal Graph RCA in Minutes)**.
5. **Architecture:** Mermaid diagram showing isolated microservices (`auth`, `search`, `sim`, `guard`, `investigator`, `resilience`, `ingester-go`, `oob-status-page`) behind API Gateway.
6. **Live Demo Highlight:** Side-by-side Beat 2 (cascade) vs Beat 3 (1% auto-rollback) + Beat 4 (cited Q&A) + killing `search-service` live while Login stays up.
7. **Benchmark Proof:** 36-scenario evaluation table — Top-1/Top-3 accuracy, Cause accuracy, FPR, and alert compression vs threshold-triage baseline.
8. **Cyber-Physical Resilience:** OR-Tools microgrid load-shedding (hospitals first), M5 continuous session trust, M6 SD-JWT verifiable credentials, M7 deepfake/rumor tracker.
9. **Business Model & Adoption:** Plug into Prometheus, OpenTelemetry, Kubernetes, and GitHub Actions without rip-and-replace.
10. **Roadmap & Ask:** BBS+ zero-knowledge VC upgrade, Kafka adapter, production K8s Admission Controller, pilot with regional SRE & civic infrastructure teams.
