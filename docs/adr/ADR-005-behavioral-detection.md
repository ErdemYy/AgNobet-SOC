# ADR-005: Behavioral detection engine and explainable signals

* Status: Proposed (Phase 2B). It becomes Accepted with Phase 2B acceptance.
* Date: 2026-11-15
* Related: [ADR-003](ADR-003-telemetry-pipeline.md) (pipeline),
  [ADR-004](ADR-004-authentication-authorization.md) (access control),
  [event pipeline](../architecture/event-pipeline.md),
  [Phase 2B report](../reports/phase-2b-detection.md)

## Context

Phase 1 stores normalized Suricata/Zeek observations; Phase 2A protects
them. Phase 2B adds the first interpretation layer: six behavioral detectors
that turn observations into **signals**. A signal is a hypothesis with
evidence, never an incident and never a verdict. Incidents (correlation,
analyst review) and machine learning are later phases. Nothing is blocked
automatically.

## Decision

### 1. Separate package and transport

`apps/detector` (`agnobet_detector`, CLI `agnobet-detect`) consumes the
existing stream `agnobet:network-events:v1` through its **own consumer group**
`detectors`. The Phase 1 persister (group `persisters`) is untouched, so
detection failures can never block, delay or erase stored observations.
Module boundaries:

| Module | Responsibility |
|---|---|
| `observations` | NetworkEvent → typed views (flow, DNS transaction, SSH session) with cross-engine identity keys |
| `base` | event-time tumbling windows, bounded state, late detection, checkpoint (de)serialization |
| `detectors/*` | one module per detector (`route` → records, `evaluate` → drafts) |
| `features` | pure explainable formulas (entropy, domain split, CV, z-score) |
| `explain` | bilingual (EN/TR) titles, explanations, ATT&CK rationales and notes |
| `engine` | partitions, dedup, lateness, finalization, signal building |
| `store` | one-transaction commit (signals, late records, state, counters) |
| `worker` | Redis consumer group, checkpoint/ack protocol, retries, DLQ, lock |
| `replay` | evaluation of persisted runs from PostgreSQL |
| `scenario` | deterministic lab scenario PCAP |

Adding a detector means one module, one config model, one catalog entry
(`agnobet_schema.detectors`) and templates. The engine does not change.

### 2. Contract: `DetectionSignal` schema 1.2

`DetectionSignal` gains an optional `context` (`BehavioralContext`), required
for behavioral signals at schema `1.2`. It carries the rule, the config
version, the entity, the event-time window (with first/last observation),
the evaluated conditions (metric, operator, threshold, observed, met,
required/supporting), bounded metrics, the bilingual title and explanation,
ATT&CK mappings with bilingual rationale **or** a note explaining why no
technique is asserted, the evidence count and `confidence_basis =
"heuristic"`. Validators enforce: every required condition is met, `met`
agrees with the numbers, mappings match `mitre_techniques`, and provenance is
`derived` or `lab_simulation`. Observations stay at schema 1.1 (a NetworkEvent
claiming 1.2 is rejected).

### 3. Time domains, windows and lateness

* **Windows** are tumbling and aligned to the UTC epoch (`[k·size,
  (k+1)·size)`), so a window's identity depends only on the data. Sliding
  windows would re-fire on overlapping data and make replay order-dependent.
* **Partitions (time domains)**: each offline recording (`pcap_replay` /
  `lab_simulation`) is its own partition `run:<id>`. Live capture is
  partitioned per sensor (`sensor:<id>`). Unrelated recordings never share a
  window, and synthetic (lab) data never mixes with real data.
* **Offline recordings** are evaluated *after* they are fully persisted (§4).
  Wall-clock time is never used as event time.
* **Live sensors** use a watermark `max event time − allowed_lateness`
  (default 120 s). Windows ending at or before it are finalized. An
  observation for a finalized window is **late**: it is recorded in
  `detection_late_observations` with the reason (`window_finalized`,
  `partition_closed`), counted on the detector, and never silently dropped or
  re-evaluated. Idle sensors are flushed after `idle_flush_seconds`.
* **Duplicates**: an event id already seen in its partition is ignored and
  counted. Second-engine reports of the same flow merge (§5).

### 4. Reliability: exactly-once *effect* on at-least-once delivery

*Design change after measurement.* The first implementation kept recordings
in the streaming engine and checkpointed their open windows. The benchmark
showed the checkpoint growing about 0.6 MiB per 1 000 events and being
rewritten on every checkpoint. That is quadratic write volume, and it would
exceed the 64 MiB state guard for large PCAPs. Holding a recording's stream
entries unacknowledged instead would risk `MAXLEN` trimming (100k) or a
publisher deadlock (back-pressure at 50k). The final design uses PostgreSQL
as the source of truth for recordings:

