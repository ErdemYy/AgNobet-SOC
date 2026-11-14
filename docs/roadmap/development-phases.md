# Development phases

Each phase ends with a written report in `docs/reports/` and explicit
acceptance. A phase does not start until the previous one is accepted.

| Phase | Scope | Exit criteria (summary) |
|---|---|---|
| **0 — Foundation** *(current)* | Monorepo, API health/info, contracts v1, audit persistence, web shell with TR/EN and live health indicator, Docker Compose (PostgreSQL, Redis), docs, CI definition. | All quality gates executed and green; report accepted. |
| 1 — Sensors & ingestion | AuthN/Z foundation (R-01) for sensors; sensor registration; Suricata EVE + Zeek log shipping into a validated ingest endpoint; isolated lab with PCAP replay producing *labelled synthetic* data. | Events from lab PCAPs stored with correct provenance; ingest auth + size limits tested. |
| 2 — Event pipeline | Redis Streams (`events.v1`), consumer groups, normalisation, retention/back-pressure; decision on ClickHouse for raw events. | Throughput and failure-recovery tests; no event loss under restart. |
| 3 — Detection | `apps/detector`: signature normalisation, behavioural detections (scan, beaconing, DNS anomalies), threat-intel enrichment, MITRE mapping. | Detection tests on labelled lab data with documented precision/recall. |
| 4 — Incidents & SOC dashboard | Correlation into incidents, analyst workflow (verdicts, evidence), user auth (OIDC), RBAC, dashboard UI. | Analyst can triage end-to-end; every verdict audited. |
| 5 — ML, response, 3D map, landing page | LightGBM anomaly signals (as signals only), analyst-approved response actions with dry-run, React Three Fiber Orbital Threat Map, cinematic marketing site (GSAP). | ML evaluated offline before use; response actions require approval + audit. |

Ordering of 5's sub-items may change; the marketing landing page can be pulled
forward independently because it does not depend on detection code.
