/**
 * Machine-learning API client (Phase 3B).
 *
 * ML here is RESEARCH / SHADOW ONLY: a score is a calibrated probability from a
 * model trained on a 2015 research dataset, never a verdict, and ML never
 * creates signals, incidents or blocks. Every number shown in the UI comes from
 * these responses; nothing is computed or invented client-side. Parsers are
 * strict on the envelope (ids, statuses, counts) and tolerant of absent metric
 * values (rendered as "—"); a malformed envelope is rejected (null) so a broken
 * API shows an error state instead of partial or fabricated data.
 */
import type { ApiFailure, RequestFn } from "./api";
import { isUuid } from "./incidents";
import { bool, isRec, num, oneOf, str } from "./validate";

/** Where the observation came from (the ML API's own vocabulary, not the detection signal origin). */
export const ML_ORIGINS = ["live_capture", "pcap_replay", "lab_simulation"] as const;
export type MlOrigin = (typeof ML_ORIGINS)[number];
export const MODEL_STATUSES = ["experimental", "validated", "active", "retired", "failed"] as const;
export const DRIFT_STATUSES = ["stable", "warning", "alert", "insufficient_data"] as const;
export const INFERENCE_OUTCOMES = ["scored", "abstained", "error"] as const;
export const ANOMALY_STATUSES = ["scored", "insufficient_baseline", "excluded_shared"] as const;
export const EVAL_SPLITS = ["valid", "calib", "test", "test_novel", "baselines"] as const;
export const BASELINE_KEYS = ["majority_class", "rule_unanswered_flow", "single_feature_stump"] as const;
export const ABOVE_FILTERS = ["", "true", "false"] as const;
export const PAGE_SIZE = 25;
export const REASON_MIN = 3;
export const REASON_MAX = 500;

export type ModelStatus = (typeof MODEL_STATUSES)[number];
export type DriftStatus = (typeof DRIFT_STATUSES)[number];
export type InferenceOutcome = (typeof INFERENCE_OUTCOMES)[number];
export type AnomalyStatus = (typeof ANOMALY_STATUSES)[number];
export type EvalSplit = (typeof EVAL_SPLITS)[number];
export type AboveFilter = (typeof ABOVE_FILTERS)[number];

/** Model ids are slugs (`^[a-z0-9][a-z0-9.-]{1,63}$`); anything else is not a model. */
export const MODEL_ID = /^[a-z0-9][a-z0-9.-]{1,63}$/;
export const isModelId = (v: string): boolean => MODEL_ID.test(v);

// --------------------------------------------------------------------------- types

export interface Limitations {
  en: string[];
  tr: string[];
}

export interface Health {
  models: Record<string, number>;
  active_model: string | null;
  operational_inference: "enabled" | "disabled";
  operational_detail: string | null;
  research_inference_rows: number;
  abstained_rows: number;
  last_inference_at: string | null;
  explained_rows?: number | null;
  last_anomaly_at?: string | null;
  drift: Record<string, string>;
  host_windows: Record<string, number>;
  signals_from_ml: "not_implemented";
  limitations: Limitations;
}

export type Interval = [number, number];

export interface ModelSummary {
  test_rows: number | null;
  test_attack_share: number | null;
  pr_auc: number | null;
  roc_auc: number | null;
  brier: number | null;
  ece: number | null;
  operating_threshold: number | null;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  fpr: number | null;
  fnr: number | null;
  macro_f1: number | null;
  bootstrap_95: Record<string, Interval>;
  seed_pr_auc: { seeds: number[]; pr_auc: number[]; spread: number | null } | null;
  latency: Record<string, number>;
}

export interface ModelItem {
  id: string;
  kind: string;
  name: string;
  version: string;
  status: ModelStatus;
  status_reason: string | null;
  research_only: boolean;
  feature_schema: string;
  dataset_source: string | null;
  trained_at: string;
  registered_at: string;
  activated_at: string | null;
  artifact_sha256: string;
  summary: ModelSummary;
  parity_status: string | null;
  dataset_gates_passed: boolean;
  version_lock: number;
}

export interface GateCheck {
  value: number | string | null;
  min: number | null;
  max: number | null;
  pass: boolean;
}

