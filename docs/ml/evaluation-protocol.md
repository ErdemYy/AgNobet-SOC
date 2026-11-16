# Evaluation protocol (Phase 3B)

Configuration: `apps/ml/config/flow-classifier.toml` (version 2026.11.1,
SHA-256 recorded on every model) and `host-anomaly.toml` (2026.11.2).

## 1. Split — `capture-holdout-v2`

* **Test** = the whole January capture (22–23 Jan 2015). Different day,
  different traffic mix: it measures shift inside the testbed, the minimum
  honest generalisation question.
* The February capture (18 Feb 2015) is cut into whole **one-hour blocks**
  (group-aware: no block straddles splits). Block *i* in time order →
  **valid** if `i % 7 == 4`, **calib** if `i % 7 == 6`, else **train**.
* Protocol v1 (time-ordered 70/15/15 of January) was rejected: validation and
  calibration contained no attacks at all.
* No shuffling of individual flows; no preprocessing statistics are fitted
  (tree model, contract-defined encodings), so nothing can be fitted on test.

## 2. Roles of the splits

| Split | Used for |
|---|---|
| train | LightGBM fit; class weight = benign/attack ratio of train (cap 50); baseline stump fitted here |
| valid | early stopping only (PR-AUC, patience 100) |
| calib | calibrator fit and choice (2-fold Brier: sigmoid vs isotonic), threshold selection |
| test | scored **once** with the frozen model, calibrator and thresholds |

Thresholds: `high_precision` = first threshold on calibrated calib scores with
precision ≥ 0.95; `max_f1`; operating = high_precision when reachable.

## 3. Reported metrics

Confusion matrix and per-class precision/recall/F1 at each threshold, macro
and weighted F1, FPR, FNR, PR-AUC (average precision), ROC-AUC, Brier, ECE
with a 10-bin reliability curve, uncalibrated Brier/ECE, bootstrap 95 %
intervals (200 resamples), recall per attack category and benign specificity,
the same metrics on `novel_feature_vectors_only` (test rows whose exact
feature vector never occurs in train), training-seed variation (seeds 1–3),
latency, training time, alert budget under **assumed** traffic.

Baselines on test: majority class; rule "unanswered flow" (`resp_pkts == 0`);
best single-feature threshold fitted on train.

## 4. Results (test = January capture; measured 2026-11-15, reproduced 2026-11-16)

| | `flow-bro-2026.11.1` (Zeek fields) | `flow-csv-2026.11.1` (CSV, research) |
|---|---:|---:|
| Test rows / attack share | 432 772 / 0.79 % | 1 087 203 / 2.04 % |
| PR-AUC (95 % CI) | **0.774** (0.759–0.790) | 0.933 (0.929–0.937) |
| ROC-AUC | 0.998 | 0.998 |
| Operating threshold (rule) | 0.619 (high_precision) | 0.500 (high_precision) |
| Precision / recall (attack) | 0.712 / 0.739 | 0.760 / 0.875 |
| F1 / macro F1 | 0.725 / 0.862 | 0.814 / 0.905 |
| FPR / FNR | 0.24 % / 26.1 % | 0.58 % / 12.5 % |
| Confusion tp / fp / fn / tn | 2534 / 1023 / 896 / 428 319 | 19 437 / 6 132 / 2 778 / 1 058 856 |
| Brier / ECE (calibrated) | 0.00341 / 0.0021 | 0.00501 / 0.0042 |
| Brier / ECE (uncalibrated) | 0.00524 / 0.0058 | 0.00709 / 0.0077 |
| Calibrator | isotonic | isotonic |
| PR-AUC on novel vectors only | 0.760 (299 135 rows) | 0.813 (731 047 rows) |
| Seed variation (PR-AUC, seeds 1–3) | 0.804 / 0.769 / 0.770 (spread 0.034) | 0.945 / 0.942 / 0.945 (0.002) |
| Lowest category recall | Fuzzers 0.33 | Fuzzers 0.53 |
| Dataset gates | **fail** (PR-AUC < 0.80) | pass, but **parity failed** |
| Registry status | experimental | experimental |

Baselines (test, attack F1 / FPR):

| Baseline | bro | csv |
|---|---|---|
| majority class | 0.000 / 0 % | 0.000 / 0 % |
| unanswered flow | 0.263 / 0.14 % | 0.512 / 1.34 % |
| best stump (fitted on train) | 0.259 / 3.28 % (`resp_ip_bytes_per_s <= 1574`) | 0.411 / 0.61 % (`orig_ip_bytes <= 114`) |

The 0.95 precision targeted on calibration data became 0.71 (bro) / 0.76
(csv) on the other capture day: thresholds do not transfer even inside one
testbed. Alert budget at the operating point under assumed 1 M flows/day:
bro ≈ 2 381 false alerts/day (precision 0.24 at 0.1 % prevalence, 0.76 at
1 %). These are not measured traffic numbers.

Global explanation (mean |SHAP|, bro model, 5 000 test rows): top features
`resp_ip_bytes_per_s` 1.54, `service` 0.80, `mean_resp_pkt_bytes` 0.59,
`resp_pkts` 0.50, `dst_port_class` 0.47.

Performance (this workstation, 16 logical CPUs, 4 LightGBM threads): bro
training 7.1 s (344 trees), csv 22.4 s (444 trees); single-row latency p50
0.087 ms; batch 10 000 rows 218 k rows/s (bro); TreeSHAP 0.59 ms/row.
Full `reproduce` (including 3 seed re-fits): bro 53 s, csv 2 min 9 s.

## 5. Reproducibility

`agnobet-ml reproduce <source> <model_id>` retrains from the prepared data
and compares SHA-256: on 2026-11-16 both `model.txt` and `calibration.json`
were **identical** for both models (bro `dd4e2234…`, csv `6baa257d…`).
Determinism: fixed seed, `deterministic=true`, `force_row_wise`, fixed thread
count; prepared splits pinned by checksum.

## 6. Activation gates

Dataset gates (config `[gates]`): test PR-AUC ≥ 0.80, recall at operating ≥
0.50, FPR at operating ≤ 1 %, feature parity `verified` or
`by_construction`. Passing them makes a model `validated` — necessary, not
sufficient. Activation additionally requires a passed **runtime evaluation on
labelled in-domain traffic** (not implemented in 3B) and intact artifacts.

## 7. Host baseline benchmark (synthetic)

`agnobet-ml anomaly-benchmark`: 60 hosts × 96 hourly windows, diurnal cycle,
2 % injected anomalies after one day, seeds 1–3. Config 2026.11.2:

| Method | mean precision | mean recall | mean F1 |
|---|---:|---:|---:|
| robust z (per host) | 0.582 | 0.995 | 0.734 |
| Isolation Forest (global, fitted on day 1) | 0.277 | 0.468 | 0.348 |

(Config 2026.11.1 had robust z F1 0.626 / recall 0.781: the `failed_share`
scaling defect hid failure-burst anomalies.) Synthetic — mechanism
behaviour only, not real-world detection rates.

## 8. Real-engine check

`apps/ml/tests/test_scenario_engines.py`: lab PCAP → real Suricata 8.0.8 /
Zeek 9.0.1 → 390 Zeek `conn` observations → inference. The real bro model
scored all 390 flows with no abstention; none crossed the operating threshold
(max probability 0.20) although the scenario contains scans, beacons and
tunnels — consistent with Fuzzers/Reconnaissance-style behaviour of *this*
lab traffic not resembling 2015 testbed attacks. It is not a detection rate
claim in either direction.
