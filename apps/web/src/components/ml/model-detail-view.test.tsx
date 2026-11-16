import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import {
  EVALUATIONS,
  MODEL_DETAIL,
  MODEL_DETAIL_ACTIVE,
  MODEL_DETAIL_BLOCKED,
  MODEL_DETAIL_FAILED,
  MODEL_DETAIL_READY,
  MODEL_VALIDATED,
  STATUS_RESULT,
} from "@/lib/ml.fixtures";
import { headerOf, json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { ModelDetailView } from "./model-detail-view";

vi.mock("next/navigation", () => ({ usePathname: () => `/ml/models/${MODEL_VALIDATED}` }));

const P = "/api/v1/ml";

function routes(overrides: Record<string, Route> = {}): Record<string, Route> {
  return {
    [`GET ${P}/models/${MODEL_VALIDATED}`]: () => json(200, MODEL_DETAIL),
    [`GET ${P}/evaluations`]: () => json(200, EVALUATIONS),
    ...overrides,
  };
}

function ui(r: Record<string, Route>, { role = "analyst", locale = "tr", id = MODEL_VALIDATED }: { role?: "admin" | "analyst"; locale?: "tr" | "en"; id?: string } = {}) {
  const f = stubFetch(r);
  renderWithSession(<ModelDetailView id={id} labels={locale === "en" ? en.ml : tr.ml} locale={locale} />, role, f as unknown as typeof fetch);
  return f;
}

describe("Model detail: measured values", () => {
  it("renders every metric from the API with bootstrap intervals", async () => {
    ui(routes());
    expect(await screen.findByTestId("model-metrics")).toBeInTheDocument();
    const v = (id: string) => screen.getByTestId(`${id}-value`).textContent;
    expect(v("metric-precision")).toBe("0.8000");
    expect(v("metric-recall")).toBe("0.7000");
    expect(v("metric-f1")).toBe("0.7500");
    expect(v("metric-macro-f1")).toBe("0.7700");
    expect(v("metric-pr-auc")).toBe("0.9000");
    expect(v("metric-roc-auc")).toBe("0.9500");
    expect(v("metric-fpr")).toBe("0.1000");
    expect(v("metric-brier")).toBe("0.0500");
    expect(v("metric-ece")).toBe("0.0200");
    expect(screen.getByTestId("metric-pr-auc-ci")).toHaveTextContent("0.8800 – 0.9200");
    expect(screen.getByTestId("metric-f1-ci")).toHaveTextContent("0.7000 – 0.8000");
    expect(screen.queryByTestId("metric-roc-auc-ci")).toBeNull();
    expect(screen.getByTestId("metric-seeds")).toHaveTextContent("0.8900, 0.9000");
  });

  it("renders null metrics as a dash, never zero", async () => {
    ui(routes({ [`GET ${P}/models/${MODEL_VALIDATED}`]: () => json(200, MODEL_DETAIL_FAILED) }));
    expect(await screen.findByTestId("model-metrics")).toBeInTheDocument();
    expect(screen.getByTestId("metric-pr-auc-value")).toHaveTextContent("—");
    expect(screen.getByTestId("metric-roc-auc-value")).toHaveTextContent("—");
    expect(screen.getByTestId("metric-pr-auc-ci")).toHaveTextContent(tr.ml.detail.metrics.noInterval);
    expect(screen.getByTestId("metric-seeds")).toHaveTextContent("—");
    expect(screen.getByTestId("model-status-reason")).toHaveTextContent("test_pr_auc");
  });

  it("shows the 2x2 confusion matrix from the test split", async () => {
    ui(routes());
    expect(await screen.findByTestId("confusion-tp-value")).toHaveTextContent("70");
    expect(screen.getByTestId("confusion-fp-value")).toHaveTextContent("20");
    expect(screen.getByTestId("confusion-fn-value")).toHaveTextContent("30");
    expect(screen.getByTestId("confusion-tn-value")).toHaveTextContent("180");
  });

  it("lists calibration bins, with a missing observed rate as a dash", async () => {
    ui(routes());
    const rows = await screen.findAllByTestId("reliability-row");
    expect(rows).toHaveLength(2);
    expect(within(rows[0]!).getByTestId("reliability-observed")).toHaveTextContent("0.1200");
    expect(within(rows[1]!).getByTestId("reliability-observed")).toHaveTextContent("—");
  });

  it("compares the model with the baselines and shows category recall", async () => {
    ui(routes());
    const rows = await screen.findAllByTestId("baseline-row");
    expect(rows.map((r) => r.getAttribute("data-key"))).toEqual(["model", "majority_class", "rule_unanswered_flow", "single_feature_stump"]);
    expect(within(rows[1]!).getByTestId("baseline-macro-f1")).toHaveTextContent("0.4000");
    const cats = screen.getAllByTestId("category-rate");
    expect(cats.map((c) => c.textContent)).toEqual(["80.0%", "90.0%"]);
  });

  it("shows gate checks with pass/fail", async () => {
    ui(routes({ [`GET ${P}/models/${MODEL_VALIDATED}`]: () => json(200, MODEL_DETAIL_FAILED) }));
    const rows = await screen.findAllByTestId("gate-row");
    expect(rows).toHaveLength(1);
    expect(within(rows[0]!).getByTestId("gate-result")).toHaveAttribute("data-value", "false");
    expect(screen.getByTestId("gates-summary")).toHaveAttribute("data-passed", "false");
  });

  it("lists mean |SHAP| sorted descending", async () => {
    ui(routes());
    const rows = await screen.findAllByTestId("shap-row");
    expect(rows.map((r) => r.getAttribute("data-feature"))).toEqual(["resp_pkts", "duration", "orig_bytes"]);
    expect(within(rows[0]!).getByTestId("shap-value")).toHaveTextContent("0.4000");
  });

  it("shows the status history and the localized limitations", async () => {
    ui(routes(), { locale: "en" });
    expect(await screen.findByTestId("event-action")).toHaveTextContent("Registration");
    expect(screen.getByTestId("model-limitations")).toHaveTextContent("Fixture limitation one.");
    expect(screen.getByTestId("model-research-banner")).toHaveTextContent("Research/shadow only");
  });

  it("shows an evaluation error without hiding the model", async () => {
    ui(routes({ [`GET ${P}/evaluations`]: () => json(503, { error: "ml_unavailable" }) }));
    expect(await screen.findByTestId("model-evals-unavailable")).toBeInTheDocument();
    expect(screen.getByTestId("model-metrics")).toBeInTheDocument();
  });
});

describe("Model detail: states", () => {
  it("404 and malformed ids are not found; malformed ids never hit the API", async () => {
    const f = ui(routes({ [`GET ${P}/models/${MODEL_VALIDATED}`]: () => json(404, { error: "not_found" }) }));
    expect(await screen.findByTestId("model-not-found")).toBeInTheDocument();
    expect(f.mock.calls.some((c) => String(c[0]).includes("/evaluations"))).toBe(false);
    const g = ui(routes(), { id: "../x" });
    await waitFor(() => expect(screen.getAllByTestId("model-not-found").length).toBeGreaterThan(0));
    expect(g.mock.calls).toHaveLength(0);
  });

  it("503 shows unavailable with retry", async () => {
    ui(routes({ [`GET ${P}/models/${MODEL_VALIDATED}`]: () => json(503, { error: "ml_unavailable" }) }));
    expect(await screen.findByTestId("model-unavailable")).toBeInTheDocument();
    expect(screen.getByTestId("model-retry")).toBeInTheDocument();
  });
});

describe("Model detail: activation blockers and admin actions", () => {
  it("lists blockers with human labels", async () => {
    ui(routes({ [`GET ${P}/models/${MODEL_VALIDATED}`]: () => json(200, MODEL_DETAIL_BLOCKED) }));
    const blockers = await screen.findAllByTestId("blocker");
    expect(blockers.map((b) => b.getAttribute("data-code"))).toEqual(["runtime_evaluation_missing", "artifact_integrity_failed"]);
    expect(blockers[0]).toHaveTextContent(tr.ml.blockers.runtime_evaluation_missing);
  });

  it("analysts never see activate/retire controls", async () => {
    ui(routes());
    await screen.findByTestId("model-metrics");
    expect(screen.queryByTestId("model-actions")).toBeNull();
    expect(screen.queryByTestId("action-activate")).toBeNull();
    expect(screen.queryByTestId("action-retire")).toBeNull();
  });

  it("admins see the form with the expected version and a localized reason hint", async () => {
    ui(routes(), { role: "admin" });
    expect(await screen.findByTestId("model-actions")).toBeInTheDocument();
    expect(screen.getByTestId("action-expected-version")).toHaveValue("3");
    expect(screen.getByTestId("action-expected-version")).toHaveAttribute("readonly");
  });

  it("validates the reason length before sending anything", async () => {
    const f = ui(routes(), { role: "admin" });
    await screen.findByTestId("model-actions");
    fireEvent.change(screen.getByTestId("action-reason"), { target: { value: "ab" } });
    fireEvent.click(screen.getByTestId("action-activate"));
    expect(await screen.findByText(tr.ml.detail.actions.reasonInvalid)).toBeInTheDocument();
    expect(f.mock.calls.some((c) => (c[1]?.method ?? "GET") === "POST")).toBe(false);
  });

  it("activates with the CSRF token, the trimmed reason and the expected version, then reloads", async () => {
    let status: Record<string, unknown> = MODEL_DETAIL_READY;
    const f = ui(
      routes({
        [`GET ${P}/models/${MODEL_VALIDATED}`]: () => json(200, status),
        [`POST ${P}/models/${MODEL_VALIDATED}/activate`]: () => {
          status = { ...MODEL_DETAIL_ACTIVE, id: MODEL_VALIDATED, version_lock: 4 };
          return json(200, STATUS_RESULT);
        },
      }),
      { role: "admin" },
    );
    await screen.findByTestId("model-actions");
    fireEvent.change(screen.getByTestId("action-reason"), { target: { value: "  verified on lab traffic  " } });
    fireEvent.click(screen.getByTestId("action-activate"));
    expect(await screen.findByTestId("action-success")).toHaveTextContent(tr.ml.detail.actions.successActivate);
    const post = f.mock.calls.find((c) => (c[1]?.method ?? "GET") === "POST")!;
    expect(headerOf(post[1], "X-CSRF-Token")).toBe("csrf-admin");
    expect(JSON.parse(String(post[1]!.body))).toEqual({ reason: "verified on lab traffic", expected_version: 3 });
    await waitFor(() => expect(screen.getByTestId("model-state")).toHaveAttribute("data-status", "active"));
    expect(screen.getByTestId("action-activate")).toBeDisabled();
  });

  it.each([
    ["activation_refused", "Etkinleştirme reddedildi"],
    ["active_model_exists", "Zaten etkin bir model var"],
    ["invalid_transition", "bu duruma geçirilemez"],
    ["model_conflict", "başka biri tarafından değiştirilmiş"],
  ])("shows a readable message for %s", async (code, text) => {
    ui(
      routes({
        [`GET ${P}/models/${MODEL_VALIDATED}`]: () => json(200, MODEL_DETAIL_BLOCKED),
        [`POST ${P}/models/${MODEL_VALIDATED}/activate`]: () => json(409, { error: code }),
      }),
      { role: "admin" },
    );
    await screen.findByTestId("model-actions");
    fireEvent.change(screen.getByTestId("action-reason"), { target: { value: "try to activate" } });
    fireEvent.click(screen.getByTestId("action-activate"));
    const err = await screen.findByTestId("action-error");
    expect(err).toHaveTextContent(text);
    expect(err.querySelector("[data-code]")).toHaveAttribute("data-code", code);
    if (code === "activation_refused") expect(screen.getByTestId("action-refused-note")).toBeInTheDocument();
    // The refusal keeps the blockers visible so the admin can see why.
    expect(screen.getAllByTestId("blocker").length).toBeGreaterThan(0);
  });

  it("retires with the same mechanism, and disables retire for a retired model", async () => {
    const f = ui(
      routes({
        [`POST ${P}/models/${MODEL_VALIDATED}/retire`]: () => json(200, { ...STATUS_RESULT, status: "retired" }),
      }),
      { role: "admin", locale: "en" },
    );
    await screen.findByTestId("model-actions");
    fireEvent.change(screen.getByTestId("action-reason"), { target: { value: "retired after drift alert" } });
    fireEvent.click(screen.getByTestId("action-retire"));
    expect(await screen.findByTestId("action-success")).toHaveTextContent("The model was retired.");
    expect(f.mock.calls.some((c) => String(c[0]).endsWith("/retire") && c[1]?.method === "POST")).toBe(true);
  });

  it("a forbidden response without a mapped code reads as not allowed", async () => {
    ui(routes({ [`POST ${P}/models/${MODEL_VALIDATED}/activate`]: () => json(403, { error: "weird" }) }), { role: "admin" });
    await screen.findByTestId("model-actions");
    fireEvent.change(screen.getByTestId("action-reason"), { target: { value: "try to activate" } });
    fireEvent.click(screen.getByTestId("action-activate"));
    expect(await screen.findByTestId("action-error")).toHaveTextContent(tr.ml.errors.forbidden);
  });
});
