# Development phases

Each phase ends with a written report in `docs/reports/` and explicit
acceptance. A phase does not start until the previous one is accepted.

| Phase | Scope | Exit criteria (summary) |
|---|---|---|
| **0 — Foundation** *(accepted)* | Monorepo, API health/info, contracts v1, audit persistence, web shell with TR/EN and live health indicator, Docker Compose (PostgreSQL, Redis), docs, CI definition. | All quality gates executed and green; report accepted. |
| **1 — Offline telemetry pipeline** *(delivered, awaiting acceptance)* | Schema 1.1; deterministic synthetic lab PCAP; real Suricata 8.0.8 + Zeek 9.0.1 in isolated containers; normalisation with source provenance; Redis Streams with ack-after-commit, pending recovery, retry limit, DLQ, back-pressure; PostgreSQL storage; read-only loopback telemetry API; TR/EN telemetry page. See [phase-1 report](../reports/phase-1-telemetry.md). | Real engines process the fixture; events traceable PCAP -> API; recovery tests; synthetic labelling verified. |
| 2 — Sensors, auth & pipeline scale | **Moved from Phase 1:** AuthN/Z (R-01), sensor registration, shipper -> validated ingest endpoint, rate/size limits. Plus throughput tests, retention, ClickHouse decision, live capture design (if authorised). | Ingest auth tested; no event loss under restart at target throughput. |
| 3 — Detection | `apps/detector`: signature normalisation, behavioural detections (scan, beaconing, DNS anomalies), threat-intel enrichment, MITRE mapping. | Detection tests on labelled lab data with documented precision/recall. |
| 4 — Incidents & SOC dashboard | Correlation into incidents, analyst workflow (verdicts, evidence), user auth (OIDC), RBAC, dashboard UI. | Analyst can triage end-to-end; every verdict audited. |
| 5 — ML, response, 3D map, landing page | LightGBM anomaly signals (as signals only), analyst-approved response actions with dry-run, React Three Fiber Orbital Threat Map, cinematic marketing site (GSAP). | ML evaluated offline before use; response actions require approval + audit. |

Ordering of 5's sub-items may change; the marketing landing page can be pulled
forward independently because it does not depend on detection code.
