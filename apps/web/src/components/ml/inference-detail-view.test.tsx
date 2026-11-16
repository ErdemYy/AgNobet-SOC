import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import { INF_ABSTAINED, INF_DETAIL_ABSTAINED, INF_DETAIL_SCORED, INF_SCORED } from "@/lib/ml.fixtures";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { InferenceDetailView } from "./inference-detail-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/ml/inferences/x" }));

const P = "/api/v1/ml";

function ui(r: Record<string, Route>, { id = INF_SCORED, locale = "tr" }: { id?: string; locale?: "tr" | "en" } = {}) {
  const f = stubFetch(r);
  renderWithSession(<InferenceDetailView id={id} labels={locale === "en" ? en.ml : tr.ml} />, "analyst", f as unknown as typeof fetch);
  return f;
}

describe("Inference detail", () => {
  it("shows the probability, the not-a-verdict note and SHAP top contributions with signs", async () => {
    ui({ [`GET ${P}/inferences/${INF_SCORED}`]: () => json(200, INF_DETAIL_SCORED) });
    expect(await screen.findByTestId("inference-probability")).toHaveTextContent("73.00%");
    expect(screen.getByTestId("inference-not-verdict")).toHaveTextContent("hükmü değildir");
    const rows = screen.getAllByTestId("shap-row");
    expect(rows.map((r) => r.getAttribute("data-feature"))).toEqual(["resp_pkts", "orig_bytes"]);
    expect(within(rows[0]!).getByTestId("shap-contribution")).toHaveTextContent("+0.9000");
    expect(within(rows[1]!).getByTestId("shap-contribution")).toHaveTextContent("-0.3000");
    expect(screen.getByTestId("inference-ood")).toHaveTextContent("orig_bytes");
    expect(screen.getAllByTestId("feature-row")).toHaveLength(5);
  });

  it("abstained rows show the reason and missing features, no probability and no explanation", async () => {
    ui({ [`GET ${P}/inferences/${INF_ABSTAINED}`]: () => json(200, INF_DETAIL_ABSTAINED) }, { id: INF_ABSTAINED, locale: "en" });
    expect(await screen.findByTestId("inference-abstention")).toBeInTheDocument();
    expect(screen.getByTestId("inference-reason")).toHaveTextContent("Required feature missing");
    expect(screen.getByTestId("inference-missing")).toHaveTextContent("duration");
    expect(screen.getByTestId("inference-probability")).toHaveTextContent("—");
    expect(screen.getByTestId("inference-shap-none")).toBeInTheDocument();
    expect(screen.getByTestId("inference-header")).toHaveTextContent("Abstained");
  });

  it("404 and non-uuid ids are not found (no request for the latter)", async () => {
    ui({ [`GET ${P}/inferences/${INF_SCORED}`]: () => json(404, { error: "not_found" }) });
    expect(await screen.findByTestId("inference-not-found")).toBeInTheDocument();
    const f = ui({}, { id: "not-a-uuid" });
    await waitFor(() => expect(screen.getAllByTestId("inference-not-found").length).toBe(2));
    expect(f.mock.calls).toHaveLength(0);
  });

  it("503 shows unavailable", async () => {
    ui({ [`GET ${P}/inferences/${INF_SCORED}`]: () => json(503, { error: "ml_unavailable" }) });
    expect(await screen.findByTestId("inference-unavailable")).toBeInTheDocument();
    expect(screen.getByTestId("inference-back")).toBeInTheDocument();
  });
});
