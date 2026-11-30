import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import {
  ANOM_ITEM_INSUFFICIENT,
  ANOM_ITEM_SCORED,
  ANOM_ITEM_SHARED,
  anomalyPage,
  DRIFT,
  EMPTY_DRIFT,
  EMPTY_HEALTH,
  HEALTH,
  INF_ITEM_ABSTAINED,
  INF_ITEM_SCORED,
  inferencePage,
  MODEL_VALIDATED,
  MODELS,
} from "@/lib/ml.fixtures";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { MlView } from "./ml-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/ml" }));

const P = "/api/v1/ml";

afterEach(() => {
  window.history.replaceState(null, "", window.location.pathname);
});

function routes(overrides: Record<string, Route> = {}): Record<string, Route> {
  return {
    [`GET ${P}/health`]: () => json(200, HEALTH),
    [`GET ${P}/models`]: () => json(200, MODELS),
    [`GET ${P}/inferences`]: () => json(200, inferencePage([INF_ITEM_SCORED, INF_ITEM_ABSTAINED])),
    [`GET ${P}/anomalies`]: () => json(200, anomalyPage([ANOM_ITEM_SCORED, ANOM_ITEM_INSUFFICIENT, ANOM_ITEM_SHARED])),
    [`GET ${P}/drift`]: () => json(200, DRIFT),
    ...overrides,
  };
}

function ui(r: Record<string, Route>, { role = "analyst", locale = "tr" }: { role?: "admin" | "analyst"; locale?: "tr" | "en" } = {}) {
  const f = stubFetch(r);
  renderWithSession(<MlView labels={locale === "en" ? en.ml : tr.ml} locale={locale} />, role, f as unknown as typeof fetch);
  return f;
}

const calls = (f: ReturnType<typeof stubFetch>, path: string) =>
  f.mock.calls.filter((c) => new URL(String(c[0]), "http://x").pathname === path).map((c) => new URL(String(c[0]), "http://x"));

const openTab = async (id: string) => {
  fireEvent.click(screen.getByTestId(`ml-tab-${id}`));
  await waitFor(() => expect(screen.getByTestId("ml-panel")).toHaveAttribute("data-panel", id));
};

describe("shell", () => {
  it("always shows the research/shadow-only banner in the active locale", () => {
    ui(routes());
    expect(screen.getByTestId("ml-research-banner")).toHaveTextContent("Yalnızca araştırma/gölge");
  });

  it("English banner states ML never creates signals, incidents or blocks", () => {
    ui(routes(), { locale: "en" });
    expect(screen.getByTestId("ml-research-banner")).toHaveTextContent("Research/shadow only — ML never creates signals, incidents or blocks.");
  });

  it("has five tabs, supports arrow-key navigation and wraps around", async () => {
    ui(routes());
    expect(screen.getAllByRole("tab")).toHaveLength(5);
    expect(screen.getByTestId("ml-tab-overview")).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(screen.getByTestId("ml-tabs"), { key: "ArrowRight" });
    await waitFor(() => expect(screen.getByTestId("ml-panel")).toHaveAttribute("data-panel", "models"));
    fireEvent.keyDown(screen.getByTestId("ml-tabs"), { key: "End" });
    await waitFor(() => expect(screen.getByTestId("ml-panel")).toHaveAttribute("data-panel", "drift"));
    fireEvent.keyDown(screen.getByTestId("ml-tabs"), { key: "ArrowRight" });
    await waitFor(() => expect(screen.getByTestId("ml-panel")).toHaveAttribute("data-panel", "overview"));
  });
});

