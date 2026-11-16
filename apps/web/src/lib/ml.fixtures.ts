/**
 * TEST FIXTURES ONLY (unit tests). Every number below is an arbitrary value
 * invented to exercise parsing and rendering; none of it is a real model
 * result and none of it is ever imported by production code.
 */
export const SHA = "d2c1b0a9f8e7d6c5b4a39281706f5e4d3c2b1a0f9e8d7c6b5a49382716f5e4d3";
export const MODEL_VALIDATED = "unsw-lgbm-fixture-1";
export const MODEL_ACTIVE = "unsw-lgbm-fixture-0";
export const MODEL_FAILED = "unsw-lgbm-fixture-bad";
export const INF_SCORED = "11111111-aaaa-4aaa-8aaa-111111111111";
export const INF_ABSTAINED = "22222222-bbbb-4bbb-8bbb-222222222222";
export const ANOM_SCORED = "33333333-cccc-4ccc-8ccc-333333333333";
export const ANOM_INSUFFICIENT = "44444444-dddd-4ddd-8ddd-444444444444";
export const ANOM_SHARED = "55555555-eeee-4eee-8eee-555555555555";
const RUN = "66666666-ffff-4fff-8fff-666666666666";
const SENSOR = "77777777-1111-4111-8111-777777777777";
const OBS = "88888888-2222-4222-8222-888888888888";

export const LIMITATIONS = {
  en: ["Fixture limitation one.", "Fixture limitation two."],
  tr: ["Fikstür kısıtı bir.", "Fikstür kısıtı iki."],
};

export const HEALTH = {
  models: { experimental: 1, validated: 1, active: 0, retired: 0, failed: 1 },
  active_model: null,
  operational_inference: "disabled",
  operational_detail: "no_active_model",
  research_inference_rows: 12,
  abstained_rows: 3,
  last_inference_at: "2026-11-15T10:00:00Z",
  drift: { [`${MODEL_VALIDATED}/pcap_replay`]: "warning" },
  host_windows: { scored: 4, insufficient_baseline: 2, anomalous: 1 },
  signals_from_ml: "not_implemented",
  limitations: LIMITATIONS,
};

export const EMPTY_HEALTH = {
  ...HEALTH,
  models: { experimental: 0, validated: 0, active: 0, retired: 0, failed: 0 },
  research_inference_rows: 0,
  abstained_rows: 0,
  last_inference_at: null,
  drift: {},
  host_windows: {},
};

const SUMMARY = {
  test_rows: 1000,
  test_attack_share: 0.25,
  pr_auc: 0.9,
  roc_auc: 0.95,
  brier: 0.05,
  ece: 0.02,
  operating_threshold: 0.6,
  precision: 0.8,
  recall: 0.7,
  f1: 0.75,
  fpr: 0.1,
  fnr: 0.3,
  macro_f1: 0.77,
  bootstrap_95: { pr_auc: [0.88, 0.92], f1: [0.7, 0.8], precision: [0.75, 0.85], recall: [0.65, 0.75] },
  seed_pr_auc: { seeds: [1, 2], pr_auc: [0.89, 0.9], spread: 0.01 },
  latency: { single_row_ms_p50: 0.4, batch_rows_per_s: 50000 },
};

export const MODEL_VAL_ITEM = {
  id: MODEL_VALIDATED,
  kind: "classifier",
  name: "Fixture classifier",
  version: "cfg-1",
  status: "validated",
  status_reason: null,
  research_only: true,
  feature_schema: "zeek-conn-v1",
  dataset_source: "unsw-nb15",
  trained_at: "2026-11-10T10:00:00Z",
  registered_at: "2026-11-10T11:00:00Z",
  activated_at: null,
  artifact_sha256: SHA,
  summary: SUMMARY,
  parity_status: "by_construction",
  dataset_gates_passed: true,
  version_lock: 3,
};

export const MODEL_FAILED_ITEM = {
  ...MODEL_VAL_ITEM,
  id: MODEL_FAILED,
  name: "Fixture failing classifier",
  status: "experimental",
  status_reason: "dataset gates not met: test_pr_auc",
  parity_status: null,
  dataset_gates_passed: false,
  summary: { ...SUMMARY, pr_auc: null, roc_auc: null, bootstrap_95: {}, seed_pr_auc: null },
  version_lock: 1,
};

