# Event pipeline and data model

> **Implemented in Phase 0:** the typed contracts (`packages/schema`, schema
> version `1.0`) and their validation rules, plus PostgreSQL persistence of
> `AuditEvent`. **Not implemented:** any ingestion, stream, detector or
> correlation code. Nothing below runs yet unless marked otherwise.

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

## Planned flow (Phases 1–4)

```
 Suricata EVE ─┐                       ┌─▶ detector (signature/behavioural/intel/ML)
 Zeek logs ────┼─▶ shipper ─▶ API ingest ─▶ Redis Stream  ─┤        │
 PCAP replay ──┘   (validate, stamp       events.v1        │        ▼
                    provenance)                            │   Redis Stream signals.v1
                                                           │        │
                                                           └──▶ correlator ─▶ PostgreSQL incidents
                                                                 (+ ClickHouse for raw events, TBD)
```

Stream names, consumer groups, retention and back-pressure are decided in Phase 2.

## Contract rules (enforced by `packages/schema`, tested)

| Rule | Mechanism |
|---|---|
| Stable identifiers | `id: UUID` on every entity. |
| UTC timestamps | `UtcDatetime` rejects naive datetimes and normalises offsets to UTC. |
| Versioned schemas | `schema_version: Literal["1.0"]`; other versions are rejected. |
| No silent extra data | `extra="forbid"`, models are frozen (immutable). |
| Explicit provenance | `Provenance{origin, producer, producer_version, produced_at}`. |
| Synthetic data is labelled | `Provenance.is_synthetic` is **computed** from `origin == lab_simulation`; producers cannot set it. |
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
| `NetworkEvent` | One raw observation (flow, dns, http, tls, ids_alert, other). `observed_at` = sensor time; `ingested_at` = acceptance time (≤5 min skew tolerated). | `sensor_id`, `src_ip/dst_ip`, ports, `transport`, `community_id`, `attributes` |
| `DetectionSignal` | Hypothesis from a detector, with `method` (signature, behavioral, threat_intel, ml_anomaly), `severity`, `confidence` ∈ [0,1], referenced `event_ids`, optional MITRE technique ids. | `method`, `confidence`, `anomaly_score`, `event_ids` |
| `Incident` | Correlated case with status workflow and analyst verdict. | `status`, `verdict`, `verdict_by`, `signal_ids` |
| `Evidence` | Artefact attached to an incident, optionally pinned by sha256. | `kind`, `reference`, `sha256` |
| `ThreatIndicator` | IoC from a feed/analyst with TLP and validity window; value validated per type. | `type`, `value`, `tlp`, `confidence` |
| `Asset` | Known host; needs at least one of hostname/IP/MAC. | `criticality`, `ip_addresses` |
| `AuditEvent` | Append-only record of a security-relevant action. `details` must never contain secrets. | `actor_*`, `action` (dotted), `outcome` |

JSON Schemas: `packages/schema/json/*.schema.json` (regenerate with
`uv run python -m agnobet_schema.export`; a test fails if they drift).
