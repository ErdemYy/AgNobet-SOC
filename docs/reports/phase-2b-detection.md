# Phase 2B report — Behavioral detection engine and explainable signals

* Date: 2026-11-15
* Baseline: Phase 2A commit `e5df60a` (accepted)
* Design: [ADR-005](../adr/ADR-005-behavioral-detection.md) ·
  pipeline: [event pipeline](../architecture/event-pipeline.md) ·
  risks: [threat model](../security/threat-model.md)
* Status: delivered, **awaiting acceptance**

Every number below comes from commands executed in this phase.

> **Validation scope.** All detections shown here come from **synthetic**
> laboratory traffic: unit fixtures and a deterministic scenario PCAP analyzed
> by the real engines. They show that the pipeline and the rules behave as
> specified. They do **not** demonstrate real-world detection efficacy.

## 1. Delivered

* `apps/detector` (`agnobet-detect run | replay | status | scenario | detach`):
  six detectors, event-time windows, cross-engine dedup, a detection consumer
  group with checkpoint-then-ack, replay from PostgreSQL, and the lab scenario
  PCAP.
* Contract `DetectionSignal` schema 1.2 (`context`): window, entity,
  conditions, metrics, bilingual title/explanation, ATT&CK with bilingual
  rationale or an explanatory note, evidence count, `confidence_basis =
  heuristic`. Observations stay 1.1.
* Migration `0004`: `detection_signals`, `detection_checkpoints`,
  `detection_late_observations`, `detectors` (additive; up/down/up verified).
* API `GET /api/v1/detections/{signals, signals/{id}, summary, detectors}`
  (read-only; telemetry gates; sensor-visibility scope; config admin-only).
* Web `/detections` (TR/EN): summary, filters, signal table, explainable
  detail, detector catalog, every UI state, lab labelling. Navigation for both
  roles.
* Ingest change: publisher back-pressure waits for the slowest consumer group
  (`max_group_lag`).
* `apps/web/AGENTS.md` (generated and re-added by Next.js 16 `next dev`) is
  now git-ignored with its origin documented. The file itself is kept.

## 2. Detectors (config `2026.11.1`)

Thresholds, formulas and limitations are in ADR-005 §6–7. Engine-derived
results from the scenario PCAP (real Suricata 8.0.8 + Zeek 9.0.1, 837
observations, run `ed147e2d…`, synthetic):

| Scenario | Signal (rule) | Severity / conf. | ATT&CK | Evidence (real test output) |
|---|---|---|---|---|
| 40-port SYN scan of 10.30.0.80 | `port_scan.vertical` | medium / 0.756 | T1046 | "40 distinct ports … 39 rejected or unanswered = 98 %. Thresholds: 25 ports and 60 % failed"; 80 observations (both engines, 40 attempts) |
| SYN to 30 hosts on 445 | `port_scan.horizontal` | medium / 0.762 | T1046 | 30 hosts, 100 % unanswered; 60 observations |
| 25 SSH banner-only sessions | `ssh_bruteforce.connection_burst` | low / 0.267 | none, with note | "outcome observable for only 0 of them, so failed logins are NOT confirmed" |
| 12 HTTP check-ins every ~60 s | `beaconing.periodic` | low / 0.871 | T1071 (http identified) | "mean interval 60.1 s (variation 2.2 %, 100 % regular; consistent sizes: yes)" |
| 40 TXT queries, base32 labels | `dns_tunneling.encoded_queries` | medium / 0.566 | T1071.004 | "4 of 5 indicators … mean subdomain length 38.0, mean entropy 4.359" |
| 15 random labels, NXDOMAIN | `dga.dga_like_burst` | medium / 0.633 | T1568.002 | "14 DGA-like domains out of 15 … NXDOMAIN share 100 %" |
| 12 MiB upload to 198.51.100.25:9443 | `outbound_transfer.unusual_upload` | medium / 0.554 | T1048 | "12,582,280 B … received 3 B … baseline: 0 earlier windows (needs 12)" |
| Negatives: 30 answered sessions, ordinary DNS, CDN/generated/long readable names, irregular sessions, 12 MiB download | — | — | — | **no signal** for 10.30.0.20/.21/.56 |

The expected set is pinned in `test_scenario_engines.py`. One of the 15
random labels has fewer than three DGA indicators and is honestly not
counted.

## 3. Tests (executed)

