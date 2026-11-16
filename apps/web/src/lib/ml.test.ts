import { describe, expect, it } from "vitest";

import type { ApiCall, ApiResult, RequestFn } from "./api";
import {
  activateModel,
  buildAnomalyQuery,
  buildInferenceQuery,
  EMPTY_ANOMALY_FILTERS,
  EMPTY_INFERENCE_FILTERS,
  fmtInterval,
  fmtNum,
  fmtPercent,
  getDrift,
  getHealth,
  getInference,
  getModel,
  isModelId,
  isNotFound,
  isUnavailable,
  limitationsOf,
  listAnomalies,
  listEvaluations,
  listInferences,
  listModels,
  parseAnomalyPage,
  parseDriftReport,
  parseEvaluationList,
  parseHealth,
  parseInferenceDetail,
  parseInferencePage,
  parseModelDetail,
  parseModelItem,
  parseModelList,
  parseStatusResult,
  reasonValid,
  retireModel,
  worstDrift,
} from "./ml";
import {
  ANOM_ITEM_INSUFFICIENT,
  ANOM_ITEM_SHARED,
  ANOM_ITEM_SCORED,
  anomalyPage,
  DRIFT,
  EMPTY_DRIFT,
  EVALUATIONS,
  HEALTH,
  INF_DETAIL_ABSTAINED,
  INF_DETAIL_SCORED,
  INF_ITEM_ABSTAINED,
  INF_ITEM_SCORED,
  inferencePage,
  MODEL_DETAIL,
  MODEL_FAILED_ITEM,
  MODEL_VAL_ITEM,
  MODEL_VALIDATED,
  MODELS,
  STATUS_RESULT,
} from "./ml.fixtures";

/** A RequestFn that records calls and answers with `body` run through the caller's own parser. */
function recorder(body: unknown) {
  const calls: { path: string; init: ApiCall<unknown> }[] = [];
  const request: RequestFn = async <T,>(path: string, init: ApiCall<T>): Promise<ApiResult<T>> => {
    calls.push({ path, init: init as ApiCall<unknown> });
    const data = init.parse(body);
    return data === null ? { ok: false, failure: { kind: "malformed" } } : { ok: true, data };
  };
  return { calls, request };
}

describe("model parsing", () => {
  it("parses the registry list, keeping nulls as null", () => {
    const list = parseModelList(MODELS)!;
    expect(list).toHaveLength(2);
    expect(list[0]!.summary.pr_auc).toBe(0.9);
    expect(list[0]!.summary.bootstrap_95.pr_auc).toEqual([0.88, 0.92]);
    expect(list[1]!.summary.pr_auc).toBeNull();
    expect(list[1]!.summary.seed_pr_auc).toBeNull();
    expect(list[1]!.parity_status).toBeNull();
  });

  it("rejects an invalid status, a bad id and a malformed envelope", () => {
    expect(parseModelItem({ ...MODEL_VAL_ITEM, status: "deployed" })).toBeNull();
    expect(parseModelItem({ ...MODEL_VAL_ITEM, id: "../etc/passwd" })).toBeNull();
    expect(parseModelItem({ ...MODEL_VAL_ITEM, version_lock: "3" })).toBeNull();
    expect(parseModelItem({ ...MODEL_VAL_ITEM, research_only: undefined })).toBeNull();
    expect(parseModelList({ items: [MODEL_VAL_ITEM, { nope: 1 }] })).toBeNull();
    expect(parseModelList({})).toBeNull();
  });

  it("tolerates a missing or garbled summary without inventing numbers", () => {
    const m = parseModelItem({ ...MODEL_VAL_ITEM, summary: { pr_auc: "0.9", f1: Number.NaN, bootstrap_95: { f1: [1] } } })!;
    expect(m.summary.pr_auc).toBeNull();
    expect(m.summary.f1).toBeNull();
    expect(m.summary.bootstrap_95).toEqual({});
  });

  it("parses the detail: gates, sorted SHAP, blockers, events", () => {
    const d = parseModelDetail(MODEL_DETAIL)!;
    expect(d.calibration_method).toBe("isotonic");
    expect(d.gate_checks.test_pr_auc).toEqual({ value: 0.9, min: 0.8, max: null, pass: true });
    expect(d.mean_abs_shap.map((r) => r.feature)).toEqual(["resp_pkts", "duration", "orig_bytes"]);
    expect(d.activation_blockers).toEqual(["runtime_evaluation_missing"]);
    expect(d.events[0]).toMatchObject({ action: "register", reason: "fixture", to_status: "validated" });
    expect(d.thresholds.operating).toBe(0.6);
  });

  it("rejects a detail with a broken gate or event", () => {
    expect(parseModelDetail({ ...MODEL_DETAIL, gates: { checks: { x: { value: 1 } } } })).toBeNull();
    expect(parseModelDetail({ ...MODEL_DETAIL, events: [{ action: "x" }] })).toBeNull();
    expect(parseModelDetail({ ...MODEL_DETAIL, activation_blockers: [1] })).toBeNull();
    expect(parseModelDetail({ ...MODEL_DETAIL, limitations: { en: [] } })).toBeNull();
  });
});

