# Development phases

Each phase ends with a written report in `docs/reports/` and explicit
acceptance. A phase does not start until the previous one is accepted.

| Phase | Scope | Exit criteria (summary) |
|---|---|---|
| **0 — Foundation** *(accepted)* | Monorepo, API health/info, contracts v1, audit persistence, web shell with TR/EN and live health indicator, Docker Compose (PostgreSQL, Redis), docs, CI definition. | All quality gates executed and green; report accepted. |
| **1 — Offline telemetry pipeline** *(accepted)* | Schema 1.1; deterministic synthetic lab PCAP; real Suricata 8.0.8 + Zeek 9.0.1 in isolated containers; normalisation with source provenance; Redis Streams with ack-after-commit, pending recovery, retry limit, DLQ, back-pressure; PostgreSQL storage; read-only loopback telemetry API; TR/EN telemetry page. See [phase-1 report](../reports/phase-1-telemetry.md). | Real engines process the fixture; events traceable PCAP -> API; recovery tests; synthetic labelling verified. |
| **2A — Authentication, authorization & sensor registry** *(accepted)* | Local accounts (Argon2id), opaque server-side sessions, CSRF, login throttling, ADMIN/ANALYST RBAC (deny by default), protected telemetry, admin bootstrap/recovery CLI, security audit trail, persisted sensor registry with evidence-derived status, login + admin UI (TR/EN), web CSP, Redis host-port override. See [phase-2a report](../reports/phase-2a-security.md). | R-01 resolved for API access; security regression suite green. |
| **2B — Behavioral detection** *(delivered, awaiting acceptance)* | `apps/detector`: six explainable detectors (port scan, SSH brute force, C2 beaconing, DNS tunneling, DGA-like DNS, unusual outbound transfer); event-time windows with documented lateness; cross-engine deduplication; detection consumer group with checkpoint-then-ack and deterministic signal ids; replay from PostgreSQL; signal schema 1.2 with bilingual explanations, thresholds and ATT&CK rationale; read-only detection API with sensor-visibility scope; Detections UI. See [ADR-005](../adr/ADR-005-behavioral-detection.md) and the [phase-2b report](../reports/phase-2b-detection.md). | Positive and negative tests per detector; replay/crash/outage tests; real-engine scenario PCAP yields exactly the expected signals; no fabricated detections. |
| 2C — Sensor enrollment & pipeline scale | Machine authentication for sensors (mTLS / signed credentials), shipper -> validated ingest endpoint, rate/size limits, throughput tests, retention, ClickHouse decision, live capture design (if authorised), SSO/MFA. | Ingest auth tested; no event loss under restart at target throughput. |
| 3 — Detection extensions | Signature/alert normalisation into signals, threat-intel enrichment, detector tuning, ATT&CK coverage review. Behavioral detection itself was delivered in 2B. | Detection tests on labelled lab data with documented precision/recall. |
| 4 — Incidents & SOC dashboard | Correlation into incidents, analyst workflow (verdicts, evidence), user auth (OIDC), RBAC, dashboard UI. | Analyst can triage end-to-end; every verdict audited. |
| 5 — ML, response, 3D map, landing page | LightGBM anomaly signals (as signals only), analyst-approved response actions with dry-run, React Three Fiber Orbital Threat Map, cinematic marketing site (GSAP). | ML evaluated offline before use; response actions require approval + audit. |

Ordering of 5's sub-items may change; the marketing landing page can be pulled
forward independently because it does not depend on detection code.
