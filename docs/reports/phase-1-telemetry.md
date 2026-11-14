# Phase 1 report — Offline Suricata/Zeek telemetry pipeline

* Date: 2026-11-14
* Baseline: Phase 0 commit `2a8599f`
* Decision record: [ADR-003](../adr/ADR-003-telemetry-pipeline.md)
* Status: **ready for acceptance review**. One explicit decision is needed: the R-01 deviation in §9.

Everything below was executed on this machine. Counts come from real runs, not from expectations.

## 1. Scope delivered

| Area | Delivered |
|---|---|
| Contracts | Schema **1.1**: `NetworkEvent.source` (`SourceRecord`), `ssh` kind. 1.0 payloads stay valid. `is_synthetic` round-trip fixed. |
| Input | PCAP/PCAPNG structural validation; a deterministic synthetic lab fixture. |
| Engines | Real **Suricata 8.0.8** and **Zeek 9.0.1** in locked-down containers. |
| Normalisation | EVE and Zeek JSON → `NetworkEvent` 1.1, with deterministic ids and an exact source pointer. |
| Transport | Redis Streams, ack-after-commit, pending recovery, reclaim, retry limit, DLQ, back-pressure. |
| Storage | Migration `0002`: `analysis_runs`, `network_observations`, `ingestion_failures`. The audit table is untouched. |
| API | Six read-only, loopback-only telemetry routes. Host allow-list. Production fails closed. |
| Web | `/telemetry` page in TR/EN, with the 5 states, filters, a detail drawer and provenance badges. |
| CLI | `agnobet-ingest fixture | analyze | consume | pending` |

## 2. Engines (real execution)