* **Recordings**: stream entries are only *triggers*. The worker notes the run
  id and acknowledges the entries with the next checkpoint. When the run is
  `persisted` (Phase 1 sets it once every published event is stored), the
  worker evaluates the whole run once from PostgreSQL with
  `replay.evaluate_run`, the same function as `agnobet-detect replay`. **Live
  detection and replay are therefore identical by construction.** Window
  state lives only during that evaluation and is never checkpointed. A run
  that is never fully persisted (the persister dead-lettered events) is
  evaluated from what was stored after `run_persist_timeout_seconds` without
  activity (`persist_timeout`, counted). Entries of an already evaluated run
  are ignored (`already_evaluated`).
* **Checkpoint**: every `checkpoint_every` messages (and when idle or signals
  are ready), one PostgreSQL transaction writes new signals (`ON CONFLICT
  DO NOTHING`), late records, the state (live windows, pending and evaluated
  run ids) and detector counters (absolute values, so retries are
  idempotent). Only then are the entries `XACK`ed. A failed `XACK` is retried
  at the next checkpoint.
* **Crash recovery**: before commit → entries stay pending; restart restores
  the previous checkpoint and redelivers them (own pending entries are
  re-read at startup) → same state, same ids. After commit but before `XACK` →
  the redelivered entries are recognized (evaluated run / seen event ids).
* **Signal identity**: `uuid5(detector | config_version | rule | partition |
  entity | window_start)`. Replay inserts nothing new. A changed
  `config_version` intentionally yields new, separately attributable ids.
* **Poison / invalid entries** (more than `max_deliveries` deliveries,
  undecodable, contract violations, detector exceptions) go to
  `agnobet:detections:dlq:v1` and are acknowledged.
* **Transient Redis/PostgreSQL failures**: exponential capped back-off; the
  in-memory work and unsaved signals are kept and the commit is retried.
* **Single worker**: a PostgreSQL session-level advisory lock per group
  (state cannot be split across workers). `close()` unlocks explicitly and
  discards the connection, because a session lock survives a return to the
  pool (found by a test).
* **Stream retention**: publisher back-pressure now waits for the *slowest*
  consumer group (`max_group_lag`), so `MAXLEN` trimming cannot drop entries
  the detection group has not read. A stopped detector therefore eventually
  fails publishing loudly (`BackpressureTimeout`). `agnobet-detect detach
  --confirm` removes the group when detection is intentionally off.

### 5. Cross-engine deduplication

Suricata and Zeek both report most connections. Views carry an engine-neutral
identity: flows use `community_id` (both engines emit it) plus the start
second (Zeek `ts` = Suricata `flow.start`), with the 5-tuple as a fallback;
DNS uses client, client port, server, transaction id and name, with direction
normalized (Suricata logs responses server→client); SSH uses the 4-tuple plus
the start second. Records with the same identity merge. Fields of the
better-ranked engine win (Zeek before Suricata, fixed, not arrival order),
gaps are filled from the other, and evidence ids are united. The scenario run
shows the effect: 40 scanned ports give 40 attempts, with 80 evidence
observations from both engines.

### 6. Detectors (config `apps/detector/config/detectors.toml`, version `2026.11.1`)

All thresholds below are defaults for baselining, not tuned production values.

| Detector | Input | Rule(s) (required → supporting) | ATT&CK | Severity / confidence (heuristic) |
|---|---|---|---|---|
| `port_scan` | flows; entity source, 60 s | **vertical**: distinct ports on one destination ≥ 25 AND rejected/unanswered share ≥ 0.6. **horizontal**: distinct destinations on one port ≥ 20 AND failed share ≥ 0.6 | T1046 | medium (high at 4× breadth); `0.5 + 0.45·(0.5·excess + 0.5·failure)` |
| `ssh_bruteforce` | flows to port 22 + Zeek `ssh`; source→destination, 300 s | **failed_authentication**: Zeek-inferred failed attempts ≥ 10. **connection_burst**: sessions ≥ 20 while the outcome is observable for < 50 % | T1110 only for failed_authentication; burst: none + note | failed: medium (high if a success was also inferred), `0.55 + 0.4·excess`; burst: low, ≤ 0.45 |
| `beaconing` | flows; source→destination:port, 3600 s | connections ≥ 8, median interval ≥ 10 s, regular share (±20 % of median) ≥ 0.8, CV of regular intervals ≤ 0.15 → bytes CV ≤ 0.25 | T1071 only if an app protocol was identified; else none + note | low (medium with consistent sizes and ≥ 16 samples); `0.4 + 0.5·(0.4·tightness + 0.3·regularity + 0.3·size)` |
| `dns_tunneling` | DNS transactions; client→registrable parent, 300 s | queries ≥ 30 AND ≥ 3 of 5 indicators: unique subdomain ratio ≥ 0.8, mean subdomain length ≥ 24, mean subdomain entropy ≥ 3.6 bits/char, TXT/NULL/ANY share ≥ 0.3, NXDOMAIN share ≥ 0.5 (only if rcodes observed for ≥ half) | T1071.004 | medium (high with all 5); `0.3 + 0.6·(0.6·indicators + 0.4·volume)` |
| `dga` | DNS transactions; client, 600 s | distinct DGA-like registrable labels ≥ 10 → NXDOMAIN share ≥ 0.5. A label (≥ 8 chars) is DGA-like with ≥ 3 of: entropy ≥ 3.3, vowel share ≤ 0.25, consonant run ≥ 5, digit share 0.15–0.6, length ≥ 14 | T1568.002 | low, medium with NXDOMAIN support; `0.35 + 0.5·(0.5·volume + 0.5·nx)` |
| `outbound_transfer` | flows internal→external (CIDRs configurable); source→destination, 3600 s | outbound ≥ 10 MiB AND outbound/inbound ≥ 10 → z-score vs. the source's earlier windows ≥ 3 and new destination (only with ≥ 12 earlier windows in the same time domain) | T1048 only for non-web/unidentified protocols; HTTP(S): none + note | medium (high at 10×); `0.4 + 0.5·(0.4·volume + 0.3·ratio + 0.15·baseline + 0.15·new)` |