export interface ModelEvent {
  occurred_at: string;
  actor_type: string;
  action: string;
  from_status: string | null;
  to_status: string | null;
  reason: string | null;
}

export interface ModelDetail extends ModelItem {
  dataset_sha256: string;
  config_version: string;
  calibration_method: string | null;
  thresholds: Record<string, number>;
  gate_checks: Record<string, GateCheck>;
  /** Features sorted by mean |SHAP| descending (as published by the server). */
  mean_abs_shap: { feature: string; value: number }[];
  explanation_method: string | null;
  activation_blockers: string[];
  artifact_verified?: boolean | null;
  has_visible_inferences?: boolean;
  artifact_files?: Record<string, string>;
  events: ModelEvent[];
  limitations: Limitations;
}

export interface Confusion {
  tp: number;
  fp: number;
  fn: number;
  tn: number;
}

export interface ThresholdEval {
  threshold: number | null;
  confusion: Confusion | null;
  macro_f1: number | null;
  fpr: number | null;
  fnr: number | null;
  attack: { precision: number | null; recall: number | null; f1: number | null } | null;
}

export interface ReliabilityBin {
  bin_low: number;
  bin_high: number;
  count: number;
  mean_predicted: number | null;
  observed_rate: number | null;
}

export interface CategoryRecall {
  category: string;
  support: number;
  recall: number | null;
  benign_specificity: number | null;
}

export interface EvaluationMetrics {
  attack_share: number | null;
  pr_auc: number | null;
  roc_auc: number | null;
  brier: number | null;
  ece: number | null;
  at: Record<string, ThresholdEval>;
  reliability: ReliabilityBin[];
  recall_by_category: CategoryRecall[];
  baselines: Record<string, ThresholdEval> | null;
}

export interface EvaluationItem {
  model_id: string;
  split: EvalSplit;
  rows: number;
  metrics: EvaluationMetrics;
  created_at: string;
}

export interface InferenceItem {
  id: string;
  model_id: string;
  observation_id: string;
  run_id: string;
  sensor_id: string;
  origin: MlOrigin;
  is_synthetic: boolean;
  src_ip: string;
  dst_ip: string;
  dst_port: number | null;
  observed_at: string;
  inferred_at: string;
  outcome: InferenceOutcome;
  reason: string | null;
  probability: number | null;
  above_threshold: boolean | null;
  research_only: boolean;
}

export interface Contribution {
  feature: string;
  value: number | string | null;
  contribution: number;
}

export interface Explanation {
  method: string | null;
  space: string | null;
  base_value: number | null;
  top: Contribution[];
}

export interface InferenceDetail extends InferenceItem {
  raw_score: number | null;
  calibrated: boolean;
  missing_features: string[];
  ood_features: string[];
  features: Record<string, number | string | boolean | null>;
  explanation: Explanation | null;
  explanation_status: string;
  feature_schema: string;
  model_artifact_sha256: string;
  model_version?: string | null;
  observation_linked?: boolean;
}

export interface DriftItem {
  model_id: string;
  origin: MlOrigin;
  computed_at: string;
  window_start: string;
  window_end: string;
  rows: number;
  metric: string;
  feature: string | null;
  value: number | null;
  warn: number | null;
  alert: number | null;
  status: DriftStatus;
}

export interface DriftReport {
  items: DriftItem[];
  overall: DriftStatus;
}

export interface Deviation {
  feature: string;
  z: number | null;
  value: number | null;
  baseline_median: number | null;
}

