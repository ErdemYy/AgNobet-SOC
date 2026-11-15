# Phase 2C report — Incident correlation, risk scoring and case management

* Date: 2026-11-15
* Baseline: Phase 2B commit `6c440e4` (accepted)
* Design: [ADR-006](../adr/ADR-006-incident-correlation.md) ·
  pipeline: [event pipeline](../architecture/event-pipeline.md) ·
  risks: [threat model](../security/threat-model.md)
* Status: delivered, **awaiting acceptance**

Every number below comes from commands executed in this phase.

> **Validation scope.** All incidents shown here come from **synthetic**
> laboratory traffic (unit fixtures, a deterministic scenario PCAP analyzed by
> the real engines, synthetic benchmark data). They show that correlation,
> scoring and the case workflow behave as specified, not real-world
> efficacy. An incident is an investigation case, not proof of compromise;
> nothing is blocked or contained.

## 1. Migration (preflight task)

| Database | Before | After | Data check |
|---|---|---|---|
| development (`agnobet`) | `0003` | `0004` (Phase 2B, pending) → `0005` | 2 runs, 24 observations, 0 users, 9 audit events, 0 sensors; observation and audit fingerprints `5b87dda8…` / `2c01f157…` **identical** before and after both upgrades. Not reset, not dropped. |
| `agnobet_test` (isolated) | `0004` | `0005` | used by integration tests and Playwright |
| scratch databases | — | up/down/up `0004⇄0005`, `base → head`; `alembic check`: no drift | created and dropped per run |

## 2. Delivered

* `apps/correlator` (`agnobet-correlate run | replay | status | scenario`):
  versioned rule config, entity resolution, six rules, pure decision engine,
  explainable scorer, PostgreSQL store, worker, lab scenario PCAP, synthetic
  data builder, benchmark (`scripts/bench_correlation.py`).
* Contract `IncidentCase` (schema 1.3; `Incident` 1.0 kept for compatibility).
* Migration `0005`: `incidents`, `incident_signals`, `incident_entities`,
  `incident_history` (append-only), `incident_notes` (append-only),
  `correlation_processed`, `correlation_state`; additive index
  `ix_detection_signals_dst_ip`.
* API `/api/v1/incidents` (list, summary, assignees, detail, timeline,
  evidence; assign, transition, disposition, severity, notes) and a
  pre-parse 64 KiB request-body limit for the whole API.
* Web `/incidents` and `/incidents/[id]` (TR/EN), navigation for both roles,
  protected-route redirect.
* e2e teardown deactivates (instead of deletes) accounts that authored
  append-only notes.

## 3. Correlation scenarios (real engines)

Scenario PCAP (`agnobet-correlate scenario`, analyzed by real Suricata 8.0.8
+ Zeek 9.0.1; 1 330 events, 16 signals):

| Host(s) | Activity | Expected | Result |
|---|---|---|---|
| 10.40.0.66 → .80 | vertical scan, SSH burst, target beacons, repeated SSH | 1 incident, 4 signals, rules recon_to_ssh + ssh_to_beacon + repeated_activity | ✔ (risk 74.5, high) |
| 10.40.0.77 | DNS tunneling + 12 MiB upload | dns_tunnel_to_outbound | ✔ (55.0, medium) |
| 10.40.0.88 | DGA burst with one answer 203.0.113.30 + beacon to it | dga_to_beacon | ✔ (64.4, high) |
| 10.40.0.89 | DGA burst + beacon to an address never answered | none | ✔ none |
| 10.40.0.31 / .32 | independent hosts, overlapping time, same target | none | ✔ none |
| 198.51.100.77 | public actor; SSH target was not the scanned host | none | ✔ none |
| 10.40.0.45 | horizontal scan; beacon > 2 h later | none (window boundary) | ✔ none |
| 10.40.0.20 | benign sessions/DNS | no signals | ✔ |