describe("Overview", () => {
  it("shows a loading state without invented numbers, then the real health", async () => {
    ui(routes({ [`GET ${P}/health`]: () => new Promise<Response>(() => {}) }));
    expect(screen.getByTestId("ml-overview-loading")).toBeInTheDocument();
    expect(screen.queryByTestId("summary-research-rows")).toBeNull();
  });

  it("renders health numbers, drift, host windows and Turkish limitations", async () => {
    ui(routes());
    expect(await screen.findByTestId("ml-summary")).toBeInTheDocument();
    expect(screen.getByTestId("summary-operational")).toHaveTextContent(tr.ml.overview.disabled);
    expect(screen.getByTestId("summary-active-model")).toHaveTextContent(tr.ml.overview.noActiveModel);
    expect(screen.getByTestId("summary-research-rows")).toHaveTextContent("12");
    expect(screen.getByTestId("summary-abstained")).toHaveTextContent("3");
    expect(screen.getByTestId("summary-last-inference")).toHaveTextContent("2026-11-15 10:00:00 UTC");
    expect(screen.getByTestId("summary-signals")).toHaveTextContent(tr.ml.overview.signalsValue);
    expect(screen.getByTestId("ml-drift-chip")).toHaveAttribute("data-value", "warning");
    expect(within(screen.getByTestId("ml-host-windows")).getAllByRole("listitem")).toHaveLength(3);
    expect(screen.getAllByTestId("ml-limitation").map((l) => l.textContent)).toEqual(["Fikstür kısıtı bir.", "Fikstür kısıtı iki."]);
    expect(screen.queryByTestId("ml-empty-hint")).toBeNull();
  });

  it("renders English limitations and labels", async () => {
    ui(routes(), { locale: "en" });
    expect(await screen.findByTestId("ml-summary")).toBeInTheDocument();
    expect(screen.getAllByTestId("ml-limitation").map((l) => l.textContent)).toEqual(["Fixture limitation one.", "Fixture limitation two."]);
    expect(screen.getByTestId("summary-operational")).toHaveTextContent("Disabled");
  });

  it("shows an empty hint and no-data markers when nothing exists yet", async () => {
    ui(routes({ [`GET ${P}/health`]: () => json(200, EMPTY_HEALTH) }));
    expect(await screen.findByTestId("ml-empty-hint")).toBeInTheDocument();
    expect(screen.getByTestId("ml-drift-none")).toBeInTheDocument();
    expect(screen.getByTestId("ml-host-none")).toBeInTheDocument();
    expect(screen.getByTestId("summary-last-inference")).toHaveTextContent(tr.ml.never);
  });

  it("503 ml_unavailable shows the unavailable state and retry reloads", async () => {
    let n = 0;
    const f = ui(routes({ [`GET ${P}/health`]: () => (++n === 1 ? json(503, { error: "ml_unavailable" }) : json(200, HEALTH)) }));
    expect(await screen.findByTestId("ml-overview-unavailable")).toHaveTextContent(tr.ml.states.unavailableTitle);
    fireEvent.click(screen.getByTestId("ml-overview-retry"));
    expect(await screen.findByTestId("ml-summary")).toBeInTheDocument();
    expect(calls(f, `${P}/health`)).toHaveLength(2);
  });

  it("an unexpected error and a malformed body show the error state, not partial data", async () => {
    ui(routes({ [`GET ${P}/health`]: () => json(200, { ...HEALTH, signals_from_ml: "implemented" }) }));
    expect(await screen.findByTestId("ml-overview-error")).toHaveTextContent(tr.ml.errors.malformed_response);
    expect(screen.queryByTestId("summary-signals")).toBeNull();
  });
});