export const MODEL_ACTIVE_ITEM = { ...MODEL_VAL_ITEM, id: MODEL_ACTIVE, status: "active", research_only: false, activated_at: "2026-11-12T10:00:00Z" };

export const MODELS = { items: [MODEL_VAL_ITEM, MODEL_FAILED_ITEM] };

const EVENT = { occurred_at: "2026-11-10T11:00:00Z", actor_type: "system", action: "register", from_status: null, to_status: "validated", details: { reason: "fixture" } };

export const MODEL_DETAIL = {
  ...MODEL_VAL_ITEM,
  dataset: { source: "unsw-nb15" },
  dataset_sha256: SHA,
  config_version: "cfg-1",
  config_sha256: SHA,
  artifact_files: { "model.txt": SHA },
  calibration: { chosen: "isotonic" },
  thresholds: { max_f1: 0.5, high_precision: 0.8, operating: 0.6 },
  parity: { status: "by_construction" },
  gates: {
    dataset_gates_passed: true,
    checks: {
      test_pr_auc: { value: 0.9, min: 0.8, pass: true },
      test_fpr_at_operating: { value: 0.1, max: 0.2, pass: true },
      feature_parity: { value: "by_construction", pass: true },
    },
  },
  explanations: { method: "treeshap fixture", mean_abs_shap: { resp_pkts: 0.4, orig_bytes: 0.1, duration: 0.25 } },
  runtime_evaluation: null,
  activation_blockers: ["runtime_evaluation_missing"],
  events: [EVENT],
  limitations: LIMITATIONS,
};

export const MODEL_DETAIL_BLOCKED = { ...MODEL_DETAIL, activation_blockers: ["runtime_evaluation_missing", "artifact_integrity_failed"] };
export const MODEL_DETAIL_READY = { ...MODEL_DETAIL, activation_blockers: [] };
export const MODEL_DETAIL_ACTIVE = { ...MODEL_DETAIL, ...MODEL_ACTIVE_ITEM, activation_blockers: [] };
export const MODEL_DETAIL_FAILED = {
  ...MODEL_DETAIL,
  ...MODEL_FAILED_ITEM,
  gates: { dataset_gates_passed: false, checks: { test_pr_auc: { value: 0.5, min: 0.8, pass: false } } },
  explanations: {},
  activation_blockers: ["model_not_validated", "dataset_gates_failed"],
};

const AT = {
  threshold: 0.6,
  confusion: { tp: 70, fp: 20, fn: 30, tn: 180 },
  per_class: { attack: { precision: 0.78, recall: 0.7, f1: 0.74, support: 100 }, benign: { precision: 0.86, recall: 0.9, f1: 0.88, support: 200 } },
  macro_f1: 0.81,
  fpr: 0.1,
  fnr: 0.3,
};

export const EVAL_TEST = {
  model_id: MODEL_VALIDATED,
  split: "test",
  rows: 1000,
  metrics: {
    attack_share: 0.25,
    pr_auc: 0.9,
    roc_auc: 0.95,
    brier: 0.05,
    ece: 0.02,
    at: { operating: AT },
    reliability: [
      { bin_low: 0, bin_high: 0.5, count: 600, mean_predicted: 0.1, observed_rate: 0.12 },
      { bin_low: 0.5, bin_high: 1, count: 400, mean_predicted: 0.8, observed_rate: null },
    ],
    recall_by_category: { Exploits: { support: 50, recall: 0.8 }, none: { support: 200, benign_specificity: 0.9 } },
  },
  created_at: "2026-11-10T11:00:00Z",
};

export const EVAL_BASELINES = {
  model_id: MODEL_VALIDATED,
  split: "baselines",
  rows: 1000,
  metrics: {
    baselines: {
      majority_class: { ...AT, macro_f1: 0.4, fpr: 0 },
      rule_unanswered_flow: { ...AT, macro_f1: 0.5, fpr: 0.2 },
      single_feature_stump: { ...AT, macro_f1: 0.6, fpr: 0.15, rule: "resp_pkts <= 0 (fitted on train)" },
    },
  },
  created_at: "2026-11-10T11:00:00Z",
};

export const EVALUATIONS = { items: [EVAL_TEST, EVAL_BASELINES] };

