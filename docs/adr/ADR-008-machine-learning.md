# ADR-008 — Machine learning: flow classifier research pipeline, host behaviour baseline, drift

* Status: proposed (Phase 3B, awaiting acceptance)
* Date: 2026-11-16
* Builds on: ADR-003 (observations), ADR-004 (auth/RBAC/CSRF/audit),
  ADR-005 (signals), ADR-006 (correlation), ADR-007 (intelligence)

## 1. Context

Rule-based detectors (ADR-005) find known behaviours. A learned model could
add a probability that a flow resembles attack traffic, and a per-host
baseline could show *changes* in a host's own behaviour. Both are easy to
oversell. Public labelled datasets are laboratory captures from other
networks and other years; their features often cannot be reproduced from the
telemetry a product really has; their splits leak; and an "accuracy" on an
imbalanced test set says almost nothing about alerts per day. The decision
therefore puts provenance, feature parity, a leakage-resistant protocol,
calibration and explicit gating ahead of any operational use.

## 2. Decision summary

| Topic | Decision |
|---|---|
| Component | `apps/ml` (`agnobet-ml fetch / prepare / parity / train / reproduce / register / verify / status / infer / drift / anomaly / anomaly-benchmark`) — CLI only, no daemon |
| Dataset | UNSW-NB15 only (publisher share, SHA-256 manifest, academic licence, not redistributed). CIC-IDS2018 / CICIoT2023 evaluated and rejected (features not reproducible from Zeek `conn`) — see [dataset catalog](../ml/dataset-catalog.md) |
| Features | contract `agnobet-flow-v1`: 14 features derived from Zeek `conn` counters only (`features.build` shared by training and inference) — [feature contract](../ml/feature-contract.md) |
| Sources | `bro`: the publisher's hourly Bro `conn.log` rows joined 1:1 to CSV labels (runtime-equivalent fields); `csv`: Argus-derived CSV values (research comparison; parity with Zeek fails for attack flows) |
| Split | `capture-holdout-v2`: January capture = test; February capture in whole 1-hour blocks → train / valid (early stopping) / calib (calibrator + thresholds) — [evaluation protocol](../ml/evaluation-protocol.md) |
| Model | LightGBM binary GBDT, deterministic, 4 threads, early stopping on PR-AUC; class weight from the train split (capped) |
| Calibration | sigmoid vs isotonic on *calib*, chosen by 2-fold Brier inside calib |
| Threshold | on calibrated *calib* scores: first threshold with precision ≥ 0.95, else max-F1 |
| Explanations | LightGBM TreeSHAP (`pred_contrib`), raw-margin space; global mean \|SHAP\| in the report, top-5 per inference |
| Artifacts | `data/ml/models/<id>/` (git-ignored): `model.txt` (LightGBM text), `calibration.json`, `report.json`, `manifest.json`; no pickle / joblib anywhere |
| Registry | PostgreSQL `ml_models` (+ append-only `ml_model_events`, `ml_evaluations`); statuses `experimental → validated → active → retired`, `failed` |
| Activation | explicit admin API call; refused unless validated + parity verified + **runtime evaluation passed** + artifact SHA-256 intact; one active model per kind; audited, optimistic lock |
| Inference | bounded batches (≤ 2000), row cap, wall-clock deadline, `statement_timeout`; idempotent per (model, observation); abstention instead of guessing |
| Host baseline | robust z (median/MAD) per `origin/sensor` scope and host, hourly windows, cold start, shared-address exclusion |
| Drift | PSI per feature and on the calibrated score vs the training reference; abstention / missing-rate health |
| Signals / incidents | **none.** ML output never becomes a signal or an incident in Phase 3B (`ml_anomaly_signals` capability stays `planned`) |

## 3. Why only UNSW-NB15, and why two sources

AgNobet observes flows through Zeek `conn` (packets, IP bytes, duration,
protocol, service, responder port). UNSW-NB15 is the only widely used labelled
set whose publisher also ships the **Bro (Zeek) logs** of the same traffic, so
the exact runtime fields can be trained on. The CSV records are Argus-derived;
the parity measurement (`agnobet-ml parity`, 52 994 matched flows in two
hours) shows they agree with Bro on packet counts (100 %) but for **attack**
flows only 16 % agree on IP bytes and 39 % on duration. A model trained on the
CSV would therefore see different quantities at runtime → it is registered
with `parity: failed` and can never be validated. The `bro` model has parity
*by construction* (same fields), with the documented caveat that 2015 Bro 2.x
and Zeek 9.0.1 counter semantics are assumed, not measured on identical
traffic.

## 4. Data model (migration 0007, additive)

`ml_models` (registry; `ck_ml_model_active`: an active model is never
`research_only`), `ml_model_events` (append-only via trigger), `ml_evaluations`
(per split, plus `test_novel` and `baselines`), `ml_inferences` (one row per
model × observation, `uq_ml_inference`; score/abstention consistency checks;
`is_synthetic = (origin = 'lab_simulation')`), `ml_drift`, `ml_host_windows`,
`ml_host_anomalies`. Downgrade drops only these tables. No packet content and
no dataset rows are stored in PostgreSQL.

