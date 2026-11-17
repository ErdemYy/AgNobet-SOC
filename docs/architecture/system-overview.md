# System overview

Phase 5B: [ADR-013](../adr/ADR-013-controlled-mtls-sensor-ingestion.md),
[kontrollü bağlantı](sensor-connectivity-and-enrollment.md),
[kalıcı kabul ve heartbeat](sensor-ingestion-and-heartbeat.md).
Mevcut offline normalizer/Redis/persister ve SOC korunur. Yeni opt-in lab
sınırı browser API'sinden ayrıdır; kalıcı kabul otoritesi PostgreSQL inbox'tır.
Ana API sensör credential'ı veya heartbeat kanıtı üretemez; yalnız yönetir/okur.

Phase 5A güncel sınırı: [sensör güveni](sensor-trust.md),
[saklama/deployment](retention-and-deployment.md). Yerel ADMIN kontrol düzlemi,
enrollment çekirdeği, versioned offline batch validator ve secretsız operasyon
görünürlüğü uygulanır. Uzak sensör adapter'ı, public ingress ve live capture
yoktur. Offline normalizer/Redis/persister/detector/correlator ve kabul edilen
SOC/Orbital korunur. Aşağıdaki eski faz açıklamaları tarihsel kayıttır;
detector ve correlation Phase 2B/2C'de, araştırma ML'si Phase 3B'de uygulanmıştır.

Phase 4B frontend: the authenticated application now has a responsive SOC
sidebar/topbar and a protected `/overview` composed from existing read-only
APIs. See [frontend architecture](frontend.md) and
[ADR-010](../adr/ADR-010-soc-design-system.md). Historical component-status
descriptions below reflect their original phases; the latest implementation
and limitations are recorded in the corresponding phase reports.

> Status legend: **Implemented** = exists in this repository and is tested.
> **Planned** = design intent only; no code yet.

AğNöbet is a Network Detection & Response (NDR) platform. Phase 0 delivered the
foundation. Phase 1 adds **offline** analysis of explicitly selected PCAP files
with real Suricata and Zeek engines, a Redis Streams -> PostgreSQL pipeline and
a read-only telemetry API/page. Phase 2A adds local accounts, server-side
sessions, ADMIN/ANALYST authorization on every non-public route, a security
audit trail and a persisted sensor registry (ADR-004). **Nothing is captured
live and nothing is detected or correlated yet**; IDS alerts are stored as
observations only.

## Components

| Component | Path | Responsibility | Status |
|---|---|---|---|
| Web app | `apps/web` | Marketing site + (later) authenticated SOC dashboard. Next.js App Router, TypeScript strict, Tailwind v4. Currently: branded home page, navigation shell, TR/EN i18n, live backend health indicator. | Implemented (shell) |
| Control-plane API | `apps/api` | HTTP API for the UI and operators. FastAPI + Pydantic v2 + SQLAlchemy 2 (async) + Alembic. Currently: `/health/live`, `/health/ready`, `/api/v1/system/info`, audit-event persistence. | Implemented (foundation) |
| Data contracts | `packages/schema` | Versioned Pydantic v2 models for Sensor, NetworkEvent, DetectionSignal, Incident, Evidence, ThreatIndicator, Asset, AuditEvent. JSON Schema exported to `packages/schema/json/`. | Implemented |
| Shared TS config | `packages/config` | Base `tsconfig` shared by JS workspaces. | Implemented |
| PostgreSQL | `docker-compose.yml` | System of record (incidents, assets, audit log, configuration). | Implemented (local) |
| Redis | `docker-compose.yml` | Health check + Redis Streams telemetry bus (`agnobet:network-events:v1`, DLQ). | Implemented |
| Ingestion | `apps/ingest` | `agnobet-ingest` CLI: PCAP validation, deterministic lab fixture, Suricata/Zeek container adapters, normalisation, stream publisher, consumer (retry, reclaim, DLQ, back-pressure). | Implemented (offline PCAP) |
| Detector | `apps/detector` | Consumes normalised events, emits DetectionSignals. | Planned (Phase 3) |
| Sensor config | `sensors/suricata`, `sensors/zeek` | Versioned engine configuration (EVE-only output, community-id, harmless local rule sid 9000001; Zeek JSON logs). | Implemented (offline); live sensors/shippers planned |
| ML | `ml/` | Offline training/evaluation of anomaly models (LightGBM). | Planned (Phase 5) |
| Lab | `lab/` | Isolated traffic-generation lab; produces *synthetic* data only. | Planned (Phase 1+) |
| Analytics store | — | ClickHouse for high-volume event storage. | Planned (decision in Phase 2) |