Shared evidence was found in real engine data: the first SSH burst contains
the scan's port-22 handshake, so its independence is 0.974 (not double
counted). Analyzing the same PCAP a second time (new run, new signal ids):
**all signals `duplicate`, 0 new incidents, scores/versions unchanged**. All
pinned in `test_scenario_correlates_through_real_engines`, which also checks
the authenticated API returns the incidents with evidence from both engines.

## 4. Tests (executed)

| Gate | Result |
|---|---|
| Ruff format / lint | 123 files formatted; all checks passed |
| mypy (strict) | no issues, 99 source files |
| pytest (all phases) | **437 passed, 1 skipped** (Phase 2B: 371 + 1). Skip: symlinks not permitted on this Windows host (pre-existing) |
| of which Phase 2C | correlator 53 (39 unit, 13 worker integration, 1 real-engine) + incident API 13 |
| Alembic | see §1 |
| TypeScript / ESLint | clean (0 warnings) |
| Vitest | **330 passed** (Phase 2B: 252) |
| `next build` | OK; `/incidents`, `/incidents/[id]` dynamic |
| Playwright (Edge, real stack, 4 workers) | **74 passed** (Phase 2B: 63; 11 new). One earlier full run had a transient `socket hang up` on a Phase 2A login test under load; it passed alone and in the next full run. |
| Docker Compose | `config` OK; postgres 17.6 and redis 8.2 healthy; no other container touched |

**Negative / safety tests:** independent hosts, unscanned target, wrong
order, gap 1 s beyond the window, public address, configured NAT address,
DNS answer missing/other address, same-window duplicate ≠ repetition, lab vs
real, different captures, stale signal, closed incident + new activity (new
related incident; closed case unchanged), capped incident, wording check (no
compromise/containment claims), invalid configs (unknown relation/rule/key,
bands, gap 0, duplicate id, bad CIDR, > 256 KiB).

**Worker reliability:** crash before commit (nothing persisted, not
acknowledged, same result after restart), PostgreSQL interruption (2
transient failures, backoff, then correct result), single worker (advisory
lock), redelivery (0 reprocessed), controlled replay and dry run (0 new
memberships, history unchanged), late-arriving antecedent (same structure
as in-order), append-only history (UPDATE refused by trigger).

**API / security:** every route 401 anonymous; CSRF token missing/forged →
403 `csrf_failed`, foreign Origin → 403 `csrf_origin`; non-loopback → 403;
hidden-sensor incident and random id both 404 on detail/timeline/evidence/
notes/assign, excluded from list and summary; analysts see only themselves
as assignees; assignment rules (claim/release/takeover/inactive/no change);
state machine (must claim, invalid transition, no `contained`, disposition
and reason required, closed reopen admin-only, reopen clears disposition);
severity override and revert; concurrent assignment → exactly one 200 and one
409 `incident_conflict`; stale replay → 409; stored-XSS note returned
verbatim; idempotent note retry, `note_conflict`; empty, too long, NUL,
BEL, U+202E and unknown fields → 422; 70 kB and chunked 160 kB bodies → 413;
audit rows for success/denied/failure without note text.

## 5. Defects found and fixed during the phase

| Defect | Fix |
|---|---|
| Benchmark: > 10 min for 14 k signals in one scope (quadratic) | `dst_ip` index, indexed `last_observed_at` watermark on `correlation_processed`, membership weights updated only when changed → per-signal cost flat (first vs last decile 31.4 / 29.6 ms) |
| Evidence of a 301-signal incident 1.4 s (N+1, two queries per signal) | one bounded query → 114 ms p50 |
| FastAPI parses JSON before dependencies run, so a route-level size check could not stop large bodies; raising inside `receive` became a 400 | pure-ASGI middleware that buffers at most 64 KiB and answers 413 |
| `AuditEvent` rejects `None` detail values (found by the assignment test) | audit details filtered to scalars |
| Write tool turned `‮`-style escapes into literal control characters in source | rewritten with code points; scan shows none left |
| `agnobet-correlate status` crashed (Core row used like an ORM object) | fixed, verified on the test DB |
| e2e teardown would fail to delete accounts that authored append-only notes | such accounts are deactivated and their sessions revoked |
| Incident table overflowed by 28 px at 768 px | related columns combined |
| Pre-existing telemetry e2e compared a raw count with the TR-formatted `1.199` once the test DB exceeded 999 events | assertion compares the locale-formatted value |
| Two mutating e2e tests raced on the same incident | serial, on different incidents |
| Timeline showed assignees as ids | timeline returns the users its history references |