describe("evaluations", () => {
  it("parses test metrics, reliability bins, categories and baselines", () => {
    const [test, baselines] = parseEvaluationList(EVALUATIONS)!;
    const op = test!.metrics.at.operating!;
    expect(op.confusion).toEqual({ tp: 70, fp: 20, fn: 30, tn: 180 });
    expect(op.attack).toEqual({ precision: 0.78, recall: 0.7, f1: 0.74 });
    expect(test!.metrics.reliability).toHaveLength(2);
    expect(test!.metrics.reliability[1]!.observed_rate).toBeNull();
    expect(test!.metrics.recall_by_category.map((c) => c.category)).toEqual(["Exploits", "none"]);
    expect(test!.metrics.recall_by_category[1]!.benign_specificity).toBe(0.9);
    expect(Object.keys(baselines!.metrics.baselines!)).toEqual(["majority_class", "rule_unanswered_flow", "single_feature_stump"]);
  });

  it("rejects an unknown split or malformed bins", () => {
    expect(parseEvaluationList({ items: [{ ...EVALUATIONS.items[0], split: "train" }] })).toBeNull();
    expect(parseEvaluationList({ items: [{ ...EVALUATIONS.items[0], metrics: { reliability: [{ bin_low: 0 }] } }] })).toBeNull();
    expect(parseEvaluationList({ items: "x" })).toBeNull();
  });
});

describe("health", () => {
  it("parses health and keeps ML signals as not implemented", () => {
    const h = parseHealth(HEALTH)!;
    expect(h.operational_inference).toBe("disabled");
    expect(h.signals_from_ml).toBe("not_implemented");
    expect(h.host_windows.anomalous).toBe(1);
    expect(limitationsOf(h.limitations, "en")[0]).toMatch(/Fixture/);
    expect(limitationsOf(h.limitations, "tr")[0]).toMatch(/Fikstür/);
  });

  it("rejects health that claims ML signals exist or has bad counts", () => {
    expect(parseHealth({ ...HEALTH, signals_from_ml: "implemented" })).toBeNull();
    expect(parseHealth({ ...HEALTH, models: { active: "1" } })).toBeNull();
    expect(parseHealth({ ...HEALTH, operational_inference: "maybe" })).toBeNull();
    expect(parseHealth(null)).toBeNull();
  });
});

describe("inferences", () => {
  it("parses scored and abstained rows (probability stays null when abstained)", () => {
    const page = parseInferencePage(inferencePage([INF_ITEM_SCORED, INF_ITEM_ABSTAINED]))!;
    expect(page.items[0]).toMatchObject({ probability: 0.73, above_threshold: true, outcome: "scored" });
    expect(page.items[1]).toMatchObject({ probability: null, above_threshold: null, reason: "missing_required", dst_port: null });
    expect(page.total).toBe(2);
  });

  it("rejects a bad outcome, a non-uuid id and a non-numeric probability", () => {
    expect(parseInferencePage(inferencePage([{ ...INF_ITEM_SCORED, outcome: "ok" }]))).toBeNull();
    expect(parseInferencePage(inferencePage([{ ...INF_ITEM_SCORED, id: "abc" }]))).toBeNull();
    expect(parseInferencePage(inferencePage([{ ...INF_ITEM_SCORED, probability: "0.7" }]))).toBeNull();
    expect(parseInferencePage({ items: [] })).toBeNull();
  });

  it("parses detail with explanation, OOD and missing features", () => {
    const d = parseInferenceDetail(INF_DETAIL_SCORED)!;
    expect(d.explanation!.top.map((c) => c.feature)).toEqual(["resp_pkts", "orig_bytes"]);
    expect(d.explanation!.base_value).toBe(-1.5);
    expect(d.ood_features).toEqual(["orig_bytes"]);
    expect(d.features.odd).toBeNull();
    const a = parseInferenceDetail(INF_DETAIL_ABSTAINED)!;
    expect(a.explanation).toBeNull();
    expect(a.missing_features).toEqual(["duration"]);
  });

  it("rejects a detail whose explanation is malformed", () => {
    expect(parseInferenceDetail({ ...INF_DETAIL_SCORED, explanation: { top: [{ feature: "x" }] } })).toBeNull();
    expect(parseInferenceDetail({ ...INF_DETAIL_SCORED, missing_features: [1] })).toBeNull();
  });
});

