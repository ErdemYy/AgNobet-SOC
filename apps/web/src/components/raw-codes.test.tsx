import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { EndReason } from "@/components/ui/end-reason";
import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import { shadowText } from "@/i18n/shadow";
import { windowsState } from "@/i18n/windows-live";
import { readDdosShadow } from "@/lib/ddos-shadow";
import { HEALTH } from "@/lib/ml.fixtures";
import { SHADOW } from "@/lib/shadow";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { MlView } from "./ml/ml-view";
import { ShadowPanel } from "./ml/shadow-panel";
import { DdosShadowCard } from "./windows-live/ddos-shadow-card";

vi.mock("next/navigation", () => ({ usePathname: () => "/ml" }));

/** Server codes that a reader can see or a screen reader can say. `data-*` attributes are for support and do not count. */
export function leaks(root: ParentNode): string[] {
  const spoken = [...root.querySelectorAll("*")].flatMap((e) => ["title", "aria-label", "aria-description", "alt", "placeholder"].map((a) => e.getAttribute(a) ?? ""));
  return [(root as HTMLElement).textContent ?? "", ...spoken].flatMap((t) => t.match(/\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b/g) ?? []);
}

const SECRET = "Traceback_most_recent token_9f3a";
const overview = async (detail: string, locale: "tr" | "en") => {
  const f = stubFetch({ "GET /api/v1/ml/health": () => json(200, { ...HEALTH, models: { experimental: 2, validated: 0, active: 0 }, active_model: null, operational_detail: detail }),
    "GET /api/v1/ml/models": () => json(200, { items: [], total: 0 }) });
  renderWithSession(<MlView labels={locale === "en" ? en.ml : tr.ml} locale={locale} />, "analyst", f as unknown as typeof fetch);
  return (await screen.findByTestId("summary-operational")).closest<HTMLElement>(".card-surface")!;
};

describe("B15: the AI Analyst says what a code means", () => {
  it.each([["tr", "Yalnızca araştırma amaçlı gölge analiz", "Kapalı"], ["en", "Research-only shadow analysis", "Disabled"]] as const)("%s", async (locale, text, off) => {
    const card = await overview("research_shadow_only", locale);
    expect(card).toHaveTextContent(text);
    expect(card).toHaveTextContent(off);   // never reads as an active model
    expect(leaks(card)).toEqual([]);
    expect(card.querySelector("[data-code=research_shadow_only]")).not.toBeNull();
  });

  // Off by default, no suitable model, a policy, too little data and a technical fault are different things to a reader.
  it.each(["tr", "en"] as const)("tells the reasons for not running apart in %s", (locale) => {
    const t = shadowText(locale), said = [t.off, t.reasons.no_approved_candidate, t.reasons.lab_measurement, t.reasons.history_too_short, t.reasons.worker_error, t.other];
    expect(said.every(Boolean)).toBe(true);
    expect(new Set(said).size).toBe(said.length);
  });

  it("an unknown code becomes a plain sentence", async () => {
    const card = await overview(SECRET, "tr");
    expect(card).toHaveTextContent(tr.ml.unknownValue);
    expect(card.textContent).not.toContain("Traceback");
    expect(leaks(card)).toEqual([]);
  });
});

describe("the same rule on the other screens", () => {
  it("shadow analysis: an unknown reason", async () => {
    const f = stubFetch({ [`GET ${SHADOW}`]: () => json(200, { schema: "agnobet-shadow-v1", supported: true, edition: "windows", enabled: true, default: "off", effects: "none", memoryLimitMiB: 384,
      state: "excluded", reason: "some_new_reason", session: null, latest: [] }) });
    renderWithSession(<ShadowPanel locale="en" />, "analyst", f as unknown as typeof fetch);
    const line = await screen.findByTestId("shadow-reason");
    expect(line).toHaveTextContent("Another reason");
    expect(leaks(screen.getByTestId("shadow-panel"))).toEqual([]);
  });

  it.each(["tr", "en"] as const)("DDoS research card in %s", (locale) => {
    const data = readDdosShadow({ shadowMode: true, source: "live", status: "INSUFFICIENT_BASELINE", evaluationState: "warming_up", threshold: 3.1, detectorName: "ddos-relative-window-v1", modelVersion: "1.0",
      modelValidationStatus: "research_shadow_only", calibrationStatus: "benign_q99_calibrated", alertsGenerated: 0, incidentsGenerated: 0, warmupWindows: 3, abstainedWindows: 3, evaluatedWindows: 0,
      aboveThresholdCandidates: 0, duplicateWindowsSkipped: 0, maxScore: null, baselines: { "target-1": { count: 12, ready: true, reliability: "warmup_minimal", frozen: true } },
      recentObservations: [{ eventId: "e", timestamp: "2026-12-07T19:00:00+00:00", detectionSource: "live", shadowMode: true, abstentionReason: "INSUFFICIENT_BASELINE", score: null, maskedEndpoints: ["target-1"] }] }, "live");
    const { container } = render(<DdosShadowCard locale={locale} data={data} capacity={{ maxFlows: 4096, flowTableEvicted: 0, featureCapacityDrops: 0, natSourceCountUncertain: true, observationPolicy: "strict_complete_flows_only" }} />);
    expect(leaks(container)).toEqual([]);
    expect(container.textContent).not.toMatch(/natSourceCountUncertain|INSUFFICIENT|READY/);
    expect(screen.getByTestId("ddos-shadow-status")).toHaveAttribute("data-code", "INSUFFICIENT_BASELINE");
  });

  it("an unknown end of a session keeps its code out of the tooltip", () => {
    const { container } = render(<EndReason code="brand_new_reason" locale="tr" />);
    expect(leaks(container)).toEqual([]);
    expect(screen.getByTestId("end-reason")).toHaveAttribute("data-code", "brand_new_reason");
  });

  it("an unknown capture or model state", () => {
    expect(windowsState("tr", "brand_new_state")).toBe("Bilinmeyen durum");
    expect(windowsState("en", "brand_new_state")).toBe("Unknown state");
  });
});