## 6. Performance (this workstation; synthetic data)

| Measurement | Result |
|---|---|
| Correlation, 12 301 signals (2 000 correlatable pairs, 8 000 unrelated, one 301-signal incident) | 609 s, **20.2 signals/s**, per signal p50 29.5 ms, p95 102.6 ms, max 864 ms; 2 001 incidents |
| Scaling | first-decile p50 31.4 ms vs last-decile 29.6 ms (linear) |
| DB round trip / empty transaction | 0.9 ms / 5.2 ms (≈ 10 sequential queries per signal) |
| Commit → incident (idle worker, `poll_seconds` 0.5) | p50 700 ms, p95 1 242 ms (default poll 2 s) |
| Replay of 2 000 signals of the same PCAP | 41 s, 2 000 duplicates, **0 new incidents** |
| Peak traced worker memory | 6.0 MiB |
| API p50 / p95 (2 001 incidents) | list 25: 28 / 128 ms · list 100 by score: 40 / 47 · filtered: 30 / 37 · summary: 45 / 66 · detail (301 signals): 63 / 209 · timeline (1.9 MB): 172 / 301 · evidence: 114 / 225 (after fix) |
| Real scenario end to end (2 × engines + detect + correlate + API) | 25 s test |

Not a production capacity claim. The single worker is the throughput limit.

## 7. Graphify

`graphify update .`: 3 195 nodes, 10 166 edges, 136 communities (Phase 2B:
2 479 / 7 480 / 114). Confirmed single-hop edges: correlator `worker → store`,
`store → scoring`, `store → incident_models`; API `incidents → incident_lifecycle`,
`incidents → auth`; web `incident-detail-view.tsx → lib/incidents.ts`. Name
collisions (`engine.py`, `worker.py`, `store.py` exist in detector and
correlator) make unqualified path queries ambiguous; qualified names work.
Not visible statically: the SQL anti-join (`detection_signals` ⟕
`correlation_processed`), the advisory lock, `SELECT … FOR UPDATE` and the
`incidents.version` handshake between API and correlator, the logical
`event_ids → network_observations` link, the `dns.answers` attribute read,
and HTTP web → BFF → API. Documented in the
[system overview](../architecture/system-overview.md). `graphify-out/` is
not committed.

## 8. Security review

* No public incident route (route inventory + e2e). Deny by default object
  scope; out-of-scope ≡ nonexistent; counts and feeds scoped.
* No automatic dispositions, no containment state, no blocking; wording
  tested. Dispositions are analyst actions with `disposition_by`.
* Append-only history and notes (DB triggers); audit on every write.
* Input: bounded and sanitized; text rendered as text only; body limit.
* Concurrency: optimistic version + row lock; tested with real concurrency.
* Known inconsistency left untouched: `/api/v1/system/info` still lists
  `authentication` and `behavioral_detection` as `planned` (pinned by an
  earlier accepted test); `incident_correlation` is now `implemented`.

## 9. Known limitations

* Heuristic rules and score (ADR-006 §11): DHCP reuse in long captures,
  unlisted NAT/shared hosts, authorized scanners plus automation from one
  host can yield false positives; activity split across captures, gaps
  beyond the windows and DNS answers outside the capped evidence ids yield
  false negatives. Precision/recall on labelled real data: not measured.
* No incident merging; a signal joins the oldest open partner incident.
* One worker; polling latency up to `poll_seconds`.
* Live-sensor domains are per sensor set (not cross-sensor).
* No SLA/queue features, no OIDC/MFA (planned).