Severity (potential impact if the pattern is malicious) and confidence
(strength of the observable evidence) are separate. Confidence is a
documented **heuristic score in [0, 1], not a probability**; the API and the
UI label it so. Every explanation is rendered from the evaluated numbers and
the configured thresholds (a test renders every template with each detector's
real parameters). The wording never claims a confirmed attack.

### 7. Observability limits, stated per detector

* **SSH**: encrypted; failures are *Zeek's inference*. Without it, only a
  suspected burst is reported, without T1110.
* **Port scan**: Suricata-only flows count as failed only when the server sent
  nothing (an RST rejection is indistinguishable from a short session there);
  Zeek `conn_state` is preferred.
* **Beaconing**: timing alone never identifies malware; updates, health checks
  and agents are periodic (NTP is allow-listed by default).
* **DNS**: metadata only; DoH/DoT payloads are invisible and never assumed.
  Registrable domains use a small built-in second-level list, not the public
  suffix list.
* **DGA**: heuristic; no family attribution, no trained model.
* **Outbound**: NAT hides the internal host; server-initiated pushes look like
  downloads; Zeek counts payload bytes, Suricata packet bytes; no baseline is
  invented without history.

### 8. Storage and API

Migration `0004` adds `detection_signals` (deterministic primary key; checks
for severity, confidence range, origin, `is_synthetic = (origin =
'lab_simulation')`, window order, evidence bounds, `review_status =
'unreviewed'`), `detection_checkpoints`, `detection_late_observations` and
`detectors`. Signals reference observations by id without a foreign key;
deleted evidence is reported as unavailable.

`/api/v1/detections/{signals, signals/{id}, summary, detectors}` are
read-only and sit behind the same gates as telemetry: access mode, loopback,
session. Analysts see a signal only if **every** contributing sensor is
`analyst_visible` (deny by default, 404 otherwise). Detector configuration,
including allow-lists, is admin-only. Sorting is a fixed allow-list; offset
pagination is capped (`limit ≤ 200`, `offset ≤ 10 000`). There is no write
endpoint and no configuration mutation in this phase.

### 9. Security of the engine

Input is validated against the 1.1 contract before use. Query names are
lower-cased, length-bounded and reduced to printable ASCII. Configuration is
data only (validated TOML, ≤ 256 KiB, no paths, imports or execution).
Memory is bounded per partition (entity-windows, records per entity, records
per partition) and overflow is counted and reported, never silent. The
checkpoint has a 64 MiB guard. Pending and evaluated run sets and closed
partitions are bounded. Logs never contain query names or payloads.

## Alternatives considered

| Option | Why not (now) |
|---|---|
| Sliding windows | Re-fire on overlapping data; replay results would depend on order. |
| Checkpoint offline windows | Quadratic checkpoint writes; size limit for large PCAPs (measured, §4). |
| Hold recording entries unacked until finalized | Exposed to `MAXLEN` trimming or a publisher deadlock. |
| Evaluate everything from PostgreSQL only | Live sensors need low-latency streaming; recordings use PG, live uses the stream. |
| ML anomaly models | Out of scope for 2B; heuristics are explainable and testable now. |
| Public suffix list | Not shipped offline; documented limitation. |

## Consequences

* Signals are reproducible: the same observations and configuration always
  give the same signal ids, live or replayed.
* Detection needs the persister for recordings (by design: PostgreSQL is the
  source of truth). The worker reports pending runs and persist timeouts.
* Validation so far uses synthetic lab traffic (unit fixtures and a
  real-engine scenario PCAP). This shows that the pipeline and the rules
  behave as specified; it does **not** demonstrate real-world detection
  efficacy.
