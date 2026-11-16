# Feature contract `agnobet-flow-v1`

Source of truth: `apps/ml/src/agnobet_ml/features.py`. Training and
inference call the **same** `features.canonical` + `features.build`; three
adapters map sources to canonical inputs: `from_unsw` (CSV), `from_bro`
(publisher Bro logs), `from_zeek_conn` (persisted AgNobet observations).
Changing anything below requires a new schema name; the registry refuses a
model whose feature names differ (`feature_contract_mismatch`) and
inference refuses a schema mismatch.

## Canonical inputs

| Canonical | UNSW CSV | Zeek `conn` (runtime) | CSV↔Bro agreement, all / attack flows |
|---|---|---|---|
| `duration` | `dur` | `conn.duration` | ≥ 94.2 % / 39.0 % |
| `orig_pkts` | `spkts` | `conn.orig_pkts` | 100 % / 100 % |
| `resp_pkts` | `dpkts` | `conn.resp_pkts` | 100 % / 100 % |
| `orig_ip_bytes` | `sbytes` | `conn.orig_ip_bytes` | ≥ 92.2 % / 16.0 % |
| `resp_ip_bytes` | `dbytes` | `conn.resp_ip_bytes` | ≥ 92.2 % / 16.1 % |
| `transport` | `proto` | observation `transport` | exact |
| `service` | `service` | `conn.service` | 100 % |
| `dst_port` | `dsport` | observation `dst_port` | exact |

Agreement = minimum over the two measured hours (52 994 matched flows, 1 368
attack flows; `data/ml/parity/unsw-csv-vs-bro.json`). Threshold for
"verified" is 0.99 on every input → the CSV source **fails** parity. `sbytes`
corresponds to Zeek's *IP-level* byte counters, not `orig_bytes` (payload):
the payload alternative agreed in < 1.4 % of flows and was rejected.

## Model features (14, in order)

| # | Feature | Definition |
|---|---|---|
| 1 | `duration_s` | `duration`; 0 for single-packet flows when unset; NaN otherwise if missing |
| 2–5 | `orig_pkts`, `resp_pkts`, `orig_ip_bytes`, `resp_ip_bytes` | counters as observed |
| 6 | `mean_orig_pkt_bytes` | `orig_ip_bytes / orig_pkts` (NaN if 0 packets) |
| 7 | `mean_resp_pkt_bytes` | `resp_ip_bytes / resp_pkts` |
| 8 | `orig_ip_bytes_per_s` | `orig_ip_bytes / duration` (NaN if duration 0) |
| 9 | `resp_ip_bytes_per_s` | `resp_ip_bytes / duration` |
| 10 | `resp_byte_share` | `resp / (orig + resp)` IP bytes |
| 11 | `resp_pkt_share` | `resp / (orig + resp)` packets |
| 12 | `transport` | categorical: tcp, udp, icmp, other |
| 13 | `service` | categorical: none, dns, http, ssl, ssh, smtp, ftp, ftp-data, pop3, other (first of a comma list) |
| 14 | `dst_port_class` | categorical: none, well_known (< 1024), registered (< 49152), dynamic |

Numbers must be finite and non-negative, otherwise NaN. Categorical codes are
contract-defined integers (LightGBM categorical features), never fitted.

## Missing data and abstention

Required: the four counters (transport is always defined). A missing
required counter → `missing_required` (no score). ≥ 2 numeric features outside
the training min/max → `out_of_distribution` (no score). Missing duration on a
multi-packet flow stays NaN (LightGBM native missing handling, same as
training) — nothing else is imputed.

## Excluded (leakage or not available at runtime)

Addresses and raw ports (`srcip`, `sport`, `dstip`, `dsport` as identifiers),
timestamps (`stime`, `ltime`), labels (`attack_cat`, `label`), TTLs (`sttl`,
`dttl`, `ct_state_ttl` — testbed artefacts that separate classes trivially),
Argus `state` (no 1:1 mapping to Zeek `conn_state`; measured mapping in the
parity report), TCP windows/sequence bases, RTT/handshake timing, jitter,
inter-packet times, loss counters, `ct_*` "last 100 connections"
aggregates, HTTP/FTP depth fields.

## Host-window features (`ml_host_windows`, separate contract)

Per scope `origin/sensor`, source host, hour: `flows`, `distinct_dst`,
`distinct_dst_ports`, `orig_ip_bytes`, `resp_ip_bytes` (sums of numeric
values), `failed_share` (share with `conn_state` in S0, REJ, RSTOS0, RSTRH,
SH, SHR, OTH). Configuration `apps/ml/config/host-anomaly.toml`, version
2026.11.2.