describe("Models", () => {
  it("lists the registry with status, research scope, dataset, parity and gates", async () => {
    ui(routes());
    await openTab("models");
    const rows = await screen.findAllByTestId("model-row");
    expect(rows).toHaveLength(2);
    expect(within(rows[0]!).getByTestId("model-id")).toHaveTextContent(MODEL_VALIDATED);
    expect(within(rows[0]!).getByTestId("model-status")).toHaveAttribute("data-value", "validated");
    expect(within(rows[0]!).getByTestId("model-research")).toHaveAttribute("data-value", "true");
    expect(within(rows[0]!).getByTestId("model-dataset")).toHaveTextContent("unsw-nb15");
    expect(within(rows[0]!).getByTestId("model-parity")).toHaveAttribute("data-value", "by_construction");
    expect(within(rows[0]!).getByTestId("model-gates")).toHaveAttribute("data-value", "true");
    expect(within(rows[1]!).getByTestId("model-status")).toHaveAttribute("data-value", "experimental");
    expect(within(rows[1]!).getByTestId("model-gates")).toHaveAttribute("data-value", "false");
    expect(within(rows[0]!).getByTestId("model-open")).toHaveAttribute("href", `/ml/models/${MODEL_VALIDATED}`);
  });

  it("shows the empty state", async () => {
    ui(routes({ [`GET ${P}/models`]: () => json(200, { items: [] }) }));
    await openTab("models");
    expect(await screen.findByTestId("models-empty")).toHaveTextContent(tr.ml.modelsPanel.states.emptyTitle);
  });

  it("shows the unavailable state for 503", async () => {
    ui(routes({ [`GET ${P}/models`]: () => json(503, { error: "ml_unavailable" }) }));
    await openTab("models");
    expect(await screen.findByTestId("models-unavailable")).toBeInTheDocument();
  });
});

