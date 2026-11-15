# ADR-006 — Incident correlation, risk scoring and analyst case management

* Status: proposed (Phase 2C, awaiting acceptance)
* Date: 2026-11-15
* Builds on: [ADR-003](ADR-003-telemetry-pipeline.md) (observations),
  [ADR-004](ADR-004-authentication-authorization.md) (auth, RBAC, CSRF, audit),
  [ADR-005](ADR-005-behavioral-detection.md) (signals)

## 1. Context

Phase 2B produces explainable, heuristic `DetectionSignal`s. Analysts need
*cases*: related signals grouped with an explicit, reviewable basis, a risk
estimate they can understand, and a lifecycle with an audit trail. The
grouping must not invent relationships: "close in time" is not evidence, and
an IP address is not a host.

**An incident is an investigation case, not proof of compromise.** Nothing in
this phase blocks, isolates or otherwise contains anything.

## 2. Decision summary

| Topic | Decision |
|---|---|
| Component | New `apps/correlator` (`agnobet-correlate run / replay / status / scenario`) |
| Input | Persisted rows of `detection_signals` (PostgreSQL), not a stream |
| Delivery / ack | Anti-join on `correlation_processed`; one transaction per signal writes the incident change **and** the marker |
| Rules | 6 versioned rules over 5 code-defined relation types; parameters in `apps/correlator/config/correlation.toml` |
| Entity identity | `strong` (internal, not shared) / `weak` (public) / `refused` (configured NAT, proxy, VPN, jump host) |
| Observation domain | origin + capture: `lab|real:pcap:<sha256>` or `lab|real:live:<sensor set>`; never mixed |
| Dedup | Behavior fingerprint (domain, detector, rule, entity, window); duplicates attach with weight 0 |
| Scoring | Additive, bounded, explainable 0–100 heuristic with overlap-aware independence; no noisy-OR |
| Lifecycle | `new → triaged → investigating → resolved → closed`; **no `contained`** |
| Concurrency | `version` column + `expected_version` on every analyst write + `SELECT … FOR UPDATE` |
| History | `incident_history` and `incident_notes` append-only (DB triggers) |
| Contract | `IncidentCase` (schema 1.3) validated before every insert |

## 3. Data model (migration 0005, additive)

* `incidents` — case row. Check constraints encode the invariants: at least
  two signals, effective severity = override or computed band, a disposition
  (with its analyst) is required for `resolved`/`closed`, `closed` needs a
  closure reason, synthetic ⇔ `lab_simulation`, score ∈ [0, 100].
* `incident_signals` — membership with `role` (`seed`, `member`, `repeat`,
  `duplicate`), the rule and relation that attached it, the partner signal,
  `duplicate_of` and the current `independence` weight. FK to
  `detection_signals` is `RESTRICT`: evidence of a case cannot disappear.
* `incident_entities` — normalized hosts/domains by role (`actor`, `target`,
  `destination`, `domain`).
* `incident_history` — append-only; processing-time or analyst-time entries
  with actor, from/to status, resulting version, request id and details.
* `incident_notes` — append-only analyst text, unique per
  `(incident, client_request_id)` for idempotent retries.
* `correlation_processed` — one row per handled signal: outcome, behavior
  fingerprint, domain, event-time watermark, incident.
* `correlation_state` — worker heartbeat and counters.
* Additive index `ix_detection_signals_dst_ip` on the Phase 2B table (partner
  lookup; found necessary by the benchmark, §11).

Raw telemetry is never copied: incidents point to signals, signals to
observation ids, observations to the engine log line and PCAP hash.

## 4. Correlation

### 4.1 Rules (config `2026.11.1`)

| Rule | Antecedent → consequent | Relation | Order | Max gap | Strength |
|---|---|---|---|---|---|
| `recon_to_ssh` (A) | port scan → SSH burst/failures | `scan_target_match` | antecedent first | 1 h | 10 |
| `recon_to_suspicious_comm` (B) | port scan → beacon / unusual upload | `same_internal_host` | antecedent first | 2 h | 8 |
| `ssh_to_beacon` (C) | SSH → beacon | `target_becomes_source` | antecedent first | 2 h | 12 |
| `dns_tunnel_to_outbound` (D) | DNS tunneling → upload / beacon | `same_internal_host` | any | 2 h | 8 |
| `dga_to_beacon` (E) | DGA-like burst → beacon | `dns_resolution` | antecedent first | 2 h | 14 |
| `repeated_activity` (F) | any → same detector rule | `same_entity` | any | 6 h | 6 |

