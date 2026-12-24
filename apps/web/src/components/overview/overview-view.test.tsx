import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { tr } from "@/i18n/dictionaries/tr";
import { en } from "@/i18n/dictionaries/en";
import { SUMMARY as TELEMETRY } from "@/lib/telemetry.fixtures";
import { SUMMARY as DETECTIONS } from "@/lib/detections.fixtures";
import { SUMMARY as INCIDENTS } from "@/lib/incidents.fixtures";
import { SUMMARY as INTEL } from "@/lib/intelligence.fixtures";
import { HEALTH } from "@/lib/ml.fixtures";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";
import { OverviewView } from "./overview-view";

vi.mock("next/navigation", () => ({usePathname: () => "/overview"}));
afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

function ui(overrides: Record<string,Route> = {}, locale: "tr" | "en" = "tr") {
  const fetch = stubFetch({
    "GET /api/v1/telemetry/summary": () => json(200, TELEMETRY),
    "GET /api/v1/detections/summary": () => json(200, DETECTIONS),
    "GET /api/v1/incidents/summary": () => json(200, INCIDENTS),
    "GET /api/v1/intelligence/summary": () => json(200, INTEL),
    "GET /api/v1/ml/health": () => json(200, HEALTH),
    "GET /api/v1/sensors": () => json(200, {items: [], active_window_minutes: 5}),
    ...overrides,
  });
  vi.stubGlobal("fetch", fetch);
  renderWithSession(<OverviewView labels={locale === "tr" ? tr : en} locale={locale} />, "analyst", fetch as unknown as typeof globalThis.fetch);
  return fetch;
}

describe("SOC overview", () => {
  it("composes scoped API values and keeps historical / experimental context", async () => {
    const fetch = ui();
    await waitFor(() => expect(screen.getByTestId("overview-observations")).toHaveTextContent(TELEMETRY.total_events.toLocaleString("tr")));
    expect(screen.getByTestId("overview-signals")).toHaveTextContent(String(DETECTIONS.total));
    expect(screen.getByTestId("overview-incidents")).toHaveTextContent(String(INCIDENTS.open));
    expect(screen.getByText(tr.soc.scope)).toBeInTheDocument();
    expect(await screen.findByText(new RegExp(tr.soc.noActiveModel))).toBeInTheDocument();
    expect(fetch.mock.calls.every(([url,init]) => !String(url).includes("/admin/") && (!init?.method || init.method === "GET"))).toBe(true);
  });
  it("keeps successful sections when one endpoint fails and never invents zero", async () => {
    ui({"GET /api/v1/detections/summary": () => json(503,{error:"detections_unavailable"})});
    await waitFor(() => expect(screen.getByTestId("overview-signals")).toHaveTextContent("—"));
    expect(screen.getByTestId("overview-observations")).toHaveTextContent(TELEMETRY.total_events.toLocaleString("tr"));
    const signalValue = screen.getByTestId("overview-signals");
    expect(within(signalValue.parentElement!).getByText(tr.soc.unavailable)).toBeInTheDocument();
  });
  it("rejects malformed payloads instead of presenting unvalidated numbers", async () => {
    ui({"GET /api/v1/telemetry/summary": () => json(200,{total_events:999})});
    await waitFor(() => expect(screen.getByTestId("overview-observations")).toHaveTextContent("—"));
    expect(screen.queryByText("999")).toBeNull();
  });
  it("retries all reads explicitly and provides English copy", async () => {
    let failed = true;
    const fetch = ui({"GET /api/v1/detections/summary": () => failed ? json(503,{error:"unavailable"}) : json(200,DETECTIONS)}, "en");
    await waitFor(() => expect(screen.getByTestId("overview-signals")).toHaveTextContent("—"));
    failed = false;
    fireEvent.click(screen.getByRole("button",{name:/Refresh/}));
    await waitFor(() => expect(screen.getByTestId("overview-signals")).toHaveTextContent(String(DETECTIONS.total)));
    expect(fetch.mock.calls.filter(([u]) => String(u).endsWith("/detections/summary"))).toHaveLength(2);
    expect(screen.getByText(en.soc.scope)).toBeInTheDocument();
  });
  it("says that the Windows edition has no indicators instead of counting zero of them", async () => {
    vi.stubEnv("NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE", "1");
    const fetch = ui();
    expect(await screen.findByTestId("overview-intel-unsupported")).toHaveTextContent("Windows sürümünde yok");
    expect(screen.queryByText(tr.soc.activeIndicators)).toBeNull();
    expect(fetch.mock.calls.some(([u]) => String(u).includes("/intelligence"))).toBe(false);
  });
});