Directories for planned components are intentionally **not** created yet, to
avoid empty placeholders. See [ADR-001](../adr/ADR-001-architecture.md).

## Runtime topology (Phase 0)

```
 Browser ──HTTP GET /health/ready──▶ FastAPI (127.0.0.1:8000)
    ▲                                   │  SELECT 1 + alembic_version
    │ Next.js (127.0.0.1:3000)          ├──────────────▶ PostgreSQL 17 (127.0.0.1:5432, docker)
    └── server-rendered page            └──PING────────▶ Redis 8 (127.0.0.1:6379, docker, AUTH)
```

* The browser calls the API directly; CORS is an explicit allow-list.
* All ports bind to loopback only.
* The API starts even when dependencies are down: liveness stays green,
  readiness returns `503` with per-dependency status.

## Runtime topology (Phase 1 additions)

```
 agnobet-ingest analyze --docker run --network none--> Suricata 8.0.8 / Zeek 9.0.1 (local PCAP only)
        | XADD
        v
 Redis 8 stream --XREADGROUP/XACK--> agnobet-ingest consume --INSERT ON CONFLICT--> PostgreSQL
                                                                                      ^
 Browser /telemetry --GET /api/v1/telemetry/* (loopback + Host allow-list)--> FastAPI -+
```

## Runtime topology (Phase 2A)

```
 Browser ──(same origin, cookie __Host-agnobet_session)──▶ Next.js 127.0.0.1:3000
                                                            │  proxy.ts: CSP nonce, login redirect (UX)
                                                            │  rewrites /api/* and /health/*
                                                            ▼
                                       FastAPI 127.0.0.1:8000  (Host allow-list → CSRF Origin gate →
                                                                session 401 → role 403 → scope)
                                         ├── PostgreSQL: users, user_sessions, sensors, audit_events,
                                         │               analysis_runs, network_observations
                                         └── Redis: login-failure counters (fail closed), telemetry streams
 agnobet-detect run (Phase 2B) ── consumer group "detectors" on agnobet:network-events:v1
                                  ├── PostgreSQL: reads persisted runs (evaluate_run), writes
                                  │   detection_signals / checkpoints / late observations / detectors
                                  └── Redis: XREADGROUP/XACK, detection DLQ, advisory lock in PostgreSQL
 agnobet-correlate run (Phase 2C) ── PostgreSQL only (no Redis): detection_signals without a
                                    │   correlation_processed row (anti-join), one transaction per signal →
                                    │   incidents / incident_signals / incident_entities / incident_history /
                                    │   correlation_processed; correlation_state heartbeat; advisory lock
                                    └── reads network_observations (scan destinations, DNS answers) and
                                        analysis_runs (PCAP hash = observation domain)
 agnobet-intel run (Phase 3A) ── the ONLY outbound HTTPS client (allowlisted provider hosts)
                                │   intel_providers / intel_refreshes / intel_indicators /
                                │   intel_indicator_sources / intel_vulnerabilities / intel_matches
                                └── reads network_observations; writes threat_intel signals into
                                    detection_signals (picked up by agnobet-correlate)
 agnobet-ml (Phase 3B, CLI) ── offline: data/ml (raw → prepared → models, git-ignored; the only
                             │   outbound fetch is the allowlisted UNSW share, `fetch` only)
                             │   ml_models / ml_model_events / ml_evaluations / ml_inferences /
                             │   ml_drift / ml_host_windows / ml_host_anomalies
                             └── reads network_observations (Zeek conn); never writes signals
 agnobet-ingest analyze ── Docker: Suricata 8.0.8 / Zeek 9.0.1 containers (--network none)
 Shell ── agnobet-admin (bootstrap / recovery) ──▶ PostgreSQL directly (audited; never via HTTP)
```

Runtime links that static analysis (Graphify) cannot see:

