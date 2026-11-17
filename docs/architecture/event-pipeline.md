# Event pipeline and data model

Phase 5B ek yolu [kabul/heartbeat sözleşmesinde](sensor-ingestion-and-heartbeat.md)
tanımlıdır: sertifika kimliği → sunucu run grant'i → atomik PG receipt/inbox →
ayrılmış Redis → mevcut persister. Yalnız sentetik laboratuvar verisidir.
Eski PCAP source/UUID/kökenleri değiştirilmez; client gerçek köken ilan edemez.

## Phase 5A köken sınırı

[Sensör sözleşmesi](sensor-trust.md) mevcut NetworkEvent1.1 PCAP kimliklerini
değiştirmeden `sensor-batch/1` zarfını tanımlar. Yeni doğrulayıcı yalnız iç
offline fonksiyondur; Redis yayını, durable kabul veya uzak authentication
uygulamaz. Origin sunucu/yerel operatör bağlamından gelir; laboratuvar verisi
real'e yükseltilmez. `observed_at / ingested_at / persisted_at` ayrı kalır.
Sensor trust metadata'sından detector/correlator/Orbital'a yeni remote data
yolu yoktur. Mevcut observation→signal→incident kanıt zinciri korunur.
Detectors/correlation artık uygulanmıştır; aşağıdaki eski faz başlıkları
tarihsel tasarım kayıtlarıdır. Live capture hâlâ uygulanmamıştır.

> **Implemented in Phase 0:** typed contracts (`packages/schema`) and
> `AuditEvent` persistence. **Implemented in Phase 1:** schema `1.1`, offline
> PCAP analysis with real Suricata and Zeek, normalisation, Redis Streams
> transport with recovery, PostgreSQL storage and a read-only telemetry API
> (see [ADR-003](../adr/ADR-003-telemetry-pipeline.md)). **Not implemented:**
> live capture, sensor shipping/auth, detectors and correlation.

## Three layers that must never be conflated

```
 L1 Observations          L2 Signals                  L3 Incidents
 ───────────────          ──────────                  ────────────
 NetworkEvent   ──────▶   DetectionSignal  ──────▶    Incident ◀── analyst verdict
 (what was seen)          (a hypothesis)              (a case)        │
                               ▲                          │            ▼
                    ThreatIndicator, Asset           Evidence     AuditEvent
```

1. **Observation (`NetworkEvent`)** — a fact reported by a sensor. No judgement.
2. **Signal (`DetectionSignal`)** — a detector's hypothesis about one or more
   observations. Signals have **no verdict field by design**. An ML anomaly
   signal means *unusual*, never *malicious*.
3. **Incident (`Incident`)** — correlated signals forming a case. Its verdict
   starts as `unconfirmed`; any other verdict **requires** `verdict_by`
   (an analyst id). The contract rejects a confirmed verdict without one.

## Implemented flow (Phase 1, offline PCAP only)

```
 operator-selected PCAP/PCAPNG
   | validate (magic, structure, size, no symlink) -> copy + re-hash
   v
 data/runs/<run>/input/capture.pcap --+--> Suricata 8.0.8 (docker, --network none) -> suricata/eve.json
                                      +--> Zeek 9.0.1     (docker, --network none) -> zeek/*.log (JSON)
   v normalise (agnobet_ingest.normalize) -> NetworkEvent 1.1 + SourceRecord
 Redis Stream agnobet:network-events:v1 --(group persisters, XACK after commit)--> consumer
   |  invalid / poison / max_deliveries --> agnobet:network-events:dlq:v1 + ingestion_failures
   v
 PostgreSQL network_observations (+ analysis_runs) --> FastAPI /api/v1/telemetry/* (GET, loopback only)
                                                   --> web /telemetry
```

### Normalisation rules