export interface AnomalyItem {
  id: string;
  scope: string;
  host: string;
  window_start: string;
  window_end: string;
  method: string;
  config_version: string;
  status: AnomalyStatus;
  score: number | null;
  anomalous: boolean;
  history_windows: number;
  deviations: Deviation[];
  origin: MlOrigin;
  is_synthetic: boolean;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface StatusResult {
  model_id: string;
  status: ModelStatus;
  version_lock: number;
}

// --------------------------------------------------------------------------- parsing

const nullableNum = (v: unknown): number | null => num(v);
const nullableStr = (v: unknown): string | null | undefined => (v === null || v === undefined ? null : typeof v === "string" ? v : undefined);
const strings = (v: unknown): string[] | null => (Array.isArray(v) && v.every((x) => typeof x === "string") ? (v as string[]) : null);
const allOk = <T>(list: (T | null)[]): list is T[] => list.every((x) => x !== null);

function countMap(v: unknown): Record<string, number> | null {
  if (!isRec(v)) return null;
  const out: Record<string, number> = {};
  for (const [k, n] of Object.entries(v)) {
    const parsed = num(n);
    if (parsed === null) return null;
    out[k] = parsed;
  }
  return out;
}

function stringMap(v: unknown): Record<string, string> | null {
  if (!isRec(v)) return null;
  const out: Record<string, string> = {};
  for (const [k, s] of Object.entries(v)) {
    if (typeof s !== "string") return null;
    out[k] = s;
  }
  return out;
}

/** Numbers only; non-numeric entries are dropped (metric blobs are loosely typed server-side). */
function numberMap(v: unknown): Record<string, number> {
  const out: Record<string, number> = {};
  if (!isRec(v)) return out;
  for (const [k, n] of Object.entries(v)) {
    const parsed = num(n);
    if (parsed !== null) out[k] = parsed;
  }
  return out;
}

const interval = (v: unknown): Interval | null => {
  if (!Array.isArray(v) || v.length !== 2) return null;
  const a = num(v[0]);
  const b = num(v[1]);
  return a === null || b === null ? null : [a, b];
};

export function parseLimitations(v: unknown): Limitations | null {
  if (!isRec(v)) return null;
  const en = strings(v.en);
  const tr = strings(v.tr);
  return en && tr ? { en, tr } : null;
}

export function parseHealth(v: unknown): Health | null {
  if (!isRec(v)) return null;
  const models = countMap(v.models);
  const host = countMap(v.host_windows);
  const drift = stringMap(v.drift);
  const limitations = parseLimitations(v.limitations);
  const active = nullableStr(v.active_model);
  const detail = nullableStr(v.operational_detail);
  const last = nullableStr(v.last_inference_at);
  const rows = num(v.research_inference_rows);
  const abstained = num(v.abstained_rows);
  const op = oneOf(v.operational_inference, ["enabled", "disabled"] as const);
  if (!models || !host || !drift || !limitations || active === undefined || detail === undefined || last === undefined) return null;
  if (rows === null || abstained === null || !op || v.signals_from_ml !== "not_implemented") return null;
  return {
    models, active_model: active, operational_inference: op, operational_detail: detail, research_inference_rows: rows,
    abstained_rows: abstained, last_inference_at: last, drift, host_windows: host, signals_from_ml: "not_implemented", limitations,
    explained_rows: nullableNum(v.explained_rows), last_anomaly_at: str(v.last_anomaly_at),
  };
}

function parseSummary(v: unknown): ModelSummary {
  const s = isRec(v) ? v : {};
  const boot: Record<string, Interval> = {};
  if (isRec(s.bootstrap_95)) {
    for (const [k, raw] of Object.entries(s.bootstrap_95)) {
      const i = interval(raw);
      if (i) boot[k] = i;
    }
  }
  let seeds: ModelSummary["seed_pr_auc"] = null;
  if (isRec(s.seed_pr_auc) && Array.isArray(s.seed_pr_auc.seeds) && Array.isArray(s.seed_pr_auc.pr_auc)) {
    seeds = {
      seeds: s.seed_pr_auc.seeds.filter((x): x is number => num(x) !== null),
      pr_auc: s.seed_pr_auc.pr_auc.filter((x): x is number => num(x) !== null),
      spread: nullableNum(s.seed_pr_auc.spread),
    };
  }
  return {
    test_rows: nullableNum(s.test_rows), test_attack_share: nullableNum(s.test_attack_share), pr_auc: nullableNum(s.pr_auc),
    roc_auc: nullableNum(s.roc_auc), brier: nullableNum(s.brier), ece: nullableNum(s.ece),
    operating_threshold: nullableNum(s.operating_threshold), precision: nullableNum(s.precision), recall: nullableNum(s.recall),
    f1: nullableNum(s.f1), fpr: nullableNum(s.fpr), fnr: nullableNum(s.fnr), macro_f1: nullableNum(s.macro_f1),
    bootstrap_95: boot, seed_pr_auc: seeds, latency: numberMap(s.latency),
  };
}

export function parseModelItem(v: unknown): ModelItem | null {
  if (!isRec(v)) return null;
  const id = str(v.id);
  const kind = str(v.kind);
  const name = str(v.name);
  const version = str(v.version);
  const status = oneOf(v.status, MODEL_STATUSES);
  const reason = nullableStr(v.status_reason);
  const research = bool(v.research_only);
  const schema = str(v.feature_schema);
  const source = nullableStr(v.dataset_source);
  const trained = str(v.trained_at);
  const registered = str(v.registered_at);
  const activated = nullableStr(v.activated_at);
  const sha = str(v.artifact_sha256);
  const parity = nullableStr(v.parity_status);
  const gates = bool(v.dataset_gates_passed);
  const lock = num(v.version_lock);
  if (id === null || !isModelId(id) || kind === null || name === null || version === null || !status || research === null) return null;
  if (schema === null || trained === null || registered === null || sha === null || gates === null || lock === null) return null;
  if ([reason, source, activated, parity].some((x) => x === undefined)) return null;
  return {
    id, kind, name, version, status, status_reason: reason ?? null, research_only: research, feature_schema: schema,
    dataset_source: source ?? null, trained_at: trained, registered_at: registered, activated_at: activated ?? null,
    artifact_sha256: sha, summary: parseSummary(v.summary), parity_status: parity ?? null, dataset_gates_passed: gates, version_lock: lock,
  };
}

export function parseModelList(v: unknown): ModelItem[] | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseModelItem);
  return allOk(items) ? items : null;
}

