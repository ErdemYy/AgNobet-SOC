# AğNöbet

**Ağını izle. Tehditleri keşfet. Güvende kal.**

AğNöbet is a Network Detection & Response (NDR) platform under construction.
It is planned to ingest Suricata and Zeek telemetry, run signature,
behavioural, threat-intelligence and ML-assisted detection, correlate signals
into incidents mapped to MITRE ATT&CK, and support analyst-approved response.

> **Current state: Phase 0 (foundation).** This build does **not** capture or
> analyse traffic and does **not** produce detections. See
> [What works today](#what-works-today) and the
> [Phase 0 report](docs/reports/phase-0-foundation.md).

## Architecture

```
apps/web          Next.js 16 (App Router, TS strict, Tailwind v4) — branded shell, TR/EN, live health
apps/api          FastAPI control-plane API — health, system info, audit persistence
packages/schema   Versioned Pydantic v2 contracts + exported JSON Schema
packages/config   Shared TypeScript config
docker-compose.yml PostgreSQL 17 + Redis 8 (loopback only, password-protected)
docs/             Architecture, ADRs, design, security, roadmap, reports
```

Details: [system overview](docs/architecture/system-overview.md) ·
[event pipeline & data model](docs/architecture/event-pipeline.md) ·
[ADR-001](docs/adr/ADR-001-architecture.md) · [ADR-002](docs/adr/ADR-002-backend-stack.md) ·
[design reference](docs/design/design-reference.md) · [design tokens](docs/design/design-tokens.md) ·
[threat model](docs/security/threat-model.md) · [roadmap](docs/roadmap/development-phases.md)

## Requirements

| Tool | Version used | Notes |
|---|---|---|
| Node.js | 24.x | `engines.node >= 24` |
| pnpm | 12.6.0 | pinned via `packageManager` |
| Python | 3.12+ | |
| uv | 0.12+ | Python workspace & lockfile |
| Docker Desktop | 29.x with Compose v2 | Linux engine (WSL2 on Windows) |

## Local development

```powershell
# 1. Configuration (once). Replace every CHANGE_ME — the API refuses to start otherwise.
Copy-Item .env.example .env

# 2. Infrastructure
docker compose up -d --wait

# 3. Python deps + database schema
uv sync --all-packages
uv run alembic -c apps/api/alembic.ini upgrade head

# 4. API  → http://127.0.0.1:8000  (Swagger UI at /docs in development only)
uv run agnobet-api

# 5. Web  → http://127.0.0.1:3000   (second terminal)
pnpm install
pnpm dev
```

Stop infrastructure with `docker compose down` (add `-v` to delete local data).

## Tests and quality gates

```powershell
# Python (integration tests need step 2 + 3 above)
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest                        # set AGNOBET_SKIP_INTEGRATION=1 to skip DB/Redis tests

# Web
pnpm typecheck
pnpm lint
pnpm test                            # Vitest + React Testing Library
pnpm build
pnpm exec playwright install chromium   # once
pnpm e2e                             # starts API + `next start`; needs a prior `pnpm build`

# Everything in order
pwsh -File scripts/check.ps1
```

Regenerate JSON Schemas after editing contracts: `uv run python -m agnobet_schema.export`.

## Environment configuration

All API settings use the `AGNOBET_` prefix and are validated at startup
(`apps/api/src/agnobet_api/config.py`).

| Variable | Purpose |
|---|---|
| `AGNOBET_ENV` | `development` \| `test` \| `production`. Docs are served only in `development`. |
| `AGNOBET_LOG_LEVEL` | `DEBUG` \| `INFO` \| `WARNING` \| `ERROR` |
| `AGNOBET_DATABASE_URL` | `postgresql+asyncpg://…` (required) |
| `AGNOBET_REDIS_URL` | `redis://` or `rediss://` (required) |
| `AGNOBET_CORS_ORIGINS` | Comma-separated explicit origins; `*` is rejected |
| `POSTGRES_*`, `REDIS_PASSWORD`, `*_PORT` | Used by `docker-compose.yml` |
| `NEXT_PUBLIC_AGNOBET_API_URL` | API base URL used by the browser (public, never a secret) |

Use `127.0.0.1` rather than `localhost` in URLs: containers publish on IPv4
loopback only, and on Windows `localhost` resolves to `::1` first.

## What works today

* `GET /health/live` — process liveness.
* `GET /health/ready` — real checks: PostgreSQL `SELECT 1` + Alembic revision at
  head, Redis `PING`; `200` when ready, `503` with per-dependency status otherwise.
* `GET /api/v1/system/info` — version, schema version, environment and an
  honest capability list (everything detection-related is `planned`).
* Data contracts v1 for Sensor, NetworkEvent, DetectionSignal, Incident,
  Evidence, ThreatIndicator, Asset, AuditEvent, with JSON Schema export.
* Append-only `audit_events` table (DB trigger blocks UPDATE/DELETE).
* Web: Turkish-default branded home page, navigation shell (mobile menu),
  EN translation, dark design tokens, and a backend connectivity indicator
  driven by the real readiness response (checking / connected / degraded / disconnected).

## Planned (not implemented)

Authentication & RBAC, sensor registration, Suricata/Zeek ingestion, Redis
Streams pipeline, behavioural detection, threat-intel enrichment, ML anomaly
signals, incident correlation, MITRE mapping UI, response actions, SOC
dashboard, 3D Orbital Threat Map, cinematic landing page, ClickHouse.

## Security limitations

* **No authentication.** The API must stay on loopback until auth lands (threat model R-01).
* No TLS, no CSP, no rate limiting yet. Local development only.
* The API connects to PostgreSQL as the schema owner; least-privilege runtime role pending (R-10).
* Full list: [docs/security/threat-model.md](docs/security/threat-model.md).

## License

Not yet decided. All rights reserved until a license is added.
