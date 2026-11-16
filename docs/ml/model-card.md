# Model card — AgNobet flow classifier `flow-bro-2026.11.1`

**Status: experimental, research/shadow only. Not active. Not a detector.**

| Item | Value |
|---|---|
| Model id / version | `flow-bro-2026.11.1` / config 2026.11.1 (`6b8a9e15…`) |
| Type | LightGBM binary GBDT, 344 trees, isotonic calibration |
| Feature contract | `agnobet-flow-v1` (14 Zeek `conn` features, [contract](feature-contract.md)) |
| Training data | UNSW-NB15 publisher Bro `conn.log`, 18 Feb 2015 capture, labels joined from the CSV ground truth ([catalog](dataset-catalog.md)) |
| Test data | 22–23 Jan 2015 capture (432 772 flows, 0.79 % attack) |
| Artifact | `data/ml/models/flow-bro-2026.11.1/` (git-ignored), artifact SHA-256 `6e8d744a3a96f219b75d241c39753d0d19ee040443ed35f75d2a5b85f5e8bc16`, `model.txt` `dd4e2234ce131ffd2e7e1504ef93e1b8b529d3321f62772b8f0afdd75c3fdee8` |
| Licence of the data | UNSW-NB15: academic research use; commercial use needs the authors' agreement |

## Intended use

Research and shadow scoring of persisted Zeek `conn` flows to study how a
model trained on a public testbed behaves on AgNobet telemetry. Output is a
calibrated probability (on the research test split) plus TreeSHAP top-5
contributions. It never creates signals, incidents or blocks.

## Not intended for

Operational alerting, blocking, automated response, verdicts about hosts or
users, use on networks without an in-domain evaluation, commercial use
without the dataset authors' agreement.

## Performance (held-out January capture; see the [protocol](evaluation-protocol.md))

PR-AUC 0.774 (95 % CI 0.759–0.790), ROC-AUC 0.998; at the operating
threshold 0.619: precision 0.712, recall 0.739, F1 0.725, FPR 0.24 %
(tp 2534, fp 1023, fn 896, tn 428 319). Brier 0.0034, ECE 0.0021. Fuzzers
recall 0.33; Reconnaissance 0.99; Exploits 0.95. Fails the dataset gate
PR-AUC ≥ 0.80. Seed spread 0.034 PR-AUC.

## Known limitations and risks

* 2015 synthetic testbed traffic; benign traffic is generated. Performance on
  real networks is unknown and expected to be worse.
* Counter features only: no payload, TLS, DNS content or packet timing.
  Content-only, low-and-slow and encrypted-application attacks are invisible.
* The 0.95 precision target set on calibration data dropped to 0.71 on another
  capture day — expect threshold transfer failure on new data; drift
  monitoring (PSI) is in place for that reason.
* 2015 Bro 2.x vs Zeek 9.0.1 counter semantics assumed equal, not measured on
  identical traffic.
* Label join covers 47 % of Bro rows (unmatched rows excluded).
* Abstains on missing counters and on ≥ 2 out-of-range features.

## Companion model `flow-csv-2026.11.1`

Trained on the Argus-derived CSV values (PR-AUC 0.933 on test). It is a
research comparison only: its inputs do not match runtime Zeek values for
attack flows (IP-byte agreement 16 %), so feature parity **failed** and it
can never be validated or activated.

## Host behaviour baseline

Not a trained model: robust z per host and scope (config 2026.11.2,
threshold 3.5, ≥ 12 clean hourly windows). Anomalous ≠ malicious. Synthetic
benchmark only (F1 0.73); no real-world rates measured.