function parseGate(v: unknown): GateCheck | null {
  if (!isRec(v)) return null;
  const pass = bool(v.pass);
  if (pass === null) return null;
  const value = typeof v.value === "number" && Number.isFinite(v.value) ? v.value : typeof v.value === "string" ? v.value : null;
  return { value, min: nullableNum(v.min), max: nullableNum(v.max), pass };
}

function parseEvent(v: unknown): ModelEvent | null {
  if (!isRec(v)) return null;
  const at = str(v.occurred_at);
  const actor = str(v.actor_type);
  const action = str(v.action);
  const from = nullableStr(v.from_status);
  const to = nullableStr(v.to_status);
  if (at === null || actor === null || action === null || from === undefined || to === undefined) return null;
  const reason = isRec(v.details) ? (str(v.details.reason) ?? null) : null;
  return { occurred_at: at, actor_type: actor, action, from_status: from ?? null, to_status: to ?? null, reason };
}

export function parseModelDetail(v: unknown): ModelDetail | null {
  const base = parseModelItem(v);
  if (!base || !isRec(v)) return null;
  const datasetSha = str(v.dataset_sha256);
  const configVersion = str(v.config_version);
  const blockers = strings(v.activation_blockers);
  const limitations = parseLimitations(v.limitations);
  if (datasetSha === null || configVersion === null || !blockers || !limitations || !Array.isArray(v.events)) return null;
  const events = v.events.map(parseEvent);
  if (!allOk(events)) return null;

  const gateChecks: Record<string, GateCheck> = {};
  const rawChecks = isRec(v.gates) && isRec(v.gates.checks) ? v.gates.checks : {};
  for (const [k, raw] of Object.entries(rawChecks)) {
    const g = parseGate(raw);
    if (!g) return null;
    gateChecks[k] = g;
  }
  const expl = isRec(v.explanations) ? v.explanations : {};
  const shap = Object.entries(numberMap(expl.mean_abs_shap))
    .map(([feature, value]) => ({ feature, value }))
    .sort((a, b) => b.value - a.value);
  const calibration = isRec(v.calibration) ? v.calibration : {};
  return {
    ...base,
    dataset_sha256: datasetSha,
    config_version: configVersion,
    calibration_method: str(calibration.chosen),
    thresholds: numberMap(v.thresholds),
    gate_checks: gateChecks,
    mean_abs_shap: shap,
    explanation_method: str(expl.method),
    activation_blockers: blockers,
    artifact_verified: bool(v.artifact_verified),
    has_visible_inferences: v.has_visible_inferences === true,
    artifact_files: stringMap(v.artifact_files) ?? {},
    events,
    limitations,
  };
}