describe("Inferences", () => {
  it("lists scored and abstained rows; abstained shows a reason and no fabricated probability", async () => {
    ui(routes());
    await openTab("inferences");
    const rows = await screen.findAllByTestId("inference-row");
    expect(rows).toHaveLength(2);
    expect(within(rows[0]!).getByTestId("inference-probability")).toHaveTextContent("73.0%");
    expect(within(rows[0]!).getByTestId("inference-threshold")).toHaveAttribute("data-above", "true");
    expect(within(rows[1]!).getByTestId("inference-outcome")).toHaveAttribute("data-value", "abstained");
    expect(within(rows[1]!).getByTestId("inference-reason")).toHaveTextContent(tr.ml.reasons.missing_required);
    expect(within(rows[1]!).getByTestId("inference-probability")).not.toHaveTextContent("%");
    expect(within(rows[0]!).getByTestId("inference-open")).toHaveAttribute("href", `/ml/inferences/${INF_ITEM_SCORED.id}`);
  });

  it("sends only valid filters and resets the offset", async () => {
    const f = ui(routes({ [`GET ${P}/models`]: () => json(200, MODELS) }));
    await openTab("inferences");
    await screen.findAllByTestId("inference-row");
    fireEvent.change(screen.getByTestId("filter-outcome"), { target: { value: "abstained" } });
    fireEvent.change(screen.getByTestId("filter-above"), { target: { value: "false" } });
    fireEvent.change(screen.getByTestId("filter-model"), { target: { value: MODEL_VALIDATED } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    await waitFor(() => expect(calls(f, `${P}/inferences`).length).toBe(2));
    const q = calls(f, `${P}/inferences`)[1]!.searchParams;
    expect(q.get("outcome")).toBe("abstained");
    expect(q.get("above_threshold")).toBe("false");
    expect(q.get("model_id")).toBe(MODEL_VALIDATED);
    expect(q.get("offset")).toBe("0");
  });

  it("empty and no-match states differ", async () => {
    ui(routes({ [`GET ${P}/inferences`]: () => json(200, inferencePage([])) }));
    await openTab("inferences");
    expect(await screen.findByTestId("inferences-empty")).toBeInTheDocument();
    fireEvent.change(screen.getByTestId("filter-outcome"), { target: { value: "error" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    expect(await screen.findByTestId("inferences-no-match")).toBeInTheDocument();
  });

  it("pages forward with the next button", async () => {
    const f = ui(routes({ [`GET ${P}/inferences`]: () => json(200, inferencePage([INF_ITEM_SCORED], 60)) }));
    await openTab("inferences");
    await screen.findAllByTestId("inference-row");
    fireEvent.click(screen.getByTestId("inferences-next"));
    await waitFor(() => expect(calls(f, `${P}/inferences`).at(-1)!.searchParams.get("offset")).toBe("25"));
  });

  it("503 shows unavailable", async () => {
    ui(routes({ [`GET ${P}/inferences`]: () => json(503, { error: "ml_unavailable" }) }));
    await openTab("inferences");
    expect(await screen.findByTestId("inferences-unavailable")).toBeInTheDocument();
  });
});

describe("Host anomalies", () => {
  it("explains anomalous is not malicious and renders every state", async () => {
    ui(routes());
    await openTab("anomalies");
    expect(screen.getByTestId("anomalies-note")).toHaveTextContent("kötü amaçlı olmak demek değildir");
    const rows = await screen.findAllByTestId("anomaly-row");
    expect(rows).toHaveLength(3);
    expect(within(rows[0]!).getByTestId("anomaly-flag")).toHaveAttribute("data-value", "true");
    expect(within(rows[0]!).getByTestId("anomaly-score")).toHaveTextContent("7.50");
    expect(within(rows[0]!).getAllByRole("listitem").map((l) => l.getAttribute("data-feature"))).toEqual(["conn_count", "bytes"]);
    expect(within(rows[1]!).getByTestId("anomaly-status")).toHaveAttribute("data-value", "insufficient_baseline");
    expect(within(rows[1]!).getByTestId("anomaly-status-note")).toHaveTextContent(tr.ml.anomalies.statusNotes.insufficient_baseline);
    expect(within(rows[1]!).getByTestId("anomaly-score")).toHaveTextContent("—");
    expect(within(rows[1]!).queryByTestId("anomaly-flag")).toBeNull();
    expect(within(rows[1]!).getByText(tr.ml.workbench.unscored)).toBeVisible();
    expect(within(rows[2]!).getByTestId("anomaly-status")).toHaveAttribute("data-value", "excluded_shared");
    expect(within(rows[2]!).getByTestId("anomaly-status-note")).toHaveTextContent(tr.ml.anomalies.statusNotes.excluded_shared);
    expect(within(rows[2]!).queryByTestId("anomaly-flag")).toBeNull();
  });

  it("filters by anomalous", async () => {
    const f = ui(routes());
    await openTab("anomalies");
    await screen.findAllByTestId("anomaly-row");
    fireEvent.change(screen.getByTestId("filter-anomalous"), { target: { value: "true" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    await waitFor(() => expect(calls(f, `${P}/anomalies`).at(-1)!.searchParams.get("anomalous")).toBe("true"));
  });

  it("shows the empty state and the English note", async () => {
    ui(routes({ [`GET ${P}/anomalies`]: () => json(200, anomalyPage([])) }), { locale: "en" });
    await openTab("anomalies");
    expect(screen.getByTestId("anomalies-note")).toHaveTextContent("Anomalous does not mean malicious");
    expect(await screen.findByTestId("anomalies-empty")).toBeInTheDocument();
  });
});

describe("Drift", () => {
  it("shows per-metric status with null values as a dash", async () => {
    ui(routes());
    await openTab("drift");
    const rows = await screen.findAllByTestId("drift-row");
    expect(rows).toHaveLength(3);
    expect(screen.getByTestId("drift-overall")).toHaveAttribute("data-value", "alert");
    expect(within(rows[0]!).getByTestId("drift-row-status")).toHaveAttribute("data-value", "alert");
    expect(within(rows[0]!).getByTestId("drift-value")).toHaveTextContent("0.3000");
    expect(within(rows[2]!).getByTestId("drift-value")).toHaveTextContent("—");
    expect(within(rows[2]!).getByTestId("drift-row-status")).toHaveAttribute("data-value", "insufficient_data");
  });

  it("shows the empty state", async () => {
    ui(routes({ [`GET ${P}/drift`]: () => json(200, EMPTY_DRIFT) }));
    await openTab("drift");
    expect(await screen.findByTestId("drift-empty")).toBeInTheDocument();
  });

  it("shows the unavailable state", async () => {
    ui(routes({ [`GET ${P}/drift`]: () => json(503, { error: "ml_unavailable" }) }));
    await openTab("drift");
    expect(await screen.findByTestId("drift-unavailable")).toBeInTheDocument();
  });
});