The *gap* is event time between the two signals' observation spans
(0 when they overlap). Rule ids and versions are part of the incident key, so
a changed rule produces separately attributable incidents.

### 4.2 Minimum evidence per relation

| Relation | Required (all) |
|---|---|
| `scan_target_match` | same acting address, not `refused`; the SSH target is the vertical scan's destination, **or** appears among the destinations of the horizontal scan's evidence observations |
| `same_internal_host` | same acting address with `strong` identity |
| `target_becomes_source` | the SSH target (strong identity) is the beacon's source, and the beacon starts after the SSH activity |
| `dns_resolution` | same acting address, not `refused`; the beacon destination appears in a DNS answer (`dns.answers` / `dns.grouped.*`) of the DGA signal's evidence observations |
| `same_entity` | identical detector rule and entity key, different window, different fingerprint |

Signals of different observation domains or origins are never compared, so
lab data cannot contaminate real data and two unrelated captures are never
merged. Live sensors are domains of their own sensor set (an address seen by
two sensors may be two machines).

### 4.3 Decision per signal

`engine.decide` is pure and returns exactly one outcome: `duplicate`,
`stale`, `no_correlation`, `attached` (oldest open incident of a matched
partner), `created` (key = SHA-256 of domain | rule | rule version | sorted
pair ids, id = UUIDv5 of the key), `closed_related` (all partner incidents
are resolved/closed → a *new* incident referencing the latest one; the closed
case only receives a `related_activity_after_closure` history entry and is
never modified or reopened automatically), or `capped`
(`max_signals_per_incident`).

Out-of-order arrival: the pair is evaluated whenever its second member is
processed, against already processed signals, using event time; the
incident key does not depend on arrival order (tested). Stale signals —
event time more than `stale_after_seconds` (7 d) behind the newest processed
signal of the domain — are recorded and not correlated.

## 5. Delivery, recovery and replay

The detection worker already commits signals durably. Re-publishing them on
a Redis stream would be a dual write (signal committed, publish lost, or the
reverse) requiring its own outbox. Instead the `detection_signals` table
*is* the outbox:

* the worker selects signals **without** a `correlation_processed` row
  (anti-join, ordered by window end) — commit order and late inserts cannot be
  skipped the way a timestamp cursor could;
* each signal is processed in **one** transaction that reads its context,
  applies the decision and writes the marker; commit = acknowledgement;
* a crash or PostgreSQL outage rolls back the whole step; transient errors
  back off exponentially (0.5 s → 30 s); the advisory lock allows one worker;
* redelivery is impossible by construction (marked signals are not selected),
  and re-evaluation is idempotent anyway: `ON CONFLICT` on the incident key
  and on `(incident, signal)` membership; an unchanged membership writes no
  history and no score change;
* `agnobet-correlate replay --run <id> [--dry-run]` re-evaluates the signals
  of a run (dry run rolls back). Redis is not on the correlation path.

Trade-off: an idle worker notices new signals within `poll_seconds`
(default 2 s) — measured below. State is bounded: no in-memory windows; each
signal's context is read with bounded queries (`max_candidates` 500).

## 6. Risk score (`agnobet-risk-1`)

    raw   = impact + confidence + independent + diversity + correlation + temporal + repetition
    score = min(100, raw × entity_factor)

| Component | Definition | Max |
|---|---|---|
| impact | points of the highest counted signal severity (info 5, low 15, medium 25, high 40, critical 55) | 55 |
| confidence | 15 × independence-weighted mean of detector confidences (heuristic) | 15 |
| independent | 5 × (effective signals − 1), capped | 15 |
| diversity | 4 × (distinct detectors − 1), capped | 8 |
| correlation | strongest matched rule's strength | 15 |
| temporal | 5 × closeness of the best match (1 overlapping … 0 at max gap) | 5 |
| repetition | 2 per repeated non-duplicate window, capped | 6 |
| entity_factor | 1.0 internal anchor, 0.85 otherwise | — |

**Independence.** Members are taken in event order; a signal's independence
is the share of its evidence observations not already used by an earlier
member. A signal derived from the same observations counts 0; duplicates
count 0. Correlated signals are therefore not treated as independent
probabilities. Bands (configurable): low ≥ 20, medium ≥ 40, high ≥ 60,
critical ≥ 80. The full breakdown is stored on the incident and every change
is a `score_changed` history entry with the reason. A replay cannot raise a
score. **The score is not a calibrated probability of attack.**

`evidence_strength` = weighted mean confidence × min(1, effective / 2).

