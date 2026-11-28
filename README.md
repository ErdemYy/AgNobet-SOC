# AğNöbet

> **Güncel: Phase 5B — kontrollü mTLS sensör bağlantısı; kullanıcı incelemesi.**
> Başlangıç `47cc540`: Phase 5A kullanıcı tarafından ACCEPTED/CLOSED.
> SOC/Orbital ve offline PCAP korunur. Opt-in, loopback, izole laboratuvar
> bağlantısı; sertifika bağlı enrollment/rotation; PostgreSQL kalıcı inbox,
> bounded Redis relay ve gerçek authenticated heartbeat temeli eklenmiştir.
> **Genel uzak alım, gerçek trafik yakalama ve üretim ML kapalıdır. Üretim
> deployment onayı verilmez; fazı kabul edecek kişi kullanıcıdır.**
> [Teknik rapor](docs/reports/phase-5b-technical-report.md) ·
> [Güvenlik](docs/reports/phase-5b-security-review.md) ·
> [ADR-013](docs/adr/ADR-013-controlled-mtls-sensor-ingestion.md) ·
> [Enrollment](docs/architecture/sensor-connectivity-and-enrollment.md) ·
> [Kabul/heartbeat](docs/architecture/sensor-ingestion-and-heartbeat.md) ·
> [Backup/retention](docs/architecture/backup-restore-and-retention.md).
> Aşağıdaki eski faz başlıkları tarihsel kayıtları korur.

**Ağını izle. Tehditleri keşfet. Güvende kal.**

Phase 5B işletimi: `uv run agnobet-sensor-lab --help` dinleyici açmaz.
`serve` ayrıca özel config, ayrıcalıksız DB rolü, `*_test` DB ve
`--acknowledge-isolated-lab` gerektirir; yalnız `127.0.0.1` bağlar.
Runtime superuser/owner bağlantısı reddedilir. Migration ayrı control plane'dir.
Gerçek sır/anahtar/yedekler `data/phase5b` ve `.env.local` içindedir; commit edilmez.
6380 geliştirme Redis'i ile 16380 izole fault-test Redis'i ayrıdır; 6379'a dokunulmaz.

Bu fazın testlerini `uv run python -m scripts.phase5b_validate pytest ...`
ve `... e2e ...` ile çalıştırın. Doğrudan eski pytest komutlarında explicit
izole URL verilmemesi developer verisine yazma riski taşır; wrapper zorunludur.
SOC E2E için önce yalnız bir kez `... e2e-seed` yeni sentetik snapshot oluşturur;
mevcut Phase 5A lab salt okunur kaynaktır. Var olan manifest/DB üzerine yazılmaz.

AğNöbet is a Network Detection & Response (NDR) platform under construction.
It is planned to ingest Suricata and Zeek telemetry, run signature,
behavioural, threat-intelligence and ML-assisted detection, correlate signals
into incidents mapped to MITRE ATT&CK, and support analyst-approved response.