| Rule | Detail |
|---|---|
| Copy, never invent | Missing/invalid timestamp, IP or port rejects the record with a code (`invalid_timestamp`, `invalid_ip`, ...); nothing is defaulted. |
| Traceable | `source = {engine, engine_version, engine_event_type, engine_record_id (Zeek uid / Suricata flow_id), run_id, log_file, line_number, record_sha256, pcap_sha256, ruleset}`. |
| Deterministic ids | `id = UUIDv5(run_id, engine, log_file, sha256(line))`, so redelivery and re-insert are idempotent. |
| Supported records | Suricata `alert, flow, dns, http, tls, ssh, anomaly`; Zeek `conn, dns, http, ssl (as tls), ssh`. Other types are counted as *skipped*, not errors. |
| Bounded attributes | Engine sub-objects flattened to <= 64 scalar `prefix.key` attributes, values <= 512 chars; `payload*`, `packet*`, HTTP bodies are never copied. |
| Provenance | origin from the run classification (`lab_fixture` -> `lab_simulation`, synthetic; `authorized_capture` -> `pcap_replay`). |
| ICMP | Ports set to null; Zeek's ICMP type/code (carried in its port fields) moved to `icmp.type` / `icmp.code`. |

## Implemented detection flow (Phase 2B, ADR-005)

```
 Redis Stream agnobet:network-events:v1
   |-- group persisters (Phase 1) --> PostgreSQL network_observations, run -> "persisted"
   '-- group detectors  (Phase 2B) --> agnobet-detect run
         | recordings (pcap_replay / lab_simulation): entry = trigger only, run id noted
         |     when the run is "persisted": evaluate_run() reads it from PostgreSQL
         |     (same code path as `agnobet-detect replay`; window state never checkpointed)
         | live sensors: streaming engine, event-time watermark (max ts - 120 s)
         |   invalid / poison / detector error --> agnobet:detections:dlq:v1
         v
 one PostgreSQL transaction per checkpoint, then XACK:
   detection_signals (ON CONFLICT DO NOTHING, deterministic ids)
   detection_late_observations, detection_checkpoints, detectors counters
         v
 FastAPI /api/v1/detections/* (GET, loopback, session, sensor-visibility scope) --> web /detections
```

* Signals are hypotheses (schema 1.2 `DetectionSignal.context`), never incidents.
* Publisher back-pressure waits for the slowest consumer group
  (`max_group_lag`), so trimming cannot drop entries the detector has not read.
* Signal id = `uuid5(detector | config_version | rule | partition | entity |
  window_start)`. Replay and redelivery cannot duplicate.

## Implemented correlation flow (Phase 2C, ADR-006)

```
 PostgreSQL detection_signals (committed by agnobet-detect)
   | anti-join: no correlation_processed row (ordered by window_end)
   v
 agnobet-correlate run (one worker, advisory lock), per signal ONE transaction:
   scope  = origin + capture (lab|real:pcap:<sha256> / lab|real:live:<sensors>)
   dedup  = behavior fingerprint (scope, detector, rule, entity, window) -> duplicate (weight 0)
   stale? = event time > 7 d behind the domain's newest processed signal
   candidates (same scope, time-bounded, related addresses) + evidence facts
     (scan destinations, DNS answers from network_observations)
   rules -> created | attached | closed_related | duplicate | no_correlation | stale | capped
   incidents / incident_signals / incident_entities / incident_history + correlation_processed
   v
 FastAPI /api/v1/incidents/* (loopback, session, CSRF, object scope, optimistic concurrency)
   v
 web /incidents, /incidents/[id]  (analyst actions -> incident_history + audit_events)
```

Traceability: PCAP (sha256) → Suricata/Zeek record (log file, line, sha256) →
NetworkEvent (`network_observations`) → DetectionSignal (`event_ids`) →
incident (`incident_signals`) → analyst action (`incident_history`,
`audit_events`). Event time (sensor clock), processing time (when AgNobet
derived something) and analyst time are separate fields, labelled in the
timeline.

## Implemented intelligence flow (Phase 3A, ADR-007)

```
 provider (allowlisted HTTPS) --SafeFetcher--> adapter (validate, normalize) --one transaction-->
   intel_indicators + intel_indicator_sources (per-provider provenance) | intel_vulnerabilities (KEV)
 network_observations --SQL join (exact / subdomain* / network)--> intel_matches (enrichment)
   --justified, grouped per host/counterpart/hour--> detection_signals (threat_intel.*)
   --> agnobet-correlate (flow-identity independence; corroborates, rarely creates)
   --> FastAPI /api/v1/intelligence/* --> web /intelligence
```

