# Phase 3B report — Machine learning and anomaly analysis foundation

* Baseline: Phase 3A `7cc4ee9` · Date: 2026-11-16 · Status: delivered, awaiting acceptance
* Design: [ADR-008](../adr/ADR-008-machine-learning.md) · Data:
  [dataset catalog](../ml/dataset-catalog.md), [feature contract](../ml/feature-contract.md),
  [evaluation protocol](../ml/evaluation-protocol.md), [model card](../ml/model-card.md)

**Summary.** A complete, research/shadow-only ML foundation on real
UNSW-NB15 data. The best runtime-compatible model (`flow-bro-2026.11.1`,
held-out PR-AUC 0.774) fails its own dataset gate, and no runtime evaluation
mechanism exists, so **no model is or can be active**, and ML creates no
signals or incidents. That is the intended, honest outcome for this phase.

## 1. Recovery (session continuation)

The previous session stopped while writing integration tests. Found
uncommitted: `apps/ml` (pipeline, 26 unit tests passing), API module, migration
0007, capability entry; no frontend, no ML API tests, no docs. Preserved all of
it. Defects found while finishing:

| Defect | Fix |
|---|---|
| Host baseline: `failed_share` (∈ [0, 1]) went through `log1p` with the count MAD floor, max reachable z ≈ 1.87 < 3.5 → **a failed-connection burst could never be anomalous** | shares scored on raw scale with `share_mad_floor = 0.05`; config 2026.11.2; regression test; synthetic benchmark recall 0.78 → 0.99, F1 0.63 → 0.73 |
| Integration test assumed noisy synthetic data passes production gates | asserts status = gate evaluation; explicit test-only gates exercise the validated path |
| ML test modules shared one session scratch DB (row counts leaked between modules) | scratch DB per module, name asserted ≠ configured DB |
| `apps/ml/tests/__init__.py` collided with `apps/ingest/tests` (`tests.conftest`) in the full suite | removed (importlib mode needs none) |
| Connections leaked in tests (`(await db.connect()).execute`) | context-managed |
| Strict mypy: 30 errors in new ML code (LightGBM predict union, untyped dicts, platform `resource`) | typed `train.predict` helper, annotations, `sys.platform` branches; no behaviour change (reproducibility re-verified) |
| Threat-model claim "dataset tests" had no tests | `test_datasets.py` (allowlist, off-host redirect, size cap, size mismatch, atomic write, checksum drift) |

## 2. Dataset

UNSW-NB15 (publisher share, academic licence, not redistributed), 4 CSV files
(586 MB) + 43 hourly Bro `conn.log` (261 MB), SHA-256 manifest. Prepared:
`csv` 2 540 047 flows (321 283 attack), `bro` 919 321 labelled flows (31 072
attack; 47 % of Bro rows matched to labels). Split `capture-holdout-v2`
(January capture = test; February in 1-hour blocks → train/valid/calib).

## 3. Results (test = January capture, touched once)

| | bro (Zeek fields) | csv (research) |
|---|---:|---:|
| PR-AUC (95 % CI) | 0.774 (0.759–0.790) | 0.933 (0.929–0.937) |
| ROC-AUC | 0.998 | 0.998 |
| Precision / recall / F1 @ operating | 0.712 / 0.739 / 0.725 | 0.760 / 0.875 / 0.814 |
| Macro F1 / FPR | 0.862 / 0.24 % | 0.905 / 0.58 % |
| tp / fp / fn / tn | 2534 / 1023 / 896 / 428 319 | 19 437 / 6 132 / 2 778 / 1 058 856 |
| Brier / ECE (calibrated vs raw) | 0.0034 / 0.0021 vs 0.0052 / 0.0058 | 0.0050 / 0.0042 vs 0.0071 / 0.0077 |
| Best baseline F1 | 0.263 (unanswered flow) | 0.512 (unanswered flow) |
| Parity | by construction (caveat: Bro 2.x vs Zeek 9) | **failed** (attack IP bytes 16 %) |
| Registry | experimental (PR-AUC < 0.80) | experimental (parity) |