| | Suricata | Zeek |
|---|---|---|
| Image | `jasonish/suricata:8.0.8` | `zeek/zeek:9.0.1` |
| Digest | `sha256:d5a3a1785299ab40918d465e54fedf8e3afeeedba76bb64b0cc74dbc20bda2c3` | `sha256:524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0` |
| Reported version | `This is Suricata version 8.0.8 RELEASE` | `zeek version 9.0.1` |
| User | 998:998 (the image's own non-root user; see ADR-003) | 65534:65534 |
| Exit code on the fixture | 0 | 0 |
| Run time on the fixture | 0.66 s | 1.34 s |

Both engines run with `--network none --read-only --cap-drop ALL --security-opt no-new-privileges --pids-limit 256`, memory and CPU limits, and a timeout.

**Issue found:** Suricata first exited with code 1: `conf-yaml-loader: failed to open file: /etc/suricata/suricata.yaml: Permission denied`. The image ships its config as mode 0600, owned by uid 998.

**Fix:** Suricata now runs as uid 998. No isolation flag was weakened.

## 3. Fixture

`uv run agnobet-ingest fixture` writes a 3 136-byte classic pcap with 36 packets. It is generated from constants, so it is byte-identical on every run.

* SHA-256: `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c`
* Traffic: DNS A over IPv4/UDP, HTTP GET `/agnobet-fixture-canary`, TLS 1.2 ClientHello and ServerHello with SNI, an SSH banner exchange, DNS AAAA over IPv6/UDP, and an ICMP echo.
* Addresses are RFC 1918 or ULA. Names use `.test`.
* Classification is `lab_fixture`, so the origin is `lab_simulation` and `is_synthetic=true`.

## 4. Genuine engine output and normalisation (run `596049a4-2fd3-4173-b3c3-377437254190`)

### Suricata (`eve.json`)

| Measure | Value |
|---|---|
| Records in `eve.json` | 13 |
| `flow` | 6 |
| `dns` | 4 |
| `http` | 1 |
| `ssh` | 1 |
| `alert` | 1 |
| Normalised | 13 |
| Rejected | 0 |

### Zeek

| Measure | Value |
|---|---|
| Lines | 13 |
| `conn.log` | 6 |
| `dns.log` | 2 |
| `http.log` | 1 |
| `ssl.log` | 1 |
| `ssh.log` | 1 |
| `files.log` | 1 (skipped) |
| `packet_filter.log` | 1 (skipped) |
| Normalised | 11 |
| Rejected | 0 |

### Totals

| Measure | Value |
|---|---|
| Events normalised and published | **24** |
| Events persisted | **24** |
| Duplicates | 0 |
| Dead-lettered | 0 |

### Observed behaviour

* **sid 9000001 really fires.** The alert is `AGNOBET FIXTURE canary URI (harmless local test rule)` on `10.20.0.10:41000 → 10.20.0.80:80`, `http.url=/agnobet-fixture-canary`. No alert was inserted by hand.
* **Suricata emitted no `tls` record.** The fixture has only ClientHello and ServerHello: no certificate and no handshake completion. Suricata's flow record still classifies the flow as `app_proto=tls`, and Zeek's `ssl.log` records it (SNI `tls.agnobet.test`, `established=false`). The output was not faked or padded.
* **Flows correlate across engines.** All 6 Suricata flows and 6 Zeek `conn` records share the same 6 community-ids.

## 5. Traceability record (IDS alert)

| Hop | Identifier / value |
|---|---|
| PCAP | sha256 `4ee8ebdd…6cf88c`. Recomputed from `runs/…/input/capture.pcap`; matches the manifest and the API. |
| Engine JSON | `runs/596049a42fd34173b3c3377437254190/suricata/eve.json` line 3. `flow_id` 240521558116335. Line sha256 `96d54ed0…6938474a` (recomputed). |
| Normalised event | id `38ebadd8-4d31-5037-9041-5ed5f0c38618`, kind `ids_alert`, schema `1.1`, origin `lab_simulation`, synthetic `true` |
| Redis message | `1794668735879-2`. Payload event id and `record_sha256` are identical to the above. |
| PostgreSQL | `network_observations` row with the same id, `eve.json:3`, the same `record_sha256`, `is_synthetic=true` |
| API | `GET /api/v1/telemetry/events/38ebadd8-…` returns the same `record_sha256`, `pcap_sha256` and `run_id`. |

The same chain was checked for a Zeek `tls` event (`ssl.log`), with a consistent result. `test_fixture_through_real_engines` automates this check for every row: it recomputes each row's line hash from the engine log.

## 6. Pipeline reliability (real Redis 8.2 and PostgreSQL 17.6)

Verified by `apps/ingest/tests/test_ingest_streams_integration.py`:

* **Publish:** the envelope carries the event plus validated JSON only.
* **Acknowledgement:** messages are acknowledged only after commit.
* **Idempotency:** a double publish stores 24 rows, and the second pass reports 24 duplicates.
* **DB outage:**
  * 6 backoff cycles: nothing acknowledged, nothing dead-lettered.
  * After recovery, the same consumer name persists all 24.
* **Crashed consumer:** its 24 pending entries are reclaimed by another consumer and persisted.
* **Retry limit:** after `max_deliveries` the entry goes to the DLQ (`max_deliveries_exceeded`), with an `ingestion_failures` row.
* **Invalid messages:** unsupported version, missing payload, bad JSON, contract violation and envelope mismatch are all dead-lettered with stable codes.
* **FK poison message:** only that message is dead-lettered. The other 24 are stored.
* **Trimmed pending entry:** recorded as `entry_missing` and not left stuck.
* **Back-pressure:** the publisher stops at the lag limit and raises `BackpressureTimeout`.
* **Redis outage:**
  * Publish raises.
  * The consumer backs off (0.01 → 0.02 → 0.04 s) instead of crashing.

**Defects found and fixed during verification:**

1. The consumer re-claimed its own pending entries with XCLAIM on every loop. That burned the delivery budget during a DB outage, so valid events would have been dead-lettered when the DB came back. It now uses XRANGE while backing off. The regression test above covers this.
2. Redis ≥ 7 silently drops deleted entries from the PEL during XCLAIM. The consumer now detects and records them.
3. `consume` crashed when Redis was down at startup. `ensure_group` now runs inside the retry loop.
4. A 5000-event batch would exceed PostgreSQL's 32 767 bind-parameter limit. Inserts are now chunked at 1000 rows (tested with 2 730 rows).
5. Strict typing gaps in redis-py replies were fixed with typed normalisers, not with ignores.
6. The `pending` CLI printed Python byte reprs (`b'persisters'`). It now decodes them.

## 7. Tests (executed)

| Suite | Result |
|---|---|
| Ruff format / lint | 54 files formatted, all checks passed |
| mypy `--strict` | 0 issues in 40 files |
| pytest (overall) | **215 passed, 1 skipped**, 55–97 s |
| — schema | 45 |
| — API | 58: config 15, http 9, integration 4, telemetry access 30 |
| — ingest | 113: pcap 23 (1 skipped), engines 16, normalize 26, streams 15, persistence 14, API 16, real engines 3 |
| pytest by marker | 52 `integration`, 3 `engines` (real containers) |
| TypeScript `tsc --noEmit` | clean |
| ESLint `--max-warnings=0` | clean |
| Vitest | **79 / 79**. Phase 0 had 20; 59 are new telemetry tests. |
| `next build` | success; `/telemetry` is dynamic |
| Playwright | **18 / 18**: 7 smoke and 11 telemetry, against the real API and DB |
| Docker Compose | `config --quiet` OK; `up --wait` healthy |
| Alembic | upgrade head OK. Round-trip head → 0001 → head in a scratch DB OK, and the audit trigger survives. |
| Phase 0 regression | every Phase 0 test still passes; three were updated for the Phase 1 changes (see below) |

### Notes on the counts

* **Skipped test:** symlink rejection is skipped because Windows does not allow unprivileged symlink creation. The code path is still covered on Linux.
* **Browser:** Playwright ran with `PW_CHANNEL=msedge` (system Edge 1.65 channel). The bundled Chromium is not installed on this host.
* **Updated Phase 0 tests:**
  * The schema version expectation is now 1.1.
  * The OpenAPI path inventory now includes the 6 GET telemetry routes.
  * Test clients now use the allow-listed `127.0.0.1` instead of `testserver`, with no widening of the allow-list.

### Frontend bug found during review

At 375 px the fixed site header covered the event-detail drawer's close button. The drawer's z-index was trapped inside an ancestor stacking context. It is fixed by rendering the drawer through a portal, and an e2e test now checks that the close button is the topmost element at every viewport.

## 8. Performance (this workstation, Docker Desktop / WSL2)

| Measurement | Result |
|---|---|
| `analyze` on the fixture, end to end | 2.0 s (engines in parallel 1.42 s; publish 0.03 s) |
| Real-engine pytest end to end (fixture → DB) | 4.1 s |
| Normalising the 26 golden lines | 20 ms |
| Publishing 10 000 events | 1.99 s (≈ 5 000 events/s) |
| Consume and persist 10 000 events (one consumer, batch 200) | 25.3 s (≈ 395 events/s), 0 DLQ |

Persistence throughput is adequate for offline PCAP analysis but not tuned. A likely contributor is `mark_runs_persisted`, which runs `count(*)` per run on every batch. This has not been profiled. It is a Phase 2 item, together with multiple consumers.

## 9. Security review

* Engines: no network, read-only FS, all capabilities dropped, no-new-privileges, non-root, resource limits, a hard timeout, argv only, 3 fixed mounts, pinned images.
* Inputs:
  * PCAPs are validated before use.
  * Engines see the fixed name `capture.pcap`.
  * Shell metacharacters in file names are inert (tested).
* No packet payloads reach events, the stream, the DB or the API (EVE `payload: no`; attribute filter tested).
* API:
  * GET only.
  * Loopback peers only, by socket address; `X-Forwarded-For` is ignored.
  * The Host allow-list rejects `testserver`, `evil.example`, `127.0.0.1.evil.example`, `[::1]` and LAN IPs. `X-Forwarded-Host` and `Forwarded` do not bypass it.
  * Production refuses to start unless telemetry is `disabled`.
  * Query values are never echoed back.
* The DB constraint `is_synthetic = (origin = 'lab_simulation')` means lab data cannot be stored as real data.
* Secret scan of the diff: no credentials, keys or `.env` content. `.env` stays git-ignored. Run artefacts live under the git-ignored `/data/`. The previous `data/` rule was unanchored and would have ignored test data, so it is now `/data/`.
* **Deviation needing explicit acceptance (R-01):** the Phase 0 threat model said that no data endpoint may ship before authentication. Phase 1 ships read-only telemetry endpoints without authentication. They are mitigated by loopback-only access, the Host allow-list and the production fail-closed rule. Sensor registration and ingest authentication, originally planned for Phase 1, have moved to Phase 2 (roadmap updated).
* New risks are recorded in the threat model:
  * R-12: captures stored on disk.
  * R-13: engine parser exploitation.
  * R-14: control of the Docker daemon.

## 10. Database readiness timeout (Phase 0 observation)

The timeout was not reproduced.

| Scenario | Result |
|---|---|
| Cold first probe | 106 ms |
| Warm probe | 45 ms |
| 5 concurrent | p95 139 ms |
| 10 concurrent | p95 204 ms |
| 20 concurrent | p95 294 ms |
| 40 concurrent | p95 547 ms |
| 80 concurrent | p95 902 ms, max 952 ms, 0 failures |
| 420 probes while real Suricata and Zeek ran | p95 451 ms, max 562 ms, 0 failures |
| Full Playwright suite, two full runs, twice | no readiness failure |

Latency grows roughly linearly with concurrency, because the pool (5 + 5 overflow connections) queues requests. The 2 s `dependency_timeout_seconds` budget is first at risk at roughly 150+ simultaneous probes, or on a cold Docker/WSL start.

**Conclusion:** there is no evidence of a defect, so neither the timeout nor the pool size was changed. The most plausible cause of the Phase 0 event is a cold start of the Docker Desktop/WSL network path during the first parallel probes. Keep watching it.

## 11. Graphify

* Command: `graphify update .` (0.9.90).
* Result: 1 170 nodes, 3 000 edges, 53 communities.
* `graph.json` remains git-ignored, as decided in Phase 0.

Static paths the graph confirms:

* `StreamConsumer → _persist → insert_observations → NetworkObservation`
* `normalize_suricata → _normalize_file → _build → NetworkEvent`
* `telemetry.py → telemetry_models.py`
* `apps/ingest` imports `agnobet_api.config` and `telemetry_models`. The API never imports ingest.

Runtime relationships the graph cannot see (documented in system-overview):

* `engines.py` → `docker run` → Suricata/Zeek → files in `data/runs`
* `publish_events` → Redis stream `agnobet:network-events:v1` → `StreamConsumer` (no Python call edge)
* `apps/web/src/lib/telemetry.ts` → HTTP → `apps/api/.../telemetry.py`

## 12. Reproduce

```powershell
docker compose up -d --wait
uv sync --all-packages
uv run alembic -c apps/api/alembic.ini upgrade head
uv run agnobet-ingest fixture
uv run agnobet-ingest analyze data/fixtures/agnobet-lab-fixture.pcap --classification lab_fixture
uv run agnobet-ingest consume --until-idle --name local-1
uv run agnobet-api                       # then GET http://127.0.0.1:8000/api/v1/telemetry/summary
uv run pytest -m engines                 # real-engine end-to-end only
pwsh -File scripts/check.ps1             # all gates (set PW_CHANNEL=msedge if bundled Chromium is absent)
```

**Local note:** on this workstation port 6379 is taken by an unrelated container. Verification therefore ran AğNöbet Redis on 6380 using session environment overrides (`REDIS_PORT`, `AGNOBET_REDIS_URL`). `.env` was not modified.

## 13. Known limitations

* Offline PCAP only: no live capture, no shipper, no sensor registration or authentication.
* Single consumer. Throughput has not been tuned (§8). No retention policy for streams, DB rows or run directories.
* The fixture is tiny and synthetic. It proves the pipeline works, not detection quality. The one alert is a harmless test rule, not a detection.
* Suricata produced no TLS record for the incomplete handshake (§4).
* Browsers verified: Edge (Chromium engine) only. Firefox, WebKit and real mobile devices were not tested.
