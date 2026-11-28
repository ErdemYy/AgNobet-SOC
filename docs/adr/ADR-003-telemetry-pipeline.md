# ADR-003: Offline telemetry pipeline (Suricata + Zeek → Redis Streams → PostgreSQL)

* Status: Proposed (Phase 1) — becomes Accepted with Phase 1 acceptance
* Date: 2026-11-14
* Supersedes: the "Stream names … decided in Phase 2" note in `docs/architecture/event-pipeline.md`

## Context

Phase 1 must prove that genuine IDS/NSM engine output can be turned into
AğNöbet `NetworkEvent` observations with traceable provenance, moved through a
recoverable queue and stored durably — **without** live capture, host
sniffing or any network access by the engines, and without authentication
existing yet (threat model R-01).

## Decision

### 1. Offline PCAP analysis only

An operator explicitly selects one PCAP/PCAPNG file and a classification:

| Classification | Provenance origin | `is_synthetic` |
|---|---|---|
| `lab_fixture` (generated lab traffic) | `lab_simulation` | **true** |
| `authorized_capture` (real capture the operator may analyse) | `pcap_replay` | false |

Real engines processing synthetic traffic do **not** make it production data:
the origin follows the *traffic source*, not the engine. The database enforces
`is_synthetic = (origin = 'lab_simulation')` (`ck_obs_synthetic`).

### 2. Engines run in locked-down, pinned containers

| Engine | Image (pinned tag) | Digest | Runs as |
|---|---|---|---|
| Suricata 8.0.8 | `jasonish/suricata:8.0.8` | `sha256:d5a3a178…bda2c3` | uid/gid **998** (image's own unprivileged `suricata` user) |
| Zeek 9.0.1 | `zeek/zeek:9.0.1` | `sha256:524cb0ce…249dd0` | uid/gid **65534** (`nobody`) |

2026-11-19 packaging amendment: this table identifies the upstream binary sources.
The runtime defaults are now locally built `agnobet-suricata:8.0.8-runtime` and
`agnobet-zeek:9.0.1-runtime`; see ADR-014 and the Phase 5C remediation report.
Parser versions, users, mounts and offline isolation remain the same. Zeek's
HIGH/CRITICAL gate still fails; the packaging change is not security acceptance.

Every run: `--network none`, `--read-only` root FS, `--cap-drop ALL`,
`--security-opt no-new-privileges`, `--pids-limit 256`, memory/CPU limits, a
64 MiB `noexec` tmpfs, a hard wall-clock timeout (container killed on expiry),
argv-only invocation (no shell), and exactly three bind mounts: run input
(read-only), versioned sensor config (read-only), engine output dir.

**Minimal justified exception:** `jasonish/suricata` ships `/etc/suricata/*`
as mode `0600` owned by uid 998, so `nobody` cannot read the stock config
(`conf-yaml-loader: … Permission denied`, observed 2026-11-14). Suricata
therefore runs as uid 998 — still non-root, with every capability dropped.
No other isolation flag was relaxed.

Input is validated structurally (magic, headers, record/block boundaries,
size limit, no symlinks, regular file) before any engine sees it, copied into
the run directory and re-hashed; engines only ever see `/input/capture.pcap`.

### 3. Normalisation rules

Fields are copied, never invented; missing/invalid required fields reject the
record with a stable code. Each event carries a schema-1.1 `SourceRecord`
(engine, version, log file, line, SHA-256 of the raw line, PCAP SHA-256,
ruleset). Event ids are UUIDv5(run, engine, log file, record hash) →
deterministic and idempotent. Packet payloads are never copied.

### 4. Transport: Redis Streams

| Item | Value |
|---|---|
| Stream | `agnobet:network-events:v1` (MAXLEN ~100 000) |
| Dead-letter stream | `agnobet:network-events:dlq:v1` (MAXLEN ~10 000) |
| Consumer group | `persisters` |
| Message fields | `schema_version`, `event_id`, `run_id`, `payload` (NetworkEvent JSON) |
| Semantics | **at-least-once**; XACK only after the PostgreSQL commit (or dead-letter) |
| Back-pressure | publisher waits while group lag ≥ 50 000, fails after 60 s |
| Retry budget | `max_deliveries` = 5, then dead-letter (`max_deliveries_exceeded`) |
| Recovery | own PEL retried each loop; entries idle > 30 s reclaimed from crashed consumers (XPENDING + XCLAIM) |

Two refinements were made while verifying Phase 1:

* During a transient DB/Redis outage the consumer re-reads its own pending
  entries with XRANGE instead of XCLAIM, so an outage does **not** consume the
  delivery budget (otherwise valid events would be dead-lettered after the
  outage). XCLAIM still counts redeliveries after a restart, so a message that
  keeps crashing the consumer still reaches the limit.
* Redis ≥ 7 silently drops PEL entries whose data was trimmed/deleted during
  XCLAIM; the consumer detects these and records them as `entry_missing`.

### 5. Storage: PostgreSQL (migration `0002`)

`analysis_runs` (one row per run; status `running → published → persisted` or
`failed`), `network_observations` (PK = deterministic event id, `ON CONFLICT
DO NOTHING`, unique `(run_id, engine, log_file, record_sha256)`, CHECK
constraints on engine/transport/ports/hash/synthetic flag), and
`ingestion_failures` (sanitised dead-letter records). `audit_events` and its
append-only trigger (0001) are untouched. Raw engine logs stay in the run
directory (`data/runs/<run>/`, git-ignored); the DB stores the pointer.

### 6. Read-only API, no authentication yet

Six GET routes under `/api/v1/telemetry` (`events`, `events/{id}`, `runs`,
`runs/{id}`, `summary`, `health`). Because R-01 (authentication) is still open:

* `AGNOBET_TELEMETRY_ACCESS=local_only` (default): only loopback clients (by
  socket peer address — forwarded headers are ignored) are served; others get
  `403 local_access_only`.
* A Host allow-list (`AGNOBET_ALLOWED_HOSTS`, default `127.0.0.1,localhost`,
  wildcards rejected) blocks DNS-rebinding.
* Production configuration **refuses to start** unless telemetry is
  `disabled` (fail-closed).

## Alternatives considered

* **Live capture / host-network engines** — rejected for Phase 1 (requires
  `NET_ADMIN`/`NET_RAW`, host networking and capture authorisation).
* **HTTP ingest endpoint for shippers** — deferred: it needs sensor
  authentication (R-01/R-02) first.
* **Kafka / NATS** — heavier operationally; Redis is already a dependency and
  Streams give consumer groups, PEL and XCLAIM recovery.
* **ClickHouse for raw events** — still open (Phase 2), volumes here are tiny.

## Consequences

* Telemetry is analysable and traceable end-to-end today, on one machine.
* Deviation from the original roadmap: sensor registration and ingest
  authentication planned for Phase 1 are **not** delivered; the telemetry API
  ships without auth, guarded only by loopback/Host restrictions. This must be
  explicitly accepted with Phase 1, and authentication must precede any
  non-loopback deployment.
* Engine image updates require re-verifying the counts in
  `apps/ingest/tests/test_ingest_real_engines.py` and the golden files.