## 5. Training and evaluation

See the [evaluation protocol](../ml/evaluation-protocol.md). The test split
is touched once by `evaluate`; nothing is fitted on it. Reports contain the
confusion matrix at every threshold, per-class precision/recall/F1, macro F1,
PR-AUC, ROC-AUC, Brier, ECE + reliability curve, calibrated vs uncalibrated
error, 200-sample bootstrap 95 % intervals, recall per attack category,
metrics on test rows whose feature vector never occurs in train
(`novel_feature_vectors_only`), three baselines, training-seed variation,
latency, and an alert budget under **assumed** traffic (1 M flows/day,
0.1 % / 1 % prevalence). Training is bit-reproducible
(`agnobet-ml reproduce`: identical `model.txt` and calibration SHA-256).

## 6. Artifact trust boundary and safe loading

Artifacts are produced only by `agnobet-ml train` on this host. There is no
upload endpoint. Loading (`registry.load`): the directory must resolve inside
`data/ml/models`; every file's SHA-256 must equal both the manifest and the
checksums recorded in PostgreSQL at registration, and the combined artifact
hash must match; the model is parsed with LightGBM's text loader
(`Booster(model_str=…)`), calibrators are JSON parameters; the model's feature
names must equal the contract in force. The API never parses a model — it
only re-hashes files (`verify_artifact`) when computing activation blockers.

## 7. Inference

`infer.run` reads persisted Zeek `conn` observations that have no inference
for the model yet, in time order, in bounded batches inside a transaction
with `SET LOCAL statement_timeout`. Abstention reasons: `missing_required`
(a counter missing) and `out_of_distribution` (≥ 2 numeric features outside
the training range). Rows are `research_only` unless the model is `active`.
The refusal codes `model_not_found`, `model_<status>`,
`feature_schema_mismatch`, `checksum_mismatch:<file>`, `registry_mismatch:<file>`,
`artifact_hash_mismatch`, `feature_contract_mismatch` stop a run before any
row is scored.

## 8. Host behaviour baseline

Hourly windows per scope `origin/sensor` and source host with six features
(flows, distinct destinations, distinct destination ports, IP bytes sent and
received, share of failed/unanswered connections). Robust z =
0.6745·(x − median)/MAD against up to 168 prior *clean* windows; counts and
bytes on `log1p`, the share on its raw scale (config 2026.11.2 — under
`log1p` a share could never reach the threshold, defect found in this phase).
Cold start: < 12 clean windows → `insufficient_baseline`. Configured NAT /
proxy CIDRs → `excluded_shared`. Anomalous ≠ malicious: a deviation is a
statement about the host's own history in that scope. Isolation Forest was
compared on a synthetic benchmark and rejected as default (global model,
lower precision and recall there; no per-host semantics).

## 9. Drift

PSI per feature and on the calibrated score against the training reference
stored in the report; < 0.10 stable, 0.10–0.25 warning, ≥ 0.25 alert;
< 200 rows → `insufficient_data`. Drift is evidence for a reviewer; it never
changes a model or its status.

## 10. API and authorization

`/api/v1/ml/*` (loopback + telemetry access mode + session): health, models,
model detail (incl. activation blockers, events, limitations in TR/EN),
evaluations, drift — readable by every user (aggregate statements about a
model). Inferences and host anomalies are telemetry-derived: analysts see
only rows from `analyst_visible` sensors (404 otherwise). `POST
/models/{id}/activate|retire`: admin, CSRF, `expected_version`, audited
success and failure. No artifact bytes or file paths are returned.

## 11. Alternatives considered

* **CIC-IDS2018 / CICIoT2023** — CICFlowMeter / DPKT features (inter-arrival
  times, per-packet size statistics, flag counts) are not observable from
  Zeek `conn`; a model would need a new sensor-side feature extractor.
* **Random split of UNSW-NB15** — the common practice; leaks near-duplicate
  flows and the same attack campaigns into test. Rejected for a
  capture-holdout split.
* **Pickle/joblib model files** — code execution on load; rejected.
* **Automatic activation on good test metrics** — a 2015 testbed score is
  not evidence about another network; activation needs a runtime
  evaluation on labelled in-domain traffic, which does not exist yet.
* **ML anomaly → signal** — deferred: without in-domain precision numbers it
  would inject unmeasured noise into correlation.

## 12. Consequences and limitations

* No model is or can currently be active: no runtime evaluation mechanism
  exists (`runtime_evaluation_missing` is always a blocker). The best model
  (`flow-bro-2026.11.1`) also misses the PR-AUC gate (0.774 < 0.80).
* The UNSW-NB15 licence is academic-research-only; commercial use requires
  the authors' agreement.
* Test precision (0.71 for `bro` at the operating point) is far below the 0.95
  targeted on the calibration split: day-to-day shift inside the *same*
  testbed already breaks the threshold. On other networks it will be worse.
* Fuzzers recall is low (0.33 `bro`); content-only and low-and-slow attacks
  are invisible to counter features.
* One hour of the January Bro logs (202 MB burst) and one hour without a
  `conn.log` were not downloaded; unmatched Bro rows (53 %) have no label and
  are excluded — a selection effect.
