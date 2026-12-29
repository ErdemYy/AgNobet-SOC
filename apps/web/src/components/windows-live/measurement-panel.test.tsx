import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { draftError, parseConsent, parseConsentList, parseCreatedConsent, parseValidation } from "@/lib/live-measurement";
import { json, renderWithSession, stubFetch } from "@/test-utils";
import { MeasurementPanel } from "./measurement-panel";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

const ADAPTER = { id: "GUID-1", name: "Wi-Fi", description: "Intel", ready: true };
const consent = (over: Record<string, unknown> = {}) => ({
  id: "c1", purpose: "benign_measurement", interface: "GUID-1", durationMinutes: 30, condition: "web", scope: "own laptop",
  noRawPcap: true, sessionSeconds: 1800, maxPackets: 5000000, maxSessions: 1, sessionsUsed: 0, revoked: false,
  createdAt: "2026-12-08T10:00:00Z", createdBy: "u", startDeadline: "2026-12-08T10:15:00Z", expiresAt: "2026-12-08T10:45:00Z",
  sessions: [], state: "active", ...over,
});
const benign = (over: Record<string, unknown> = {}) => ({
  sessions: 1, hours: 0.5, evaluatedWindows: 340, falseAlarms: 0, lag1Rho: 0.4, effectiveWindows: 145, fpr: 0,
  fprInterval95: [0, 0.0251], falseAlarmsPerHour: 0, falseAlarmsPerHourInterval95: [0, 7.3778], windowsByCondition: { web: 340 }, ...over,
});
const validation = {
  reports: [{ id: "s1", consentId: "c1", condition: "web", startedAt: "a", endedAt: "b", observedSeconds: 1800, packets: 9000,
    stopReason: "capture_limit", ddosWarmupWindows: 12, truncated: false }],
  aggregate: { sessions: 1, ddosWarmupWindows: 12, note: "x", detectors: {
    ddos_relative_window: { benign: benign(), gateDecision: { detector: "ddos_relative_window", supportedGate: "shadow_ready",
      reasons: ["effective_windows_below_300_after_dependence", "user_approval_missing"], appliesAutomatically: false } } } },
};

describe("measurement parsers", () => {
  it("keeps benign conditions consistent and never accepts a token in a listing", () => {
    expect(parseConsent(consent())?.condition).toBe("web");
    expect(parseConsent(consent({ condition: null }))).toBeNull();
    expect(parseConsent(consent({ purpose: "portscan_lab", condition: "web" }))).toBeNull();
    expect(parseConsent(consent({ purpose: "portscan_lab", condition: null }))?.purpose).toBe("portscan_lab");
    expect(parseConsentList({ items: [consent()] })).toHaveLength(1);
    expect(parseConsentList({ items: [consent({ token: "t".repeat(30) })] })).toBeNull();
    expect(parseCreatedConsent(consent({ token: "short" }))).toBeNull();
    expect(parseCreatedConsent(consent({ token: "t".repeat(43) }))?.token).toHaveLength(43);
  });

  it("rejects a gate decision that claims to apply itself", () => {
    expect(parseValidation(validation)?.detectors.ddos_relative_window?.gate).toBe("shadow_ready");
    const bad = structuredClone(validation);
    (bad.aggregate.detectors.ddos_relative_window.gateDecision as { appliesAutomatically: boolean }).appliesAutomatically = true;
    expect(parseValidation(bad)).toBeNull();
  });

  it("validates drafts before sending", () => {
    const ok = { interface: "GUID-1", purpose: "benign_measurement" as const, durationMinutes: 30, condition: "web" as const, scope: "lab", noRawPcap: true };
    expect(draftError(ok)).toBeNull();
    expect(draftError({ ...ok, durationMinutes: 61 })).toBe("duration");
    expect(draftError({ ...ok, purpose: "portscan_lab", condition: null, durationMinutes: 90 })).toBeNull();
    expect(draftError({ ...ok, noRawPcap: false })).toBe("noRawPcap");
    expect(draftError({ ...ok, scope: "  " })).toBe("scope");
  });
});

describe("MeasurementPanel", () => {
  it("lets an admin record a scoped consent and start the session with the one-time token", async () => {
    const sent: unknown[] = [];
    const token = "tok_" + "x".repeat(40);
    const fetch = stubFetch({
      "GET /api/v1/windows/validation": () => json(200, { reports: [], aggregate: { sessions: 0, ddosWarmupWindows: 0, note: "", detectors: {} } }),
      "GET /api/v1/windows/live/consents": () => json(200, { items: [] }),
      "GET /api/v1/windows/live": () => json(200, { adapters: [ADAPTER] }),
      "POST /api/v1/windows/live/consents": (_u, init) => { sent.push(JSON.parse(String(init.body))); return json(201, consent({ token })); },
      "POST /api/v1/windows/live/start": (_u, init) => { sent.push(JSON.parse(String(init.body))); return json(200, { state: "starting" }); },
    });
    renderWithSession(<MeasurementPanel locale="en" />, "admin", fetch);
    expect(await screen.findByTestId("measurement-empty")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("option", { name: "Wi-Fi · Intel" })).toBeInTheDocument());
    const form = within(screen.getByTestId("consent-form"));
    fireEvent.change(form.getByLabelText("Wi-Fi network connection"), { target: { value: "GUID-1" } });
    fireEvent.change(form.getByLabelText("Scope: owned devices, network, purpose"), { target: { value: "own laptop, home Wi-Fi" } });
    expect(form.getByTestId("consent-create")).toBeDisabled();
    fireEvent.click(form.getByTestId("consent-confirm"));
    fireEvent.click(form.getByTestId("consent-create"));
    fireEvent.click(await screen.findByTestId("consent-start"));
    await screen.findByTestId("measurement-note");
    expect(sent[0]).toEqual({ interface: "GUID-1", purpose: "benign_measurement", durationMinutes: 30, condition: "web", scope: "own laptop, home Wi-Fi", noRawPcap: true });
    expect(sent[1]).toEqual({ interface: "GUID-1", consent: token });
    // Single-use measurement token is dropped from the page after the start.
    expect(screen.queryByTestId("consent-start")).toBeNull();
    expect(document.body.textContent).not.toContain(token);
  });

  it("shows analysts the benign results and the open conditions without consent controls", async () => {
    const fetch = stubFetch({ "GET /api/v1/windows/validation": () => json(200, validation) });
    renderWithSession(<MeasurementPanel locale="tr" />, "analyst", fetch);
    const row = await screen.findByTestId("measurement-row");
    expect(row).toHaveAttribute("data-gate", "shadow_ready");
    expect(row).toHaveTextContent("effective_windows_below_300_after_dependence");
    expect(screen.getByTestId("measurement-results")).toHaveTextContent("Kabul durumu yalnız ayrı ve kullanıcı onaylı");
    expect(screen.queryByTestId("consent-form")).toBeNull();
    expect(screen.queryByTestId("consent-list")).toBeNull();
  });
});