function parseThresholdEval(v: unknown): ThresholdEval | null {
  if (!isRec(v)) return null;
  let confusion: Confusion | null = null;
  if (isRec(v.confusion)) {
    const c = v.confusion;
    const tp = num(c.tp);
    const fp = num(c.fp);
    const fn = num(c.fn);
    const tn = num(c.tn);
    if (tp !== null && fp !== null && fn !== null && tn !== null) confusion = { tp, fp, fn, tn };
  }
  const per = isRec(v.per_class) && isRec(v.per_class.attack) ? v.per_class.attack : null;
  return {
    threshold: nullableNum(v.threshold),
    confusion,
    macro_f1: nullableNum(v.macro_f1),
    fpr: nullableNum(v.fpr),
    fnr: nullableNum(v.fnr),
    attack: per ? { precision: nullableNum(per.precision), recall: nullableNum(per.recall), f1: nullableNum(per.f1) } : null,
  };
}

function parseBin(v: unknown): ReliabilityBin | null {
  if (!isRec(v)) return null;
  const low = num(v.bin_low);
  const high = num(v.bin_high);
  const count = num(v.count);
  if (low === null || high === null || count === null) return null;
  return { bin_low: low, bin_high: high, count, mean_predicted: nullableNum(v.mean_predicted), observed_rate: nullableNum(v.observed_rate) };
}

export function parseEvaluationMetrics(v: unknown): EvaluationMetrics | null {
  if (!isRec(v)) return null;
  const at: Record<string, ThresholdEval> = {};
  if (isRec(v.at)) {
    for (const [k, raw] of Object.entries(v.at)) {
      const t = parseThresholdEval(raw);
      if (!t) return null;
      at[k] = t;
    }
  }
  const bins = Array.isArray(v.reliability) ? v.reliability.map(parseBin) : [];
  if (!allOk(bins)) return null;
  const categories: CategoryRecall[] = [];
  if (isRec(v.recall_by_category)) {
    for (const [category, raw] of Object.entries(v.recall_by_category)) {
      if (!isRec(raw)) return null;
      const support = num(raw.support);
      if (support === null) return null;
      categories.push({ category, support, recall: nullableNum(raw.recall), benign_specificity: nullableNum(raw.benign_specificity) });
    }
  }
  let baselines: Record<string, ThresholdEval> | null = null;
  if (isRec(v.baselines)) {
    baselines = {};
    for (const [k, raw] of Object.entries(v.baselines)) {
      const t = parseThresholdEval(raw);
      if (!t) return null;
      baselines[k] = t;
    }
  }
  return {
    attack_share: nullableNum(v.attack_share), pr_auc: nullableNum(v.pr_auc), roc_auc: nullableNum(v.roc_auc),
    brier: nullableNum(v.brier), ece: nullableNum(v.ece), at, reliability: bins, recall_by_category: categories, baselines,
  };
}

function parseEvaluation(v: unknown): EvaluationItem | null {
  if (!isRec(v)) return null;
  const id = str(v.model_id);
  const split = oneOf(v.split, EVAL_SPLITS);
  const rows = num(v.rows);
  const created = str(v.created_at);
  const metrics = parseEvaluationMetrics(v.metrics);
  if (id === null || !split || rows === null || created === null || !metrics) return null;
  return { model_id: id, split, rows, metrics, created_at: created };
}

export function parseEvaluationList(v: unknown): EvaluationItem[] | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseEvaluation);
  return allOk(items) ? items : null;
}

