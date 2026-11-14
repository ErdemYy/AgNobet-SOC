# System overview

> Status legend: **Implemented** = exists in this repository and is tested.
> **Planned** = design intent only; no code yet.

AğNöbet is a Network Detection & Response (NDR) platform. Phase 0 delivers the
foundation only: a monorepo, a control-plane API with real health checks, typed
data contracts, a branded web shell, local infrastructure and documentation.
**No traffic is captured, analysed or detected in Phase 0.**

## Components

| Component | Path | Responsibility | Status |
|---|---|---|---|
| Web app | `apps/web` | Marketing site + (later) authenticated SOC dashboard. Next.js App Router, TypeScript strict, Tailwind v4. Currently: branded home page, navigation shell, TR/EN i18n, live backend health indicator. | Implemented (shell) |
| Control-plane API | `apps/api` | HTTP API for the UI and operators. FastAPI + Pydantic v2 + SQLAlchemy 2 (async) + Alembic. Currently: `/health/live`, `/health/ready`, `/api/v1/system/info`, audit-event persistence. | Implemented (foundation) |
| Data contracts | `packages/schema` | Versioned Pydantic v2 models for Sensor, NetworkEvent, DetectionSignal, Incident, Evidence, ThreatIndicator, Asset, AuditEvent. JSON Schema exported to `packages/schema/json/`. | Implemented |
| Shared TS config | `packages/config` | Base `tsconfig` shared by JS workspaces. | Implemented |
| PostgreSQL | `docker-compose.yml` | System of record (incidents, assets, audit log, configuration). | Implemented (local) |
| Redis | `docker-compose.yml` | Health-checked today; Redis Streams event bus later. | Implemented (connectivity only) |
| Detector | `apps/detector` | Consumes normalised events, emits DetectionSignals. | Planned (Phase 3) |
| Sensors | `sensors/suricata`, `sensors/zeek` | Sensor configuration and shippers. | Planned (Phase 1) |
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

## Module boundaries

* `apps/web` never talks to PostgreSQL or Redis; only to the API over HTTP.
* `apps/api` owns the PostgreSQL schema (Alembic migrations live in `apps/api/migrations`).
* `packages/schema` has no I/O and depends only on Pydantic. Every Python
  service imports contracts from it; non-Python consumers use the JSON Schema.
* Future `apps/detector` will read from Redis Streams and write signals back;
  it will not expose HTTP to the browser.

## Planned target architecture

See [event-pipeline.md](event-pipeline.md) for the observation → signal →
incident flow and [../roadmap/development-phases.md](../roadmap/development-phases.md)
for sequencing.