Precision targeted at 0.95 on calibration data fell to 0.71 on the other
capture day. Reproducibility: `agnobet-ml reproduce` retrained both models
bit-identically (model.txt + calibration SHA-256), bro 53 s, csv 2 min 9 s.

## 4. Real-engine chain

`apps/ml/tests/test_scenario_engines.py`: lab PCAP → real Suricata 8.0.8 /
Zeek 9.0.1 → Redis → PostgreSQL (390 Zeek conn observations, origin
`lab_simulation`) → features → inference (synthetic test model: 389 scored,
1 abstained OOD; real bro model: 390 scored, 0 above threshold, max p 0.20)
→ TreeSHAP top-5 → `ml_inferences` with observation/run references and
artifact hash → host windows (11, all cold start) → authenticated API.
Signal and incident counts unchanged. On the isolated test database (628 real-engine
lab flows) drift is **alert** on every numeric feature (PSI 5–11 vs alert 0.25):
lab traffic does not resemble the 2015 testbed — direct evidence for keeping the
model research-only. Dev database: migration 0007 applied,
both real models registered (experimental), 6 lab flows scored (research),
drift `insufficient_data`.

## 5. Tests (executed 2026-11-16)

| Gate | Result |
|---|---|
| `ruff format --check` / `ruff check` | PASS (174 files) |
| `mypy` (strict) | PASS (139 source files) |
| `pytest` (unit + integration + real engines, all apps) | **567 passed, 3 skipped** (symlink not permitted on host; 2 opt-in live provider tests) |
| of which ML (`apps/ml/tests`) | 38 passed: 27 unit, 4 dataset downloader, 2 registry/inference/drift/host integration, 4 API (auth/RBAC/CSRF/scope/activation gates/audit), 1 real-engine chain |
| Vitest | 29 files, 507 passed (77 new ML) |
| `tsc --noEmit`, ESLint (`--max-warnings=0`) | PASS |
| `next build` | PASS (`/ml`, `/ml/models/[id]`, `/ml/inferences/[id]`) |
| Playwright (Chrome channel, isolated `agnobet_test` + Redis db 1) | **95 passed** (10 new ML: auth redirect, overview/registry vs API, admin form, inferences, anomalies, drift, TR/EN, not-found, no overflow at 375/768/1440 px) |
| Alembic 0007 on scratch DB: upgrade → downgrade (no `ml_*` left) → upgrade → `alembic check` | PASS |
| `docker compose config` | PASS |
| Training reproducibility (`agnobet-ml reproduce`, both models) | PASS, bit-identical |
| Regression: ingestion, detection, correlation, intelligence, auth/RBAC/CSRF | PASS (in the 567); route-inventory test extended with the ML routes and their allowed methods |

## 6. Security review

No pickle/joblib/eval; LightGBM text models only; per-file and combined
SHA-256 against manifest and registry; no upload endpoint; activation
admin+CSRF+audit+optimistic lock and refused by four gates (verified with a
tampered artifact); `ck_ml_model_active`; analyst scope on inferences and
anomalies (404); no paths/bytes in responses; no secrets in the diff; `data/`,
`.env*` git-ignored; no dataset or model files committed.

## 7. Graphify

`graphify update .` → 4 550 nodes, 15 071 edges, 152 communities (3A: 3 856
nodes). Runtime links Graphify cannot infer: registry rows ⇄ files in
`data/ml/models` (consistency by SHA-256), `ml_inferences.observation_id` →
`network_observations.id` (logical, no FK), `Settings.ml_models_dir` used by
the API only for re-hashing, CLI-only scheduling of `infer`/`drift`/`anomaly`.

## 8. Known limitations

* No active model possible: runtime evaluation on labelled in-domain traffic
  is not implemented; best model misses the PR-AUC gate.
* 2015 testbed data, academic licence; Fuzzers recall 0.33; counter features
  only.
* Bro/Zeek parity assumed for the bro model (UNSW PCAPs not downloaded).
* Host baseline and Isolation Forest comparison validated on synthetic
  benchmark only; no real-network anomaly rates.
* Inference/drift/anomaly are CLI-run, not scheduled workers.
* E2E admin activate/retire is covered by API integration and Vitest, not by
  Playwright (to avoid mutating the dev database).
