# Phase 3A report — Threat intelligence, indicator matching and enrichment

* Date: 2026-11-15
* Baseline: Phase 2C commit `5eac14a` (accepted)
* Design: [ADR-007](../adr/ADR-007-threat-intelligence.md) · licensing:
  [sources and licensing](../security/intel-sources-and-licensing.md)
* Status: delivered, **awaiting acceptance**

Every number below comes from commands executed in this phase. Laboratory
results use synthetic providers and traffic; they validate behavior, not
real-world efficacy.

## 1. Preflight and capability reporting

* Git clean at `5eac14a`; development DB at `0005`, isolated `agnobet_test`
  at `0005`.
* `/api/v1/system/info` hard-coded `authentication` and
  `behavioral_detection` as `planned`. Replaced by `agnobet_api.capabilities`:
  each capability declares its runtime dependencies and configuration gate;
  status is derived per request (`implemented` / `disabled` / `planned` /
  `unavailable`, with a reason code and `runtime_check`
  `live` / `not_observable` / `none`). The stale test was replaced by tests of
  real behavior: dependencies down (offline client), configuration gates
  (pure resolution) and live dependencies (scratch DB).

## 2. Migrations

| Database | Before | After | Data check |
|---|---|---|---|
| development | `0005` | `0006` | runs 2, observations 24, users 0, audit 9, sensors 0; observation and audit fingerprints `5b87dda8…` / `2c01f157…` identical |
| `agnobet_test` | `0005` | `0006` | isolated test data |
| scratch | — | `0006 → 0005 → 0006`, `base → head`, `alembic check`: no drift | dropped |

## 3. Providers and live results

| Provider | Implementation | Live result (this machine, 2026-11-15) |
|---|---|---|
| abuse.ch Feodo Tracker | adapter v1, snapshot | **PASS** — HTTP 200, 1 763 B, 5 IPs accepted, 0 rejected; repeat: **304** via ETag/Last-Modified |
| CISA KEV (cisagov mirror) | adapter v1, vulnerability catalog | **PASS** — HTTP 200, 1 854 379 B, 1 781 vulnerabilities, 0 rejected, ~4 s; repeat: **304** |
| cisa.gov canonical URL | — | **BLOCKED** — HTTP 403 to automated clients; mirror used |
| abuse.ch ThreatFox | adapter v1 (Auth-Key) | **NOT TESTED** live (no key); `unconfigured`, never contacted |
| AlienVault OTX | adapter v1 (API key, paginated) | **NOT TESTED** live (no key); `unconfigured`, never contacted |
| Lab fixtures A/B | synthetic, off by default | used for deterministic tests |

Opt-in live tests (`AGNOBET_LIVE_TESTS=1 uv run pytest -m live`): **2 passed**.

## 4. Laboratory chain (real engines)

Phase 2C scenario PCAP → real Suricata 8.0.8 / Zeek 9.0.1 → detector →
correlator → lab providers A+B → matching → intel signals → correlator
(`test_lab_intel_chain_through_real_engines`, 26 s):

| Expected | Result |
|---|---|
| 10.40.0.80 → 203.0.113.20: IP + Host + URL from 2 providers → one **medium** signal | ✔ |
| 10.40.0.77 DNS under `tunnel2c-lab.test` → **subdomain** match only via provider B's declared semantics → medium | ✔ |
| 10.40.0.88 resolved DGA name `figm0ybdny8cmvoy.test` → low | ✔ |
| listed actor 198.51.100.77 → `listed_source` | ✔ |
| resolver 10.40.0.53 never an actor (Suricata answers excluded) | ✔ |
| expired 203.0.113.30, revoked 198.51.100.40, look-alike `beacon-lab-cdn.test`, `192.0.2.0/24`, JA3 → no match | ✔ |
| replay (`match --full`) → 0 matches, 0 signals | ✔ |
| intel attaches to the 3 behavioral incidents with independence 0; **scores unchanged** | ✔ |
| the listed actor links its scan and SSH burst → 1 new medium incident (43.1) | ✔ |
| 10.40.0.89 / 10.40.0.45 (one behavioral signal + reputation) → **no** incident | ✔ |

Rejected fixture records (counted by reason): private address
(poisoning), `javascript:` URL, bidi override, URL with credentials, markup
in a domain, `/8` range; a valid record with hostile markup in its
classification is stored as text and rendered as text (UI test, e2e).

## 5. Tests (executed)

