# ADR-007 — Threat intelligence, indicator matching and evidence-based enrichment

* Status: proposed (Phase 3A, awaiting acceptance)
* Date: 2026-11-15
* Builds on: ADR-003 (observations), ADR-004 (auth/RBAC/CSRF/audit),
  ADR-005 (signals), ADR-006 (correlation)

## 1. Context

Analysts need to know when observed traffic involves addresses or names that
external sources list as malicious. A listing is *context*: addresses are
shared, reassigned and go stale; feeds contain errors and can be poisoned.
The subsystem must therefore preserve provenance, expire honestly, match only
what telemetry can actually show, and never turn a reputation hit into a
confirmed compromise or an automatic action.

## 2. Decision summary

| Topic | Decision |
|---|---|
| Component | `apps/intel` (`agnobet-intel providers / refresh / match / run / status / prune`) |
| Outbound network | only the intel worker; the API never connects out (an admin refresh is *queued*) |
| Providers | abuse.ch Feodo Tracker (public), CISA KEV (public, catalog only), abuse.ch ThreatFox and AlienVault OTX (optional, need keys), two synthetic lab providers (off by default) |
| Fetch safety | per-kind allowlist (scheme/host/path), resolve-then-refuse non-public addresses, no redirects, decoded-size cap, timeouts, bounded backoff, Retry-After, ETag/If-Modified-Since |
| Model | canonical `intel_indicators` (type, value) + per-provider `intel_indicator_sources` (provenance never overwritten); KEV in `intel_vulnerabilities` |
| Matching | set-based SQL over persisted observations with indexes; exact / subdomain (only if the source declares it) / network; incremental watermark + retro-hunt; idempotent; withdrawal |
| Signals | `threat_intel.listed_destination` / `listed_source`, deterministic ids, low by default, medium only with ≥ 2 independent providers or provider confidence ≥ 75; never high; no ATT&CK technique |
| Correlation | two corroboration rules; independence by **flow identity** (score model 2); intel can attach to open incidents but creates one only when it links ≥ 2 behavioral signals |
| Capabilities | `/system/info` derives every capability from configuration and live dependency checks |

## 3. Providers (verified 2026-11-15 against official documentation)

| Provider | Endpoint | Auth | License / terms | Content | Mode |
|---|---|---|---|---|---|
| abuse.ch Feodo Tracker | `https://feodotracker.abuse.ch/downloads/ipblocklist.json` | none | CC0 (abuse.ch terms) | botnet C2 IPv4 + port, malware, first_seen, last_online; no confidence | snapshot (30 days), regenerated every 5 min — we fetch every 15 min |
| abuse.ch ThreatFox | `POST https://threatfox-api.abuse.ch/api/v1/` `{"query":"get_iocs","days":1..7}` | `Auth-Key` | non-commercial fair use; commercial via Spamhaus; no open license | ip:port, domain, url, md5/sha256; `confidence_level` 0–100; IOCs expire after 6 months | increment |
| AlienVault / LevelBlue OTX | `GET https://otx.alienvault.com/api/v1/pulses/subscribed` (`limit`, `page`, `modified_since`) | `X-OTX-API-KEY` | OTX terms of the key holder | IPv4/6, domain, hostname, URL, hashes, JA3, CVE; `expiration`, `is_active` | increment, paginated (≤ 20 pages) |
| CISA KEV | official mirror `raw.githubusercontent.com/cisagov/kev-data/develop/known_exploited_vulnerabilities.json` | none | CC0 | CVE catalog (schema draft-07) | snapshot |
| Lab fixtures A/B | committed `apps/intel/fixtures/*.json` | — | synthetic | RFC 5737 addresses, `.test` names | snapshot |

`cisa.gov` answers 403 to automated clients (also observed); the CISA-owned
GitHub mirror is synchronized within minutes and is the documented
alternative. KEV is a **vulnerability catalog**: it is never matched against
traffic. No telemetry field carries CVE context today, so no association is
claimed.

Provider status is observed, never assumed: `unconfigured` (key missing —
the provider is never contacted), `configured` (never refreshed), `healthy`,
`degraded` (last attempt failed, last success within `stale_after`),
`failed`, `disabled`. Configuration states are never overwritten by health.

## 4. Data model (migration 0006, additive)

* `intel_providers` (licensing, status, validators, counters — never keys).
* `intel_refreshes` (trigger api/cli/schedule, requester, status, HTTP
  status, bytes, sha256, seen/accepted/rejected/created/updated/expired/
  revoked/encoding repairs, rejection reason counts, error code).
* `intel_indicators` (type, canonical value, `inet` for IP/CIDR, matchable).
* `intel_indicator_sources` (one per provider record: record id, reference,
  first/last seen, last fetched, expiry, revocation, provider confidence +
  scale, classification, tags, subdomain semantics, sanitized attributes,
  raw record sha256, refresh).
* `intel_vulnerabilities` (KEV).
* `intel_matches` (indicator, observation, field, method, status, provenance
  snapshot, active sources, signal id).