export function parseInferenceItem(v: unknown): InferenceItem | null {
  if (!isRec(v)) return null;
  const id = str(v.id);
  const model = str(v.model_id);
  const obs = str(v.observation_id);
  const run = str(v.run_id);
  const sensor = str(v.sensor_id);
  const origin = oneOf(v.origin, ML_ORIGINS);
  const synthetic = bool(v.is_synthetic);
  const src = str(v.src_ip);
  const dst = str(v.dst_ip);
  const observed = str(v.observed_at);
  const inferred = str(v.inferred_at);
  const outcome = oneOf(v.outcome, INFERENCE_OUTCOMES);
  const reason = nullableStr(v.reason);
  const above = v.above_threshold === null || v.above_threshold === undefined ? null : bool(v.above_threshold);
  const research = bool(v.research_only);
  const port = v.dst_port === null || v.dst_port === undefined ? null : num(v.dst_port);
  const prob = v.probability === null || v.probability === undefined ? null : num(v.probability);
  if (id === null || !isUuid(id) || model === null || obs === null || run === null || sensor === null || !origin || synthetic === null) return null;
  if (src === null || dst === null || observed === null || inferred === null || !outcome || reason === undefined || research === null) return null;
  if ((v.above_threshold != null && above === null) || (v.dst_port != null && port === null) || (v.probability != null && prob === null)) return null;
  return {
    id, model_id: model, observation_id: obs, run_id: run, sensor_id: sensor, origin, is_synthetic: synthetic, src_ip: src, dst_ip: dst,
    dst_port: port, observed_at: observed, inferred_at: inferred, outcome, reason: reason ?? null, probability: prob, above_threshold: above,
    research_only: research,
  };
}

function parseContribution(v: unknown): Contribution | null {
  if (!isRec(v)) return null;
  const feature = str(v.feature);
  const contribution = num(v.contribution);
  if (feature === null || contribution === null) return null;
  const value = typeof v.value === "number" && Number.isFinite(v.value) ? v.value : typeof v.value === "string" ? v.value : null;
  return { feature, value, contribution };
}

function parseExplanation(v: unknown): Explanation | null | undefined {
  if (v === null || v === undefined) return null;
  if (!isRec(v) || !Array.isArray(v.top)) return undefined;
  const top = v.top.map(parseContribution);
  if (!allOk(top)) return undefined;
  return { method: str(v.method), space: str(v.space), base_value: nullableNum(v.base_value), top };
}

export function parseInferenceDetail(v: unknown): InferenceDetail | null {
  const base = parseInferenceItem(v);
  if (!base || !isRec(v)) return null;
  const missing = strings(v.missing_features);
  const ood = strings(v.ood_features);
  const calibrated = bool(v.calibrated);
  const status = str(v.explanation_status);
  const schema = str(v.feature_schema);
  const sha = str(v.model_artifact_sha256);
  const explanation = parseExplanation(v.explanation);
  if (!missing || !ood || calibrated === null || status === null || schema === null || sha === null || explanation === undefined) return null;
  if (!isRec(v.features)) return null;
  const features: InferenceDetail["features"] = {};
  for (const [k, raw] of Object.entries(v.features)) {
    features[k] = typeof raw === "number" || typeof raw === "string" || typeof raw === "boolean" ? raw : null;
  }
  const rawScore = v.raw_score === null || v.raw_score === undefined ? null : num(v.raw_score);
  return {
    ...base, raw_score: rawScore, calibrated, missing_features: missing, ood_features: ood, features, explanation,
    explanation_status: status, feature_schema: schema, model_artifact_sha256: sha,
    model_version: str(v.model_version), observation_linked: v.observation_linked === true,
  };
}

function parsePage<T>(v: unknown, parseItem: (x: unknown) => T | null): Page<T> | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseItem);
  const total = num(v.total);
  const limit = num(v.limit);
  const offset = num(v.offset);
  if (!allOk(items) || total === null || limit === null || offset === null) return null;
  return { items, total, limit, offset };
}

export const parseInferencePage = (v: unknown) => parsePage(v, parseInferenceItem);

function parseDriftItem(v: unknown): DriftItem | null {
  if (!isRec(v)) return null;
  const model = str(v.model_id);
  const origin = oneOf(v.origin, ML_ORIGINS);
  const computed = str(v.computed_at);
  const ws = str(v.window_start);
  const we = str(v.window_end);
  const rows = num(v.rows);
  const metric = str(v.metric);
  const feature = nullableStr(v.feature);
  const status = oneOf(v.status, DRIFT_STATUSES);
  if (model === null || !origin || computed === null || ws === null || we === null || rows === null || metric === null || feature === undefined || !status) return null;
  return {
    model_id: model, origin, computed_at: computed, window_start: ws, window_end: we, rows, metric, feature: feature ?? null,
    value: nullableNum(v.value), warn: nullableNum(v.warn), alert: nullableNum(v.alert), status,
  };
}