* browser → Next.js rewrite → API (HTTP; configured in `apps/web/next.config.ts`);
* Next.js server components → `GET /api/v1/auth/session` with the forwarded cookie;
* API → Redis keys `agnobet:auth:fail:*` (throttling);
* `sensors.id` ⇄ `network_observations.sensor_id` (deterministic UUIDv5, no FK
  because observations may predate registration);
* `agnobet-admin` → database (no API involvement).
* Phase 2B: `agnobet-detect` ⇄ Redis consumer group `detectors` (stream entries are
  triggers for recordings); `agnobet-detect` → PostgreSQL `network_observations`
  (evaluation of persisted runs) and the four detection tables; publisher
  back-pressure ⇄ lag of *all* groups (`max_group_lag`); web `/detections` →
  `/api/v1/detections/*` through the Next.js rewrite. `detection_signals.event_ids`
  → `network_observations.id` is a logical reference (no FK).
* Phase 2C: `agnobet-correlate` → PostgreSQL only (SQL anti-join on
  `correlation_processed`, `SELECT … FOR UPDATE` on `incidents`, advisory lock
  `agnobet-correlator`); it reads `network_observations.attributes`
  (`dns.answers`) and `dst_ip` for evidence relations and `analysis_runs.pcap_sha256`
  for the observation domain. API writes and correlator writes meet on the
  `incidents.version` column (optimistic concurrency). Web `/incidents` and
  `/incidents/[id]` → `/api/v1/incidents/*` through the Next.js rewrite.
  `incident_signals.signal_id` → `detection_signals.id` is a real FK (RESTRICT).

* Phase 3A: API `POST /intelligence/providers/{id}/refresh` → `intel_refreshes`
  row `queued` → `agnobet-intel run` claims it (`FOR UPDATE SKIP LOCKED`) and
  fetches; the API itself never connects out. Matching joins
  `network_observations` (btree/GiST/expression indexes) in SQL; the
  correlator reads flow keys (`community_id`, `engine_record_id`) for
  independence. `/api/v1/system/info` runs live dependency checks.

* Phase 3B: `agnobet-ml infer` anti-joins `network_observations` against
  `ml_inferences` (unique per model × observation); the API reads model
  artifacts only to re-hash them (`Settings.ml_models_dir`), and the CLI
  loads them only through `registry.load` after checksum checks.
  `ml_inferences.observation_id` → `network_observations.id` is a logical
  reference (no FK). The registry status in PostgreSQL and the files under
  `data/ml/models` must stay consistent; Graphify cannot see this link.

* Phase 4A (web): `/` is composed from `src/components/landing/*`. Server
  components render all copy; client islands are the header (dialog menu,
  IntersectionObserver for the active section), the detector and preview
  tablists and the live status (`HealthProvider` → `GET /health/ready`). The
  planet stage, preloader, reveals and header background are pure CSS
  (scroll/view timelines) — Graphify sees the component imports but not the
  CSS-only motion coupling between `PlanetStage`, `.lp-section` and the
  document scroll. Preview images are static screenshots of the app (captured
  against the isolated test database); they do not fetch data. The page reads
  the session only to choose the CTA and the `agn_intro` cookie only to skip
  the intro.

## Module boundaries

* `apps/web` never talks to PostgreSQL or Redis; only to the API over HTTP.
* `apps/api` owns the PostgreSQL schema (Alembic migrations live in `apps/api/migrations`),
  including the telemetry ORM models that `apps/ingest` writes through.
* `apps/ingest` depends on `apps/api` (settings, models) and `packages/schema`;
  the API never imports `apps/ingest`. They share only the stream names in
  `agnobet_api.config`.
* `packages/schema` has no I/O and depends only on Pydantic. Every Python
  service imports contracts from it; non-Python consumers use the JSON Schema.
* `apps/detector` reads Redis Streams and PostgreSQL and writes signals; it
  exposes no HTTP.
* `apps/correlator` reads signals/observations and writes incidents; it
  imports API models but the API never imports it. Lifecycle rules for analyst
  actions live in the API (`incident_lifecycle.py`); the correlator never
  changes a status, assignment or disposition.

## Planned target architecture

See [event-pipeline.md](event-pipeline.md) for the observation → signal →
incident flow and [../roadmap/development-phases.md](../roadmap/development-phases.md)
for sequencing.