| Gate | Result |
|---|---|
| Ruff format / lint | 99 files formatted, all checks passed |
| mypy (strict) | no issues, 78 source files |
| pytest (all phases) | **371 passed, 1 skipped** (372 = 232 unit + 140 integration, including 4 real-engine). Skip: symlinks not permitted on this Windows host. Phase 2A: 284 + 1 |
| of which Phase 2B | detector package 79 (65 unit, 14 integration incl. the real-engine scenario) + detection API 8 |
| Alembic | 0003 → 0004 → 0003 → 0004 on `agnobet_test`; `alembic check`: no drift; scratch round-trip test (head = 0004) |
| TypeScript / ESLint | clean |
| Vitest | **252 passed** (19 new) |
| `next build` | OK; `/detections` dynamic route |
| Playwright (Edge, real stack, 4 workers) | **63 passed** (8 new) |
| Docker Compose | `config` OK; postgres 17.6 and redis 8.2 healthy |

**Positive tests:** vertical/horizontal scan, inferred SSH failures (and
success after failures → high), SSH burst, periodic beacon (also with a
missed check-in), DNS tunnel, DGA burst (with/without NXDOMAIN), unusual
upload (non-web → T1048; web → no technique with a note), baseline z-score and
new destination with 12 windows of history.

**Negative / false-positive tests:** 40 answered connections (browsing),
24 ports (just below threshold), a scan split across two windows,
allow-listed scanner, successful SSH automation, few SSH failures, irregular
sessions, 2 s bursts, NTP, 7 samples, a single high-entropy query, 29
queries, ordinary DNS, nine benign names (CloudFront-style, execute-api, long
readable, bbc.co.uk, …), 9 DGA-like domains, large download, internal
transfer, small upload. A 200 000-event random benign mix produced no signal
other than the one embedded scan (benchmark).

**Time, replay, recovery:** empty input; duplicate events; reversed input =
identical signals; deterministic ids; checkpoint JSON round-trip mid-stream =
uninterrupted result; refused checkpoint of another config version; live
watermark with late arrivals recorded (`window_finalized`) and late arrivals
for a closed recording (`partition_closed`); deterministic run completion;
idle flush; lab/real recordings never share windows; bounded state.

**Worker (real Redis + PostgreSQL, real Phase 1 persister group):**
end-to-end; crash before commit (redelivered, 1 signal); crash after commit
before XACK (40 entries recognized as `already_evaluated`, still 1 signal);
PostgreSQL outage (3 failed commits, back-off, then 1 signal); Redis outage
(exponential back-off, no crash); poison and invalid entries dead-lettered;
second worker refused by the advisory lock; replay inserts 0 / finds 1; a
partially persisted run is evaluated after the timeout (`persist_timeout`);
re-published entries of an evaluated run are ignored; a live window survives a
restart via the checkpoint; back-pressure waits for the slowest group.

## 4. Defects found and fixed during the phase

| Defect | Fix |
|---|---|
| Advisory lock leaked: `close()` returned the connection to the pool and the session lock survived it (found by `test_counts_do_not_drift_after_restart`) | Explicit `pg_advisory_unlock` and connection invalidation |
| `run(until_idle)` never returned with an open live partition | Idle = stream drained, no pending recordings, all committed |
| Replay read only the first column (Core `stream().scalars()`) | Select table columns |
| Checkpoint of open offline windows grows ~0.6 MiB / 1k events and is rewritten each time (quadratic; 64 MiB limit) | Recordings are evaluated from PostgreSQL once persisted; never checkpointed (ADR-005 §4) |
| `ipaddress` parsing ~40 % of processing time (profile) | Bounded `lru_cache` on CIDR membership: 18 787 → 23 380 events/s |
| `-1` sentinel for unobservable metrics was shown as a value in the UI | Unobservable metrics are omitted; signals regenerated by replay (same ids) |
| Detections table overflowed by 83 px at 768 px | Related columns combined (6 columns); 0 px overflow at 768/1024/1440 |
| My API tests left sensors and observations in the shared scratch DB (Phase 2A tests then saw 409 / "active") | Seed fixture with teardown |

## 5. Performance (this workstation; synthetic data)