export function parseDriftReport(v: unknown): DriftReport | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseDriftItem);
  const overall = oneOf(v.overall, DRIFT_STATUSES);
  return allOk(items) && overall ? { items, overall } : null;
}

function parseAnomaly(v: unknown): AnomalyItem | null {
  if (!isRec(v)) return null;
  const id = str(v.id);
  const scope = str(v.scope);
  const host = str(v.host);
  const ws = str(v.window_start);
  const we = str(v.window_end);
  const method = str(v.method);
  const cfg = str(v.config_version);
  const status = oneOf(v.status, ANOMALY_STATUSES);
  const anomalous = bool(v.anomalous);
  const history = num(v.history_windows);
  const origin = oneOf(v.origin, ML_ORIGINS);
  const synthetic = bool(v.is_synthetic);
  const score = v.score === null || v.score === undefined ? null : num(v.score);
  if (id === null || !isUuid(id) || scope === null || host === null || ws === null || we === null || method === null || cfg === null) return null;
  if (!status || anomalous === null || history === null || !origin || synthetic === null || (v.score != null && score === null)) return null;
  const deviations: Deviation[] = [];
  if (isRec(v.deviations)) {
    for (const [feature, raw] of Object.entries(v.deviations)) {
      if (feature === "features" || !isRec(raw)) continue;
      deviations.push({ feature, z: nullableNum(raw.z), value: nullableNum(raw.value), baseline_median: nullableNum(raw.baseline_median) });
    }
  }
  deviations.sort((a, b) => Math.abs(b.z ?? 0) - Math.abs(a.z ?? 0));
  return { id, scope, host, window_start: ws, window_end: we, method, config_version: cfg, status, score, anomalous, history_windows: history, deviations, origin, is_synthetic: synthetic };
}

export const parseAnomalyPage = (v: unknown) => parsePage(v, parseAnomaly);

export function parseStatusResult(v: unknown): StatusResult | null {
  if (!isRec(v)) return null;
  const id = str(v.model_id);
  const status = oneOf(v.status, MODEL_STATUSES);
  const lock = num(v.version_lock);
  return id !== null && status && lock !== null ? { model_id: id, status, version_lock: lock } : null;
}

// --------------------------------------------------------------------------- requests

export interface InferenceFilters {
  model: string;
  outcome: "" | InferenceOutcome;
  above: AboveFilter;
  origin: "" | MlOrigin;
}
export interface AnomalyFilters {
  status: "" | AnomalyStatus;
  anomalous: AboveFilter;
  origin: "" | MlOrigin;
}

export const EMPTY_INFERENCE_FILTERS: InferenceFilters = { model: "", outcome: "", above: "", origin: "" };
export const EMPTY_ANOMALY_FILTERS: AnomalyFilters = { status: "", anomalous: "", origin: "" };
export const isInferenceFiltered = (f: InferenceFilters): boolean => Object.values(f).some((v) => v !== "");
export const isAnomalyFiltered = (f: AnomalyFilters): boolean => Object.values(f).some((v) => v !== "");

export function buildInferenceQuery(f: InferenceFilters, offset: number, limit = PAGE_SIZE): string {
  const p = new URLSearchParams();
  if (f.model && isModelId(f.model)) p.set("model_id", f.model);
  if (f.outcome) p.set("outcome", f.outcome);
  if (f.above) p.set("above_threshold", f.above);
  if (f.origin) p.set("origin", f.origin);
  p.set("limit", String(limit));
  p.set("offset", String(offset));
  return p.toString();
}

export function buildAnomalyQuery(f: AnomalyFilters, offset: number, limit = PAGE_SIZE): string {
  const p = new URLSearchParams();
  if (f.status) p.set("status", f.status);
  if (f.anomalous) p.set("anomalous", f.anomalous);
  if (f.origin) p.set("origin", f.origin);
  p.set("limit", String(limit));
  p.set("offset", String(offset));
  return p.toString();
}

const BASE = "/api/v1/ml";
const withSignal = (signal?: AbortSignal) => (signal ? { signal } : {});