* `intel_state` (watermarks).
* Additive indexes on `network_observations`: `persisted_at` and three
  expression indexes over the normalized DNS query, HTTP host and TLS SNI.

Expiry semantics: a source is **active** while not revoked, not past
`expires_at`, its provider enabled, and the provider's last success within
`stale_after`. Snapshot feeds expire records absent from a successful
snapshot; dated feeds expire by `expires_at` (swept every cycle). A failed or
corrupt refresh changes nothing. Retention: inactive source records are
pruned after 365 days unless a match still references the indicator.

## 5. Normalization and untrusted input

Strict UTF-8 (per-provider `replace` only for the KEV catalog, counted);
JSON nesting depth checked before parsing; record counts bounded; control,
format and bidi characters rejected; IPs canonical; non-global addresses
rejected from real feeds (feed poisoning); CIDRs narrower than /16 only;
domains lower-cased, IDNA-encoded, label-validated, never resolved; URLs
http(s) only, no credentials, no fragment, never fetched; hashes and JA3
validated but non-matchable; metadata flattened to bounded scalars; tags
filtered. Feed content is data — nothing in it is executed, fetched or used
as a path.

## 6. Matching

| Field | Observable | Indicator types | Methods |
|---|---|---|---|
| `src_ip` / `dst_ip` | observation addresses | ipv4/ipv6, cidr | exact, network |
| `dns_query` | Zeek `dns.query`, Suricata `dns.queries.0.rrname` — **query-side records only** (Suricata answers come from the resolver) | domain | exact, subdomain* |
| `http_host` | plaintext HTTP Host | domain | exact, subdomain* |
| `tls_sni` | Zeek `ssl.server_name` (cleartext ClientHello) | domain | exact, subdomain* |
| `http_url` | `http://` + Host + request target (plaintext only) | url | exact |

\* only when a source declares subdomain semantics. JA3/JA4 and file hashes
have no telemetry field: stored, never matched. Encrypted content is never
"matched". Synthetic providers only match lab observations; real
observations need a real source.

## 7. Signals

One signal per (capture partition, acting host, counterpart, hour) aggregates
every indicator matched on those sessions (an HTTP session's IP, Host and
URL become one signal, not three). Counterpart = destination address, or the
listed name for DNS. `listed_source` when the listed address is the acting
side. Conditions: active sources ≥ 1 (required), independent providers ≥ 2
and provider confidence ≥ 75 (supporting). Heuristic confidence
`0.3 + 0.15·min(providers−1, 2) + 0.25·confidence/100`, ≤ 0.85.

## 8. Correlation integration and score inflation

Intel signals annotate the *same traffic* as behavioral signals. Score model
2 (`agnobet-risk-2`) computes independence over **flow keys** (Community ID,
Zeek uid, Suricata flow_id) instead of observation ids, and credits
behavioral signals first. A reputation hit on the beacon's flows therefore
adds 0 — verified on real engine output: all three behavioral incidents keep
their scores when intel attaches. Rules:

* `intel_destination_corroboration` — same acting host, same destination
  IP or name;
* `intel_source_corroboration` — the listed address is the behavior's actor.

Both set `min_behavioral_partners_to_create = 2`: intelligence never opens a
case on its own or with a single behavioral signal on the same traffic; it
may link two behavioral signals of a listed actor that behavioral rules alone
did not relate (lab: a listed scanner's scan and SSH burst → one medium
incident).

## 9. API and authorization

`/api/v1/intelligence/{summary, providers, providers/{id}, indicators,
indicators/{id}, matches, vulnerabilities}` (GET) and `POST
providers/{id}/refresh` (admin, CSRF, audited, 202 queued; 409 disabled /
unconfigured / in progress). Feed data is visible to every authenticated
user; matches and match-derived counts are sensor-scoped; provider URLs,
config versions and refresh history are admin-only.

## 10. Alternatives considered

* **Fetching from the API process** — rejected: outbound connections from
  the request path enlarge SSRF exposure and couple latency to providers.
* **In-memory indicator sets** — rejected: unbounded memory; PostgreSQL
  indexes already give millisecond lookups.
* **A signal per match** — rejected: floods the detection view.
* **Treating intel as independent evidence** — rejected: it describes the
  same flows.
* **KEV ↔ alert association** — deferred: no telemetry field carries CVE
  references.

## 11. Consequences and limitations

* Pinned DNS is not enforced inside httpx (rebinding between check and
  connect is a residual risk mitigated by fixed allowlisted hosts).
* Watermark matching has a 5-minute overlap; observations committed later
  than that behind the watermark are caught by `match --full`.
* Suricata stamps flow-timeout records with log time; these can form a
  separate signal window.
* ThreatFox and OTX adapters are implemented against the documented formats
  but were **not exercised live** (no keys available).
* Feed quality limits everything: false positives (shared hosting, CDNs,
  sinkholes) and stale listings are expected.