describe("drift and anomalies", () => {
  it("parses drift with null values and the overall status", () => {
    const d = parseDriftReport(DRIFT)!;
    expect(d.overall).toBe("alert");
    expect(d.items[2]).toMatchObject({ value: null, status: "insufficient_data" });
    expect(parseDriftReport(EMPTY_DRIFT)).toEqual({ items: [], overall: "insufficient_data" });
    expect(parseDriftReport({ ...DRIFT, overall: "red" })).toBeNull();
    expect(parseDriftReport({ items: [{ ...DRIFT.items[0], status: "bad" }], overall: "stable" })).toBeNull();
  });

  it("parses anomalies: deviations sorted by |z|, features blob excluded, states preserved", () => {
    const page = parseAnomalyPage(anomalyPage([ANOM_ITEM_SCORED, ANOM_ITEM_INSUFFICIENT, ANOM_ITEM_SHARED]))!;
    expect(page.items[0]!.deviations.map((d) => d.feature)).toEqual(["conn_count", "bytes"]);
    expect(page.items[0]!.deviations[1]).toMatchObject({ z: -4.2, value: 1, baseline_median: 500 });
    expect(page.items[1]).toMatchObject({ status: "insufficient_baseline", score: null, anomalous: false, deviations: [] });
    expect(page.items[2]!.status).toBe("excluded_shared");
  });

  it("rejects an unknown anomaly status or non-boolean flag", () => {
    expect(parseAnomalyPage(anomalyPage([{ ...ANOM_ITEM_SCORED, status: "weird" }]))).toBeNull();
    expect(parseAnomalyPage(anomalyPage([{ ...ANOM_ITEM_SCORED, anomalous: "yes" }]))).toBeNull();
  });

  it("worstDrift picks the most severe status", () => {
    expect(worstDrift([])).toBe("insufficient_data");
    expect(worstDrift(["stable", "warning"])).toBe("warning");
    expect(worstDrift(["alert", "stable", "warning"])).toBe("alert");
  });
});

describe("status result and helpers", () => {
  it("parses the activation result", () => {
    expect(parseStatusResult(STATUS_RESULT)).toEqual(STATUS_RESULT);
    expect(parseStatusResult({ ...STATUS_RESULT, status: "weird" })).toBeNull();
    expect(parseStatusResult({})).toBeNull();
  });

  it("formats numbers without inventing values", () => {
    expect(fmtNum(null)).toBe("—");
    expect(fmtNum(undefined)).toBe("—");
    expect(fmtNum(Number.NaN)).toBe("—");
    expect(fmtNum(0.5)).toBe("0.5000");
    expect(fmtNum(0)).toBe("0.0000");
    expect(fmtPercent(null)).toBe("—");
    expect(fmtPercent(0.1234)).toBe("12.34%");
    expect(fmtInterval(undefined)).toBe("—");
    expect(fmtInterval([0.1, 0.2])).toBe("0.1000 – 0.2000");
  });

  it("validates model ids and reasons", () => {
    expect(isModelId("unsw-lgbm-1")).toBe(true);
    expect(isModelId("UPPER")).toBe(false);
    expect(isModelId("a")).toBe(false);
    expect(isModelId("../x")).toBe(false);
    expect(isModelId("a".repeat(65))).toBe(false);
    expect(reasonValid("ab")).toBe(false);
    expect(reasonValid("  ab  ")).toBe(false);
    expect(reasonValid("abc")).toBe(true);
    expect(reasonValid("a".repeat(500))).toBe(true);
    expect(reasonValid("a".repeat(501))).toBe(false);
  });

  it("classifies failures", () => {
    expect(isNotFound({ kind: "api", status: 404, code: "not_found", retryAfter: null, fields: [] })).toBe(true);
    expect(isUnavailable({ kind: "api", status: 503, code: "ml_unavailable", retryAfter: null, fields: [] })).toBe(true);
    expect(isUnavailable({ kind: "network" })).toBe(false);
  });
});