export const getHealth = (request: RequestFn, signal?: AbortSignal) => request(`${BASE}/health`, { parse: parseHealth, ...withSignal(signal) });
export const listModels = (request: RequestFn, signal?: AbortSignal) => request(`${BASE}/models`, { parse: parseModelList, ...withSignal(signal) });
export const getModel = (request: RequestFn, id: string, signal?: AbortSignal) =>
  request(`${BASE}/models/${encodeURIComponent(id)}`, { parse: parseModelDetail, ...withSignal(signal) });
export const listEvaluations = (request: RequestFn, modelId: string, signal?: AbortSignal) =>
  request(`${BASE}/evaluations?${new URLSearchParams({ model_id: modelId }).toString()}`, { parse: parseEvaluationList, ...withSignal(signal) });
export const listInferences = (request: RequestFn, f: InferenceFilters, offset: number, signal?: AbortSignal) =>
  request(`${BASE}/inferences?${buildInferenceQuery(f, offset)}`, { parse: parseInferencePage, ...withSignal(signal) });
export const inferencesForObservation = (request: RequestFn, id: string, signal: AbortSignal) =>
  request(`${BASE}/inferences?${new URLSearchParams({ observation_id: id, limit: "5" })}`, { parse: parseInferencePage, signal });
export const getInference = (request: RequestFn, id: string, signal?: AbortSignal) =>
  request(`${BASE}/inferences/${encodeURIComponent(id)}`, { parse: parseInferenceDetail, ...withSignal(signal) });
export const getDrift = (request: RequestFn, signal?: AbortSignal) => request(`${BASE}/drift`, { parse: parseDriftReport, ...withSignal(signal) });
export const listAnomalies = (request: RequestFn, f: AnomalyFilters, offset: number, signal?: AbortSignal) =>
  request(`${BASE}/anomalies?${buildAnomalyQuery(f, offset)}`, { parse: parseAnomalyPage, ...withSignal(signal) });

/** Admin only; the session `request` adds the CSRF header. `reason` is trimmed. */
const change = (request: RequestFn, id: string, action: "activate" | "retire", reason: string, expectedVersion: number) =>
  request(`${BASE}/models/${encodeURIComponent(id)}/${action}`, {
    method: "POST",
    body: { reason: reason.trim(), expected_version: expectedVersion },
    parse: parseStatusResult,
  });
export const activateModel = (request: RequestFn, id: string, reason: string, expectedVersion: number) => change(request, id, "activate", reason, expectedVersion);
export const retireModel = (request: RequestFn, id: string, reason: string, expectedVersion: number) => change(request, id, "retire", reason, expectedVersion);

// --------------------------------------------------------------------------- helpers

export const isNotFound = (f: ApiFailure): boolean => f.kind === "api" && f.status === 404;
export const isUnavailable = (f: ApiFailure): boolean => f.kind === "api" && f.status === 503;

/** `true` when the reason has an acceptable length once trimmed (the server enforces 3–500). */
export const reasonValid = (reason: string): boolean => {
  const n = reason.trim().length;
  return n >= REASON_MIN && n <= REASON_MAX;
};

export const limitationsOf = (l: Limitations, locale: string): string[] => (locale === "en" ? l.en : l.tr);

/** Number or the empty marker; never rounds a missing value into a number. */
export function fmtNum(value: number | null | undefined, digits = 4, empty = "—"): string {
  return value === null || value === undefined || !Number.isFinite(value) ? empty : value.toFixed(digits);
}

export function fmtPercent(value: number | null | undefined, digits = 2, empty = "—"): string {
  return value === null || value === undefined || !Number.isFinite(value) ? empty : `${(value * 100).toFixed(digits)}%`;
}

export function fmtInterval(i: Interval | undefined, digits = 4, empty = "—"): string {
  return i ? `${i[0].toFixed(digits)} – ${i[1].toFixed(digits)}` : empty;
}

/** Overall drift across a status map ("model/origin" -> status): the worst one wins. */
export function worstDrift(statuses: string[]): DriftStatus {
  const rank: Record<string, number> = { insufficient_data: 0, stable: 1, warning: 2, alert: 3 };
  let worst: DriftStatus = "insufficient_data";
  for (const s of statuses) {
    if ((rank[s] ?? 0) > rank[worst]!) worst = s as DriftStatus;
  }
  return worst;
}