## Planned flow (Phases 2D–4)

```
 Suricata EVE ─┐                       ┌─▶ detector (signature/behavioural/intel/ML)
 Zeek logs ────┼─▶ shipper ─▶ API ingest ─▶ Redis Stream  ─┤        │
 PCAP replay ──┘   (validate, stamp       events.v1        │        ▼
                    provenance)                            │   Redis Stream signals.v1
                                                           │        │
                                                           └──▶ correlator ─▶ PostgreSQL incidents
                                                                 (+ ClickHouse for raw events, TBD)
```

Stream names, consumer group, retention, back-pressure and dead-lettering were
decided in Phase 1 (ADR-003). Phase 2B added the detection consumer group
(ADR-005). Phase 2C added correlation directly from PostgreSQL (ADR-006), so
the `signals.v1` stream above is not needed. Phase 2D adds the HTTP shipper
path, sensor auth and throughput testing.

## Contract rules (enforced by `packages/schema`, tested)

| Rule | Mechanism |
|---|---|
| Stable identifiers | `id: UUID` on every entity. |
| UTC timestamps | `UtcDatetime` rejects naive datetimes and normalises offsets to UTC. |
| Versioned schemas | `schema_version: Literal["1.0", "1.1"]`; new payloads are `1.1`; other versions are rejected. |
| 1.1 source record | `NetworkEvent` 1.1 **requires** `source`; 1.0 payloads must not carry `source` or the `ssh` kind (backward compatible). |
| No silent extra data | `extra="forbid"`, models are frozen (immutable). |
| Explicit provenance | `Provenance{origin, producer, producer_version, produced_at}`. |
| Synthetic data is labelled | `Provenance.is_synthetic` is **computed** from `origin == lab_simulation`; a serialised value is accepted on input only if it matches the origin (JSON round-trip), never as an override. Also enforced by a DB CHECK. |
| Observations come from sensors | `NetworkEvent` origin must be `live_capture`, `pcap_replay` or `lab_simulation`. |
| Signals are derived | `DetectionSignal` origin must be `derived` (or lab). |
| ML ≠ attack | `anomaly_score` only on `ml_anomaly` signals (and required there); signals carry no verdict. |
| Analyst decides | `Incident.verdict != unconfirmed` requires `verdict_by`. |
| Bounded input | Length limits on strings, lists and attribute maps; IP, port, MAC, hostname, sha256, MITRE id formats validated. |
| Append-only audit | `audit_events` UPDATE/DELETE blocked by a PostgreSQL trigger (migration `0001`). |

## Entity semantics

| Entity | Meaning | Key fields |
|---|---|---|
| `Sensor` | A registered capture point (Suricata or Zeek). Status is reported, not assumed. | `kind`, `hostname`, `status`, `last_seen_at` |
| `NetworkEvent` | One raw observation (flow, dns, http, tls, ssh *(1.1)*, ids_alert, other). `observed_at` = sensor time; `ingested_at` = acceptance time (≤5 min skew tolerated). | `sensor_id`, `src_ip/dst_ip`, ports, `transport`, `community_id`, `attributes` |
| `DetectionSignal` | Hypothesis from a detector, with `method` (signature, behavioral, threat_intel, ml_anomaly), `severity`, `confidence` ∈ [0,1], referenced `event_ids`, optional MITRE technique ids. | `method`, `confidence`, `anomaly_score`, `event_ids` |
| `Incident` | Correlated case with status workflow and analyst verdict. | `status`, `verdict`, `verdict_by`, `signal_ids` |
| `Evidence` | Artefact attached to an incident, optionally pinned by sha256. | `kind`, `reference`, `sha256` |
| `ThreatIndicator` | IoC from a feed/analyst with TLP and validity window; value validated per type. | `type`, `value`, `tlp`, `confidence` |
| `Asset` | Known host; needs at least one of hostname/IP/MAC. | `criticality`, `ip_addresses` |
| `AuditEvent` | Append-only record of a security-relevant action. `details` must never contain secrets. | `actor_*`, `action` (dotted), `outcome` |

JSON Schemas: `packages/schema/json/*.schema.json` (regenerate with
`uv run python -m agnobet_schema.export`; a test fails if they drift).