> **Latest frontend: Phase 4B — authenticated SOC workspace, visual acceptance pending.**
> Responsive sidebar/topbar, protected `/overview` composed from real APIs,
> shared operational styling and preserved investigation workflows.
> [Phase 4B report](docs/reports/phase-4b-dashboard.md) ·
> [visual QA](docs/reports/phase-4b-visual-qa.md) ·
> [frontend architecture](docs/architecture/frontend.md).
>
> Historical Phase 2B description (accepted):
> Six explainable detectors turn persisted Suricata/Zeek observations into
> **signals**: hypotheses with evidence, thresholds and ATT&CK rationale.
> Signals are not incidents, nothing is blocked, and validation so far uses
> synthetic lab traffic only. See [ADR-005](docs/adr/ADR-005-behavioral-detection.md)
> and the [Phase 2B report](docs/reports/phase-2b-detection.md).
>
> **Phase 2A (authentication, authorization, sensor registry; accepted).** Every
> telemetry, detection, sensor and admin API requires a signed-in ADMIN or
> ANALYST (see [API security](docs/security/api-security.md) and the
> [Phase 2A report](docs/reports/phase-2a-security.md)).
>
> **Phase 1 (offline telemetry pipeline, accepted).**
> Explicitly selected PCAP files are analysed by the **real** Suricata 8.0.8 and
> Zeek 9.0.1 engines; their output is normalised, queued through Redis Streams,
> stored in PostgreSQL and shown read-only. There is **no live capture** and
> **no incident correlation** yet. See [What works today](#what-works-today),
> the [Phase 0 report](docs/reports/phase-0-foundation.md) and the
> [Phase 1 report](docs/reports/phase-1-telemetry.md).

## Architecture

```
apps/web          Next.js 16 (App Router, TS strict, Tailwind v4) — branded shell, TR/EN, live health
apps/api          FastAPI control-plane API — health, system info, audit persistence, read-only telemetry
apps/ingest       agnobet-ingest CLI — PCAP validation, lab fixture, Suricata/Zeek adapters, Redis Streams pipeline
apps/detector     agnobet-detect — behavioral detection worker (consumer group "detectors"), replay, lab scenario PCAP
sensors/          Versioned Suricata / Zeek configuration (offline analysis)
packages/schema   Versioned Pydantic v2 contracts + exported JSON Schema
packages/config   Shared TypeScript config
docker-compose.yml PostgreSQL 17 + Redis 8 (loopback only, password-protected)
docs/             Architecture, ADRs, design, security, roadmap, reports
```

Details: [system overview](docs/architecture/system-overview.md) ·
[event pipeline & data model](docs/architecture/event-pipeline.md) ·
[ADR-001](docs/adr/ADR-001-architecture.md) · [ADR-002](docs/adr/ADR-002-backend-stack.md) ·
[ADR-003](docs/adr/ADR-003-telemetry-pipeline.md) · [ADR-004](docs/adr/ADR-004-authentication-authorization.md) ·
[API security](docs/security/api-security.md) ·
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

# 2. Infrastructure (add `--env-file .env --env-file .env.local` if you use a
#    .env.local override, e.g. REDIS_PORT=6380 when 6379 is taken)
docker compose up -d --wait

# 3. Python deps + database schema
uv sync --all-packages
uv run alembic -c apps/api/alembic.ini upgrade head

# 4. First administrator (once; prompts for the password without echo)
uv run agnobet-admin bootstrap --username <name> --display-name "Your Name"

# 5. API  → http://127.0.0.1:8000  (Swagger UI at /docs in development only)
uv run agnobet-api

# 6. Web  → http://127.0.0.1:3000, sign in at /login   (second terminal)
pnpm install
pnpm dev
```

Stop infrastructure with `docker compose down` (add `-v` to delete local data).

## Offline PCAP analysis (Phase 1)

Engine images (built locally from pinned upstream digests; never `latest`):

```powershell
docker build -f deploy/production-example/Dockerfile.suricata -t agnobet-suricata:8.0.8-runtime .
docker build -f deploy/production-example/Dockerfile.zeek -t agnobet-zeek:9.0.1-runtime .
```

### v1.0 yerel PCAP kabulü

Windows'ta Linux x86-64 container modundaki Docker Desktop, Python 3.12 ve
`uv` ile depo kökünde çalıştırın:

```powershell
uv run --locked python -m scripts.v1_local_acceptance --prepare-images
```

Komut Python bağımlılıklarını kilitli sürümlerden kurar ve eksik imajları
sabit registry digest'leriyle çeker. Ayrı PostgreSQL 17.6 ve Redis 8.2.11
kaynaklarını otomatik açar, sentetik PCAP zincirini ve oturum gerektiren
Overview/Orbital API'lerini kontrol eder. Mevcut yerel uygulama veya
veritabanını başlatmanız gerekmez. Docker test kaynakları temizlendikten
sonra `data/v1-acceptance/<kimlik>.json` dosyasında sayaçlar, risk
bileşenleri, köken, replay, kuyruk ve Orbital kanıtları kalır.

- Yalnız motor ve kural kontrolü için komuta `--preflight` ekleyin.
- İmajlar hazırsa ağdan imaj çekmeden çalışmak için `--prepare-images`
  seçeneğini kaldırın.
- Varsayılan laboratuvar profili sabit digest ile Suricata 8.0.8 ve Zeek
  9.0.1 dağıtım imajlarını seçer. Phase 0'ın tam imajlarını karşılaştırmak
  için `--phase0-images` kullanın. Bu seçenekte iki yerel aday önceden
  denetlenmiş arşivden `docker load -i <arşiv>` ile yüklenir. Komut,
  beklenen kimlik ve binary sürümünü kontrol eder. Digest'ler
  [Faz 1A raporunda](docs/reports/V1_PHASE_1A_REPORT.md).
- `PASSED` kabul kontrollerinin geçtiğini, `REVIEW_REQUIRED` tutarlı
  zincirin referans sayaçlardan ayrıldığını, `FAILED` bir kontrolün
  geçmediğini gösterir. Farkta önce JSON'daki imajları, motor
  normalizasyonunu ve işçi sonuçlarını inceleyin.

Komutun sentetik sonuçları yalnız geçici profilde ve JSON kanıtında yer alır.
Kendi yerel çalışma alanınızdaki kayıtları Genel Bakış, Telemetri, Tespitler,
Olaylar ve Yörünge üzerinden inceleyin. Genel yerel kullanımda R9C güvenli
Redis başlangıç yolunu izleyin. Bu kabul profili çevrimdışı laboratuvar
kapsamındadır.

Phase 5C security acceptance remains **BLOCKED**: Zeek still reports 5 CRITICAL /
150 HIGH package findings. See the [remediation report](docs/reports/phase-5c-remediation.md).

```powershell
# 1. Deterministic synthetic lab PCAP (36 packets: DNS v4/v6, HTTP, TLS, SSH, ICMP)
uv run agnobet-ingest fixture            # -> data/fixtures/agnobet-lab-fixture.pcap

# 2. Analyse one explicitly selected file with both real engines and publish to Redis
uv run agnobet-ingest analyze data/fixtures/agnobet-lab-fixture.pcap --classification lab_fixture
#    use --classification authorized_capture only for real captures you are allowed to analyse

# 3. Persist from the stream into PostgreSQL (long-running; --until-idle exits when drained)
uv run agnobet-ingest consume --until-idle --name local-1

# 4. Inspect stream, consumer group, pending entries and dead-letter stream
uv run agnobet-ingest pending

# 5. Query the API (loopback only) or open http://127.0.0.1:3000/telemetry
curl.exe http://127.0.0.1:8000/api/v1/telemetry/health
curl.exe "http://127.0.0.1:8000/api/v1/telemetry/events?engine=suricata&kind=ids_alert"
```

Exit codes of `analyze`: `0` published, `2` input rejected, `3` engine/analysis
failure, `4` Redis unavailable. Every run keeps its verified input, genuine
engine output and a `manifest.json` under `data/runs/<run id>/` (git-ignored).
Generated lab traffic is always labelled **synthetic** (`lab_simulation`), even
though real engines analysed it.

Add `--reuse-existing` to `analyze` to reuse a published or persisted run
for the same PCAP and classification. The command returns `status: reused`
and the original run ID. Requests using this option are serialized per input.
Use the standard `analyze` command to rerun the engines with a new analysis ID.

## Behavioral detection (Phase 2B)

```powershell
# Run the detection worker next to the persister (separate consumer groups).
uv run agnobet-ingest consume --until-idle --name local-1   # persists; runs become "persisted"
uv run agnobet-detect run --until-idle                      # evaluates persisted runs, writes signals
uv run agnobet-detect status                                # group lag, checkpoint, dead letters

# Re-evaluate a persisted run (idempotent: existing signal ids are kept)
uv run agnobet-detect replay --run <run id> [--dry-run]

# Deterministic lab scenarios (scan, SSH burst, beacon, DNS tunnel, DGA, upload
# + negatives) through the REAL engines; results are synthetic (lab_simulation)
uv run agnobet-detect scenario --out data/fixtures/agnobet-detection-scenarios.pcap
uv run agnobet-ingest analyze data/fixtures/agnobet-detection-scenarios.pcap --classification lab_fixture
```

Thresholds live in the versioned `apps/detector/config/detectors.toml`
(bump `config_version` on change). Publisher back-pressure waits for the
slowest consumer group. If detection is intentionally disabled, remove its
group with `uv run agnobet-detect detach --confirm`, otherwise publishing
eventually stops (fail-loud, no silent loss). Benchmark:
`uv run python scripts/bench_detection.py`.

## Incident correlation (Phase 2C)

```powershell
# Correlate persisted signals into incidents (one worker; PostgreSQL only)
uv run agnobet-correlate run --until-idle
uv run agnobet-correlate status                       # pending signals, outcomes, incidents
uv run agnobet-correlate replay --run <run id> [--dry-run]   # idempotent re-evaluation

# Deterministic correlation lab scenario (3 positive chains + 6 negatives)
uv run agnobet-correlate scenario --out data/fixtures/agnobet-correlation-scenarios.pcap
uv run agnobet-ingest analyze data/fixtures/agnobet-correlation-scenarios.pcap --classification lab_fixture
uv run agnobet-ingest consume --until-idle --name local-1
uv run agnobet-detect run --until-idle
uv run agnobet-correlate run --until-idle
```

Rules, entity lists (e.g. NAT/proxy `shared_addresses`) and score weights live
in the versioned `apps/correlator/config/correlation.toml`. An incident is an
investigation case, never proof of compromise, and AğNöbet takes no
containment action. Design: [ADR-006](docs/adr/ADR-006-incident-correlation.md).
Benchmark: `uv run python scripts/bench_correlation.py`.

## Threat intelligence (Phase 3A)

```powershell
uv run agnobet-intel providers                       # registry, status, licensing (never keys)
uv run agnobet-intel refresh --provider abusech-feodo # real public feed (CC0)
uv run agnobet-intel refresh --provider cisa-kev      # CISA KEV vulnerability catalog (CC0)
uv run agnobet-intel match                            # match indicators against persisted telemetry
uv run agnobet-intel run                              # scheduler: queued (admin) + due refreshes, matching
uv run agnobet-intel status

# Lab verification with the synthetic providers (documentation addresses only)
$env:AGNOBET_INTEL_LAB_FIXTURE = "true"
uv run agnobet-intel refresh --provider lab-fixture; uv run agnobet-intel refresh --provider lab-fixture-b
uv run agnobet-intel match; uv run agnobet-correlate run --until-idle
```

ThreatFox and OTX are optional and need keys in `.env.local`
(`AGNOBET_INTEL_ABUSECH_AUTH_KEY`, `AGNOBET_INTEL_OTX_API_KEY`); without them
they stay `unconfigured` and are never contacted. The API never connects to
providers: an admin refresh from the UI is queued for the worker. A match is
reputation context, never proof. Design: [ADR-007](docs/adr/ADR-007-threat-intelligence.md);
licensing: [sources and licensing](docs/security/intel-sources-and-licensing.md).
Benchmark: `uv run python scripts/bench_intel.py`. Opt-in live provider tests:
`$env:AGNOBET_LIVE_TESTS = "1"; uv run pytest -m live`.

## Public landing page (Phase 4A)

`/` is the public, cinematic landing page (TR/EN): an original procedurally
rendered "network planet" hero, numbered editorial sections S.01–S.10
(platform, detection, evidence chain, intelligence, ML, real app previews,
trust, getting started with live local status, FAQ, closing CTA). It states
only implemented capabilities; ML is shown as experimental. Motion is CSS
scroll-driven (no WebGL/GSAP) and fully disabled under reduced motion.

```powershell
# Re-render the hero artwork (deterministic; writes apps/web/public/landing/*.webp)
uv run --with pillow python scripts/render_landing_assets.py
```

Design: [ADR-009](docs/adr/ADR-009-landing-design-system.md), reference
audit: [phase-4a-reference-audit](docs/design/phase-4a-reference-audit.md),
visual QA: [phase-4a-visual-qa](docs/reports/phase-4a-visual-qa.md).

## Machine learning research pipeline (Phase 3B)

```powershell
uv run agnobet-ml fetch                         # UNSW-NB15 from the publisher share (academic licence; ~600 MB, git-ignored data/ml/raw)
uv run agnobet-ml prepare bro; uv run agnobet-ml prepare csv   # contract features + capture-holdout split
uv run agnobet-ml parity                        # CSV vs publisher Bro logs (feature parity report)
uv run agnobet-ml train bro                     # LightGBM + calibration + thresholds + held-out report
uv run agnobet-ml reproduce bro flow-bro-2026.11.1   # retrain and compare SHA-256 (bit-identical)
uv run agnobet-ml register flow-bro-2026.11.1   # registry row: experimental/validated, never active
uv run agnobet-ml verify flow-bro-2026.11.1     # artifact checksums vs registry
uv run agnobet-ml infer flow-bro-2026.11.1      # bounded research/shadow inference over persisted Zeek conn flows
uv run agnobet-ml drift flow-bro-2026.11.1 --origin lab_simulation
uv run agnobet-ml anomaly                       # per-host hourly robust-z baselines
uv run agnobet-ml status
```

Research/shadow only: no model is active, ML never creates signals,
incidents or blocks, and the scores come from a 2015 testbed dataset
(held-out PR-AUC 0.774 for the Zeek-field model, below its own gate).
`/ml` in the web app shows the registry, metrics, calibration, SHAP
explanations, inferences, host baselines and drift. Design:
[ADR-008](docs/adr/ADR-008-machine-learning.md); data:
[dataset catalog](docs/ml/dataset-catalog.md),
[feature contract](docs/ml/feature-contract.md),
[evaluation protocol](docs/ml/evaluation-protocol.md),
[model card](docs/ml/model-card.md).

## Tests and quality gates

```powershell
# Python (integration tests need step 2 + 3 above)
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest                        # set AGNOBET_SKIP_INTEGRATION=1 to skip DB/Redis tests
uv run pytest -m "not engines"       # skip the tests that run real Suricata/Zeek containers
uv run pytest apps/detector/tests    # detectors, engine, worker reliability, scenario PCAP
uv run pytest -m engines             # only the real-engine end-to-end tests
uv run pytest apps/ingest/tests      # ingestion package only

# Web
pnpm typecheck
pnpm lint
pnpm test                            # Vitest + React Testing Library
pnpm build
pnpm exec playwright install chromium   # once (or use an installed browser: $env:PW_CHANNEL='msedge')
pnpm e2e                             # requires explicit AGNOBET_E2E_* resources (below)
                                     # starts fresh API + `next start`; needs a prior `pnpm build`
                                     # 4 workers locally (PW_WORKERS=n to change; every sign-in is an Argon2id hash)

# Everything in order
pwsh -File scripts/check.ps1
```

### Isolated browser-test database (required)

Integration tests and Playwright create rows: test runs, temporary accounts
(`e2e-*`), sensors and append-only audit events. Everything they create is
removed again, except append-only audit/incident records and deactivated
note authors. UI-created accounts and sensors are cleaned by their exact
creator IDs; sensors with evidence remain traceable. Browser tests refuse
the configured development database and Redis index, require an explicitly
named `*_test` database and a nonzero Redis index, and never reuse an existing
API or web server. Stop local servers on ports 8000/3000 before running them.
Process environment variables take precedence over `.env` / `.env.local`.

```powershell
docker compose exec postgres createdb -U <POSTGRES_USER> agnobet_test   # once
$env:AGNOBET_DATABASE_URL = 'postgresql+asyncpg://<user>:<password>@127.0.0.1:5432/agnobet_test'
$env:AGNOBET_REDIS_URL    = 'redis://:<password>@127.0.0.1:<REDIS_PORT>/1'
$env:AGNOBET_E2E_DATABASE_URL = $env:AGNOBET_DATABASE_URL
$env:AGNOBET_E2E_REDIS_URL = $env:AGNOBET_REDIS_URL
uv run alembic -c apps/api/alembic.ini upgrade head
uv run pytest
# Playwright needs telemetry in the test DB (run outputs go to a git-ignored folder):
$env:AGNOBET_DATA_DIR = "$PWD/data/e2e-test"
uv run agnobet-ingest analyze data/fixtures/agnobet-lab-fixture.pcap --classification lab_fixture
uv run agnobet-ingest consume --until-idle --name e2e-1
pnpm e2e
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
| `AGNOBET_SESSION_IDLE_MINUTES` / `AGNOBET_SESSION_ABSOLUTE_HOURS` | Session lifetime (defaults 30 min sliding / 12 h absolute) |
| `AGNOBET_SESSION_COOKIE_SECURE` | Keep `true` (works on http://127.0.0.1 in Chromium); production refuses `false` |
| `AGNOBET_LOGIN_MAX_FAILURES_PER_ACCOUNT` / `_PER_CLIENT` / `AGNOBET_LOGIN_FAILURE_WINDOW_SECONDS` | Login throttling (5 / 20 per 15 min) |
| `AGNOBET_FORWARDED_ALLOW_IPS` | Peers whose `X-Forwarded-For` is trusted (default `127.0.0.1`, the Next.js BFF) |
| `AGNOBET_API_INTERNAL_URL` | Where Next.js forwards `/api/*` and `/health/*` (server-side, default `http://127.0.0.1:8000`) |
| `.env.local` | Optional git-ignored overrides of `.env`, read by the API, ingest CLI and Next.js |
| `AGNOBET_ALLOWED_HOSTS` | Accepted `Host` headers (default `127.0.0.1,localhost`); wildcards rejected |
| `AGNOBET_TELEMETRY_ACCESS` | `local_only` (default: loopback clients only) \| `disabled` (503). Production requires `disabled` until auth exists |
| `AGNOBET_MAX_PCAP_BYTES`, `AGNOBET_ANALYSIS_TIMEOUT_SECONDS`, `AGNOBET_ENGINE_MEMORY`, `AGNOBET_ENGINE_CPUS` | Ingestion limits (`apps/ingest/src/agnobet_ingest/config.py`) |
| `AGNOBET_DATA_DIR` | Run artefacts directory (default `./data`) |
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
* **Phase 1:** offline PCAP/PCAPNG validation; deterministic synthetic lab fixture;
  real Suricata 8.0.8 and Zeek 9.0.1 runs in isolated containers (`--network none`,
  read-only, no capabilities, non-root); normalisation into `NetworkEvent` schema
  1.1 with an exact source pointer (log file, line, SHA-256); Redis Streams with
  ack-after-commit, pending recovery, retry limit, dead-letter queue and
  back-pressure; idempotent PostgreSQL storage; six read-only telemetry endpoints
  (loopback only); TR/EN telemetry page labelling lab data as
  "Laboratuvar / PCAP Kaydı".

* **Phase 2A:** sign-in (`/login`) with Argon2id-hashed local accounts and
  server-side sessions (HttpOnly `__Host-` cookie, CSRF protection, login
  throttling); ADMIN / ANALYST roles enforced by the API on every non-public
  route; user administration, password reset and session revocation; a
  persisted sensor registry whose status is derived from real evidence; a
  security audit history; `agnobet-admin` bootstrap/recovery CLI; nonce-based
  CSP on the web app.

* **Phase 2B:** behavioral detection (`agnobet-detect`): port scanning, SSH
  brute force (Zeek-inferred failures, else a suspected burst), C2-like
  beaconing, DNS tunneling indicators, DGA-like DNS and unusual outbound
  transfers. Signals carry evaluated conditions, thresholds, bilingual
  explanations, heuristic confidence, ATT&CK mappings (or a reason for none)
  and pointers to the evidence observations. `/detections` page (TR/EN) with
  summary, filters, detail and detector catalog; lab signals are labelled.

* **Phase 2C:** incident correlation (`agnobet-correlate`): six versioned
  rules over explicit entity relations (scan target, internal host identity,
  target-becomes-source, DNS answer link, repeated entity); NAT/shared-address
  refusal; lab/real and per-capture isolation; replay-safe deduplication;
  explainable 0–100 heuristic risk score with overlap-aware independence;
  lifecycle `new → triaged → investigating → resolved → closed` with analyst
  dispositions, assignment, severity override, append-only notes and history,
  optimistic concurrency; `/incidents` list and case pages (TR/EN) with risk
  breakdown, timeline (event / processing / analyst time) and evidence chain.

* **Phase 3A:** threat intelligence (`agnobet-intel`): abuse.ch Feodo Tracker
  and CISA KEV fetched live (KEV as a vulnerability catalog only), optional
  ThreatFox and OTX adapters, hardened fetching (allowlist, private-address
  refusal, no redirects, size caps, retries, conditional requests),
  normalized indicators with per-source provenance, expiry and revocation,
  set-based matching of IPs, CIDRs, DNS names, HTTP hosts/URLs and TLS SNI,
  conservative intel signals, flow-aware correlation without score
  inflation, admin-queued refreshes, `/intelligence` page (TR/EN), and an
  accurate capability registry in `/api/v1/system/info`.

* **Phase 3B:** machine-learning research pipeline (`agnobet-ml`):
  UNSW-NB15 acquisition with checksums, Zeek-`conn` feature contract with
  measured parity, capture-holdout split, LightGBM with calibration,
  thresholds, baselines and bit-reproducible training, SHA-256-verified model
  registry with gated, audited admin activation (no model passes the gates),
  bounded shadow inference with abstention and TreeSHAP explanations,
  per-host robust-z baselines, PSI drift, `/api/v1/ml/*` and `/ml` (TR/EN).

* **Phase 4A:** public landing page and landing design system (original
  procedural hero, CSS scroll-driven motion, session-aware entry point,
  real application previews, TR/EN, reduced-motion support).

* **Phase 4B:** authenticated SOC sidebar/topbar, real-API `/overview`, shared operational design system, responsive records, modal isolation and copyable telemetry identifiers. See [ADR-010](docs/adr/ADR-010-soc-design-system.md). Visual acceptance pending.

Phase 4C adds the protected `/orbital` workspace: evidence-backed abstract 3D
topology, incident scope, illustrative globe and static/semantic alternatives.
Geography is unavailable; endpoints are never placed on the globe. See
[ADR-011](docs/adr/ADR-011-orbital-visualization.md) and the
[Phase 4C report](docs/reports/phase-4c-orbital.md). Visual acceptance pending.

## Planned (not implemented)

SSO/MFA, sensor enrollment (machine auth), live capture and log shipping,
JA3/JA4 and file-hash matching (no telemetry field yet), ML anomaly signals (3B is research/shadow only), runtime ML evaluation on labelled in-domain traffic, response/containment actions,
automatic incident merging, geographic enrichment, ClickHouse.

## Security limitations

* Detection signals are heuristic hypotheses, validated on synthetic lab
  traffic only; expect false positives and false negatives (ADR-005 §7).
* Incidents are correlated hypotheses with a heuristic (uncalibrated) risk
  score; validated on synthetic lab traffic only (ADR-006 §11). Nothing is
  blocked or contained.

* Authentication exists (Phase 2A) but is local-account only: no SSO/MFA yet,
  no TLS. Keep everything on loopback; production configuration refuses to
  start with telemetry enabled or without Secure cookies.
* Analysed captures and engine logs are stored unencrypted under `data/runs/`.
* Engines are launched through the Docker daemon (root-equivalent on the host, R-14).
* No TLS or edge rate limiting yet. Nonce CSP and login throttling are implemented. Local development only.
* The API connects to PostgreSQL as the schema owner; least-privilege runtime role pending (R-10).
* Full list: [docs/security/threat-model.md](docs/security/threat-model.md).

## License

Not yet decided. All rights reserved until a license is added.