**Addendum (Phase 3A, ADR-007 §8) — score model 2 (`agnobet-risk-2`).**
Independence is computed over *flow identity* (Community ID, Zeek uid,
Suricata flow_id) instead of observation ids, and behavioral signals are
credited before intelligence signals. Two log records of one session (e.g.
Zeek `conn.log` and `http.log`) are one piece of evidence. Incidents are
rescored with model 2 when evidence is next attached; the breakdown records
which model produced it. Correlation config `2026.11.2` adds the two
intelligence corroboration rules and `min_behavioral_partners_to_create`.

## 7. Lifecycle and authorization

| From | To | Extra requirement |
|---|---|---|
| new | triaged, investigating, resolved | resolved: disposition + reason |
| triaged | investigating, resolved | idem |
| investigating | triaged, resolved | idem |
| resolved | closed, investigating (reopen) | reason |
| closed | investigating (reopen) | **admin only**, reason |

* There is no `contained` state: no containment mechanism exists, and a
  state must never suggest one. External actions are documented in notes.
* Dispositions — `true_positive`, `false_positive`, `benign_authorized`,
  `inconclusive` — are analyst decisions (`disposition_by`), never set by a
  detector or the correlator. Reopening clears them (kept in history).
* Read + notes: anyone who can see the incident. Status, disposition and
  severity override: admin or the assignee. Assignment: admins assign any
  active user; analysts may only claim an unassigned incident or release
  their own. Finished cases cannot be reassigned/re-dispositioned without
  reopening.
* Object scope: analysts see an incident only if **every** contributing
  sensor is `analyst_visible` (deny by default). Out-of-scope incidents answer
  `404 not_found` on every route — identical to a nonexistent id — and are
  excluded from lists, counts, summaries and the recent-changes feed. The
  assignee directory is admin-only (analysts receive only themselves).

**Concurrency.** Every analyst write carries `expected_version`; the row is
locked and compared, a mismatch is `409 incident_conflict`. The correlator
also bumps the version when evidence is attached, so an analyst acting on a
stale view is told to reload. Notes are idempotent per `client_request_id`.

## 8. Timeline and provenance

The timeline merges, without inference: observation spans (*event time*,
sensor clock), signal detection and correlation/score entries (*processing
time*), and analyst actions and notes (*analyst time*); each entry states its
time basis. The evidence endpoint returns the chain
PCAP → engine record (log file, line, SHA-256) → NetworkEvent →
DetectionSignal → incident, with runs, sensors and per-signal observations.

## 9. API

`/api/v1/incidents`: `GET` list (filters status, severity, assignee
me/unassigned/id, rule, detector, origin, since/until; sort allow-list; id
tie-break), `GET /summary`, `GET /assignees`, `GET /{id}`, `/timeline`,
`/evidence`; `POST /{id}/assign | transition | disposition | severity | notes`.
Same gates as telemetry (loopback, session, CSRF origin + token). Analyst text:
1–4000 chars (notes) / 1–1000 (reasons), control and bidi-override characters
rejected, stored verbatim and rendered as text only. Bodies over 64 KiB are
refused with 413 before parsing (pure-ASGI limit, also for chunked bodies).
Every write is audited (success, denied, failure) without note content.

## 10. Alternatives considered

* **Redis stream of signals** — rejected: dual write without an outbox.
* **Timestamp cursor over `detection_signals`** — rejected: concurrent
  commits can become visible out of `created_at` order and be skipped.
* **Noisy-OR / Bayesian combination** — rejected: signals share observations
  and are not independent; confidences are heuristic, not calibrated.
* **Merging incidents automatically** — deferred: a new signal joins the
  oldest open incident of its partners; incidents are never merged.
* **`contained` with analyst attestation** — deferred until a response
  capability exists; notes cover external actions.

## 11. Consequences and limitations

* Correlation quality is bounded by detector quality and by the rule set.
  Known false-positive sources: authorized scanners plus authorized
  automation from the same internal host (`recon_to_*`), periodic software
  after DNS-heavy tools (`dns_tunnel_to_outbound`), DHCP address reuse inside
  one long capture (strong identity is per address). Known false negatives:
  activity split across captures/domains, unknown NAT addresses that are not
  configured as shared, gaps longer than the rule windows, DNS answers not in
  the DGA signal's (capped, ≤ 200) evidence ids.
* Single worker, ~28 ms per signal on the development workstation (≈ 10
  sequential queries per signal); linear in volume (benchmark: first vs last
  decile flat). Fine for lab and small deployments, not a production
  capacity claim.
* Validated on synthetic lab traffic only.