| Gate | Result |
|---|---|
| Ruff format / lint | 147 files formatted; all checks passed |
| mypy (strict) | no issues, 119 source files |
| pytest | **529 passed, 3 skipped** (Phase 2C: 437 + 1). Skips: Windows symlink (pre-existing), 2 opt-in live tests (passed separately) |
| of which Phase 3A | intel 68 unit + 9 integration + 1 real-engine + 2 live; intelligence API 6; capability 2; correlator +7 |
| Alembic | see §2 |
| TypeScript / ESLint | clean (0 warnings) |
| Vitest | **430 passed** (Phase 2C: 330) |
| `next build` | OK; `/intelligence`, `/intelligence/indicators/[id]` |
| Playwright (Edge, real stack) | **85 passed** (Phase 2C: 74; 11 new). One earlier full run had a transient login timeout under load in a Phase 2C test; it passed alone and in the next full run |
| Docker Compose | config OK; postgres 17.6, redis 8.2 healthy; no other container touched |

## 6. Defects found and fixed

| Defect | Fix |
|---|---|
| Capabilities stale and hard-coded | derived registry (§1) |
| Suricata DNS answers made the resolver the "actor" | only query-side records match `dns_query` |
| One HTTP session produced three intel signals | one signal per host/counterpart/hour |
| Intel on the same flows took credit from (and lowered) a behavioral score | flow-identity independence (score model 2) and behavioral-first crediting |
| Refusing an unconfigured provider marked it `failed` | configuration states never overwritten by health |
| One oversized tag rejected a whole record | the tag is dropped, the record kept |
| Refresh at 626 indicators/s (SQLAlchemy recompiling multi-VALUES) | executemany with a cached statement: ~3 000/s |
| A provider removed from configuration stayed `healthy` | `retire_unconfigured` disables it |
| My profiling script polluted the isolated test DB (provider `prof-tf`) | removed; dev DB untouched |
| Incident signals table and indicator table overflowed at 768 px with new data | columns combined |
| KEV dates typed `Any`; `ransomware=false` dropped NULL rows | typed `date`; NULL included |
| Comment claimed KEV had invalid UTF-8 | measured: valid UTF-8 with literal U+FFFD upstream; corrected |

## 7. Performance (this workstation; synthetic data)

| Measurement | Result |
|---|---|
| Parse 200 k-record feed (32.5 MB) | 13–20 k records/s in isolation; ~3 k/s inside the benchmark process; peak traced memory **251 MiB** |
| Atomic refresh, 200 k indicators | 67 s (~2 970/s); idempotent re-ingestion 64 s, 0 created |
| Matching 200 k observations | 16.8 s (~11.9 k obs/s), 500 matches/signals; full replay 5.1 s, 0 inserted |
| Exact indicator lookup | p50 1.6 ms, p95 2.5 ms |
| Real feeds | Feodo refresh ~2.8 s (network); KEV ~4.4 s; 304 repeats ~2.8 s |
| Phase 2C correlator (~20 signals/s) | the lab capture yields ~16 behavioral + ~10 intel signals → ~1.3 s per capture: **not a practical bottleneck** for the local workload; no architecture change made |
| Impact on ingestion/detection | none by construction: the intel worker only reads observations and inserts signals (no shared locks or streams) |

Large feeds are bounded by parse memory (~1.25 KiB per record); the cap
(`max_records` 500 k) keeps it below ~650 MiB.

## 8. Graphify

`graphify update .`: 3 856 nodes, 12 630 edges, 128 communities (2C: 3 195).
Confirmed single-hop: intel `worker → refresh → fetch / adapters`, `worker →
matcher / signals`, `signals → detector engine` (signal ids), API
`intelligence → intel_models / auth`, `routes → capabilities`, correlator
`store → scoring`. `adapters → normalize` (module alias import) is not
resolved by the static graph. Not visible statically: outbound HTTPS to the
allowlisted hosts, the `intel_refreshes` queue handshake (API inserts,
worker claims with `SKIP LOCKED`), the SQL joins with
`network_observations` expression/GiST indexes, the correlator's flow-key
query, and the live dependency checks of `/system/info`.

## 9. Security review

SSRF (allowlist, public-only resolution), redirects, size and
decompression caps, JSON depth/encoding, feed poisoning, metadata
sanitization, stale/expired/revoked handling, key secrecy (env-only,
`SecretStr`, never stored/returned/logged; random test key scanned in every
response), admin-only CSRF-protected audited refresh (queues only),
sensor-scoped matches and counts, stored-XSS text rendering, deterministic
ids and flow-identity independence against inflation, lab/real isolation.
No blocking; nothing probes external hosts beyond the documented feed URLs.
Secret scan of all changed files: see the commit checklist (0 hits).

## 10. Known limitations

* ThreatFox and OTX not exercised live (no keys).
* DNS rebinding window between the resolver check and httpx's connection.
* JA3/JA4 and file hashes are not matchable (no telemetry field).
* KEV has no association with traffic (no CVE context in telemetry).
* Watermark overlap 5 min; late commits beyond it need `match --full`.
* Intel signals are snapshots: matches added later in the same window are
  linked to the existing signal but its evidence list is not extended.
* Suricata flow-timeout records can form a separate signal window.
* Feed false positives (shared hosting, CDNs, sinkholes) are expected.
