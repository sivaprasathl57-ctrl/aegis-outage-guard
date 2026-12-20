# AEGIS City — 5-Minute Winning Demo Script

| Time | Beat | Action | What to Say |
| :---: | :--- | :--- | :--- |
| **0:00–0:30** | **1. Hook** | Open Dashboard (Beat 1) | "Major cloud outages cost millions per hour because one bad change reaches too wide, failures cascade, and teams hunt blind. AEGIS stops bad changes at 1%, isolates every backend service, and finds root cause in minutes." |
| **0:30–1:30** | **2. WITHOUT AEGIS** | Click **Beat 2: WITHOUT AEGIS** | "Watch this synthetic pattern inspired by public storage outage reports. One unprotected config rolls out to Primary Storage. Watch the red cascade race down compute, identity, checkout, 911, and hospitals. Alerts flood — 3.6 hours modeled downtime." |
| **1:30–2:30** | **3. WITH AEGIS Guard** | Click **Beat 3: WITH Guard (1%)** | "Exact same bad change — now with Safe Change Guard. Policy blocks any bypass attempt (HTTP 409). The change enters a 1% canary in `fd-west-1`. Error rate spikes to 24%, the health gate triggers auto-rollback in 48 seconds, and blast radius stays contained." |
| **2:30–4:00** | **4. Investigator Showpiece** | Click **Beat 4: Investigator** | "When a cascade does happen, Investigator collapses the alert storm into 1 cluster, pinpoints `sto-primary-west` as the origin, ranks 'What changed?' above decoy deploys, classifies it as `internal_change` (not an attack), computes the counterfactual, and answers a live judge question with cited evidence — or says `unknown` when asked an unsupported trap question." |
| **4:00–4:45** | **5. Isolation + Resilience** | Click **Beat 5: Resilience** + **Microservices** tab | "Bonus: our microgrid keeps hospitals & 911 up in island mode; Continuous Auth locks a hijacked operator; SD-JWT verifies official alerts; Deepfake Tracker flags a viral blackout rumor. And in **Microservices**, crash `search-service` live — Login (`auth-service`) keeps working 100%!" |
| **4:45–5:00** | **6. Scoreboard** | Click **Beat 6: Scoreboard** | "80% smaller blast radius, 99.4% less downtime, 19.6x faster root cause, and ~$8.98M modeled cost avoided per major incident. Thank you!" |

### Stage Safety Checklist
- OOB Status Page open in a second tab (`http://localhost:8081`).
- Offline preview fallback built into frontend if Wi-Fi/backend drops.
- Pre-record a 5-minute backup screen recording after final rehearsal.