const INF_BASE = {
  model_id: MODEL_VALIDATED,
  observation_id: OBS,
  run_id: RUN,
  sensor_id: SENSOR,
  origin: "pcap_replay",
  is_synthetic: false,
  src_ip: "192.0.2.10",
  dst_ip: "198.51.100.7",
  dst_port: 443,
  observed_at: "2026-11-15T09:00:00Z",
  inferred_at: "2026-11-15T09:05:00Z",
  research_only: true,
};

export const INF_ITEM_SCORED = { ...INF_BASE, id: INF_SCORED, outcome: "scored", reason: null, probability: 0.73, above_threshold: true };
export const INF_ITEM_ABSTAINED = { ...INF_BASE, id: INF_ABSTAINED, dst_port: null, outcome: "abstained", reason: "missing_required", probability: null, above_threshold: null };
export const inferencePage = (items: unknown[], total = items.length, offset = 0) => ({ items, total, limit: 25, offset });

export const INF_DETAIL_SCORED = {
  ...INF_ITEM_SCORED,
  raw_score: 1.2,
  calibrated: true,
  missing_features: [],
  ood_features: ["orig_bytes"],
  features: { resp_pkts: 4, orig_bytes: 99999, proto: "tcp", has_x: true, odd: null },
  explanation: {
    method: "lightgbm TreeSHAP fixture",
    space: "raw_margin",
    base_value: -1.5,
    top: [
      { feature: "resp_pkts", value: 4, contribution: 0.9 },
      { feature: "orig_bytes", value: 99999, contribution: -0.3 },
    ],
  },
  explanation_status: "computed",
  feature_schema: "zeek-conn-v1",
  model_artifact_sha256: SHA,
};

export const INF_DETAIL_ABSTAINED = {
  ...INF_ITEM_ABSTAINED,
  raw_score: null,
  calibrated: false,
  missing_features: ["duration"],
  ood_features: [],
  features: { resp_pkts: null },
  explanation: null,
  explanation_status: "not_applicable",
  feature_schema: "zeek-conn-v1",
  model_artifact_sha256: SHA,
};

const DRIFT_BASE = {
  model_id: MODEL_VALIDATED,
  origin: "pcap_replay",
  computed_at: "2026-11-15T10:00:00Z",
  window_start: "2026-11-14T10:00:00Z",
  window_end: "2026-11-15T10:00:00Z",
  rows: 200,
};
export const DRIFT = {
  items: [
    { ...DRIFT_BASE, metric: "psi", feature: "resp_pkts", value: 0.3, warn: 0.1, alert: 0.25, status: "alert" },
    { ...DRIFT_BASE, metric: "psi_score", feature: null, value: 0.15, warn: 0.1, alert: 0.25, status: "warning" },
    { ...DRIFT_BASE, metric: "abstention_rate", feature: null, value: null, warn: null, alert: null, status: "insufficient_data" },
  ],
  overall: "alert",
};
export const EMPTY_DRIFT = { items: [], overall: "insufficient_data" };

const ANOM_BASE = {
  scope: "host",
  host: "192.0.2.10",
  window_start: "2026-11-15T09:00:00Z",
  window_end: "2026-11-15T09:05:00Z",
  method: "robust_z",
  config_version: "cfg-1",
  history_windows: 20,
  origin: "pcap_replay",
  is_synthetic: false,
};
export const ANOM_ITEM_SCORED = {
  ...ANOM_BASE,
  id: ANOM_SCORED,
  status: "scored",
  score: 7.5,
  anomalous: true,
  deviations: { conn_count: { z: 7.5, value: 900, baseline_median: 40 }, bytes: { z: -4.2, value: 1, baseline_median: 500 }, features: { conn_count: 900 } },
};
export const ANOM_ITEM_INSUFFICIENT = { ...ANOM_BASE, id: ANOM_INSUFFICIENT, host: "192.0.2.11", status: "insufficient_baseline", score: null, anomalous: false, history_windows: 2, deviations: { features: {} } };
export const ANOM_ITEM_SHARED = { ...ANOM_BASE, id: ANOM_SHARED, host: "192.0.2.12", status: "excluded_shared", score: null, anomalous: false, deviations: {} };
export const anomalyPage = (items: unknown[], total = items.length, offset = 0) => ({ items, total, limit: 25, offset });

export const STATUS_RESULT = { model_id: MODEL_VALIDATED, status: "active", version_lock: 4 };