| Measurement | Result |
|---|---|
| Engine throughput, 50k events, no tracemalloc | 23 380 events/s (single thread) |
| Engine throughput, 200k events, with tracemalloc | 4 974 events/s; peak traced memory 271 MiB (one 6 h recording held until evaluation) |
| Finalize cost per detector (200k events) | port_scan 3.53 s, outbound 2.12 s, dga 1.86 s, dns_tunneling 0.58 s, beaconing 0.55 s, ssh 0.001 s |
| Evaluate the 837-event scenario run from PostgreSQL | 0.143 s |
| Commit 7 signals + checkpoint | 0.046 s |
| Event → signal latency (recording) | run persisted → next status poll (≤ `run_status_poll_seconds`, default 5 s) + evaluation + commit |
| Phase 1 ingestion (5 000 events, publish + persist) | 801–827 events/s without vs 749–827 with the detection group (within noise; PostgreSQL inserts dominate) |
| Worker, scenario run end to end (861 entries, CLI incl. start) | 3.4 s |

These numbers describe this machine and synthetic mixes only. They are not
a production throughput claim. The memory figure is the main scaling limit
for very large single recordings; partition caps bound it and count overflow.

## 6. Data and isolation

* Integration tests, ingestion and Playwright used `agnobet_test` and Redis
  DB 1 (README → *Isolated test database*). They create their own streams,
  groups and rows and delete them.
* Development database before vs after: 2 runs, 24 observations, 0 users,
  9 audit events, observation fingerprint
  `4bccd630507e805aa637ad3b266cfddc`: **identical**. It is still at revision
  `0003`. Run `uv run alembic -c apps/api/alembic.ini upgrade head` to add the
  detection tables.
* `agnobet_test` keeps the scenario run and its 7 lab signals for the UI tests.
* No unrelated container was touched.

## 7. Graphify

`graphify update .`: 2 479 nodes, 7 480 edges, 114 communities (Phase 2A:
1 818). The static graph confirms single-hop edges for `worker → replay →
engine → base`, `port_scan/…/dga → base/features`, `engine → explain`,
`store → detection_models`, `detections (API) → telemetry` (shared gates and
scope) and `→ detection_models`, `worker → ingest streams`, and
`detections-view.tsx → lib/detections.ts`. The graph cannot see the Redis
consumer groups, the PostgreSQL advisory lock, the evaluation of persisted
runs (SQL), the Docker engine containers, the logical `event_ids` →
`network_observations.id` reference, or the HTTP path web → BFF → API.
These are documented in the [system overview](../architecture/system-overview.md).
`graphify-out/` is not committed.

## 8. Security review

* All four routes need a session and loopback (route-inventory test and live
  e2e: anonymous → 401). Analysts are scoped by sensor visibility (deny by
  default); config is admin-only; there is no write route (POST → 405).
* No verdicts: signals have no verdict field; the review status is fixed at
  `unreviewed`; the wording forbids "confirmed"; there is no blocking and no
  incident creation.
* Input: contract-validated; DNS names reduced to printable ASCII ≤ 253; config
  is validated data only (≤ 256 KiB, no unknown keys, ranges); no execution
  path from configuration.
* Resources: per-partition entity/record caps, bounded pending/evaluated run
  sets, a 64 MiB checkpoint guard, bounded late-record rows per checkpoint
  (overflow counted), bounded DLQ.
* Replay and redelivery: deterministic ids with `ON CONFLICT DO NOTHING`;
  repeated alerts for the same window collapse to one signal.
* Logs never contain query names or payloads. The frontend never fabricates
  counts (all values come from the API; tests compare them).
* Secret scan: the 77 changed/new files contain neither real `.env` value nor
  credential patterns; `.env`, `.env.local`, run data, test results and
  `graphify-out/` are ignored.

## 9. Known limitations

* Heuristic detectors: false positives (periodic software, authorized
  scanners, backups) and false negatives (low-and-slow scans, jitter > 20 %,
  encrypted tunnels, DoH, NAT) are expected. Tune with allow-lists and
  baselining.
* Tumbling windows can split a pattern at a window boundary (tested; it does
  not fire).
* Recordings are evaluated per run; patterns spanning two separate PCAPs are
  not combined.
* Registrable-domain heuristic without the public suffix list.
* SSH failures depend on Zeek's inference; Suricata-only scans cannot see RST
  rejections.
* One detection worker per group; very large single recordings are bounded
  by memory caps.
* There is no admin UI/API to change thresholds (file-based, versioned).
  There is no incident workflow (Phase 4) and no precision/recall
  measurement on labelled real traffic yet (Phase 3).