describe("requests", () => {
  it("builds filter queries, dropping empty and invalid values", () => {
    expect(buildInferenceQuery(EMPTY_INFERENCE_FILTERS, 0)).toBe("limit=25&offset=0");
    expect(buildInferenceQuery({ model: MODEL_VALIDATED, outcome: "scored", above: "true", origin: "pcap_replay" }, 50)).toBe(
      `model_id=${MODEL_VALIDATED}&outcome=scored&above_threshold=true&origin=pcap_replay&limit=25&offset=50`,
    );
    expect(buildInferenceQuery({ ...EMPTY_INFERENCE_FILTERS, model: "../bad" }, 0)).toBe("limit=25&offset=0");
    expect(buildAnomalyQuery({ status: "scored", anomalous: "false", origin: "" }, 25)).toBe("status=scored&anomalous=false&limit=25&offset=25");
    expect(buildAnomalyQuery(EMPTY_ANOMALY_FILTERS, 0)).toBe("limit=25&offset=0");
  });

  it("calls the documented endpoints", async () => {
    const paths: string[] = [];
    const bodies: Record<string, unknown> = {
      "/api/v1/ml/health": HEALTH,
      "/api/v1/ml/models": MODELS,
      [`/api/v1/ml/models/${MODEL_VALIDATED}`]: MODEL_DETAIL,
      "/api/v1/ml/evaluations": EVALUATIONS,
      "/api/v1/ml/drift": DRIFT,
    };
    const request: RequestFn = async <T,>(path: string, init: ApiCall<T>): Promise<ApiResult<T>> => {
      paths.push(path);
      const data = init.parse(bodies[path.split("?")[0]!]);
      return data === null ? { ok: false, failure: { kind: "malformed" } } : { ok: true, data };
    };
    expect((await getHealth(request)).ok).toBe(true);
    expect((await listModels(request)).ok).toBe(true);
    expect((await getModel(request, MODEL_VALIDATED)).ok).toBe(true);
    expect((await listEvaluations(request, MODEL_VALIDATED)).ok).toBe(true);
    expect((await getDrift(request)).ok).toBe(true);
    expect(paths).toEqual([
      "/api/v1/ml/health",
      "/api/v1/ml/models",
      `/api/v1/ml/models/${MODEL_VALIDATED}`,
      `/api/v1/ml/evaluations?model_id=${MODEL_VALIDATED}`,
      "/api/v1/ml/drift",
    ]);
  });

  it("lists inferences/anomalies and reads one inference with an encoded id", async () => {
    const a = recorder(inferencePage([INF_ITEM_SCORED]));
    await listInferences(a.request, EMPTY_INFERENCE_FILTERS, 0);
    expect(a.calls[0]!.path).toBe("/api/v1/ml/inferences?limit=25&offset=0");
    const b = recorder(anomalyPage([ANOM_ITEM_SCORED]));
    await listAnomalies(b.request, EMPTY_ANOMALY_FILTERS, 25);
    expect(b.calls[0]!.path).toBe("/api/v1/ml/anomalies?limit=25&offset=25");
    const c = recorder(INF_DETAIL_SCORED);
    await getInference(c.request, "a/b");
    expect(c.calls[0]!.path).toBe("/api/v1/ml/inferences/a%2Fb");
  });

  it("POSTs activate/retire with a trimmed reason and the expected version (CSRF is added by the session client)", async () => {
    const r = recorder(STATUS_RESULT);
    await activateModel(r.request, MODEL_VALIDATED, "  gates verified by review  ", 3);
    await retireModel(r.request, MODEL_VALIDATED, "retired after drift alert", 4);
    expect(r.calls.map((c) => [c.path, c.init.method, c.init.body])).toEqual([
      [`/api/v1/ml/models/${MODEL_VALIDATED}/activate`, "POST", { reason: "gates verified by review", expected_version: 3 }],
      [`/api/v1/ml/models/${MODEL_VALIDATED}/retire`, "POST", { reason: "retired after drift alert", expected_version: 4 }],
    ]);
  });

  it("a malformed body becomes a malformed failure, never partial data", async () => {
    const r = recorder({ items: [{ id: 1 }] });
    const res = await listModels(r.request);
    expect(res).toEqual({ ok: false, failure: { kind: "malformed" } });
  });

  it("failed model fixture stays experimental with null metrics", () => {
    expect(parseModelItem(MODEL_FAILED_ITEM)!.summary.roc_auc).toBeNull();
  });
});
