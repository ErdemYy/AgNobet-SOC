import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AuthGate } from "@/components/auth/auth-gate";
import { tr } from "@/i18n/dictionaries/tr";
import { EVENT_FLOW, HEALTH, SUMMARY } from "@/lib/telemetry.fixtures";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { TelemetryView } from "./telemetry-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/telemetry" }));

const ready = {
  "GET /api/v1/telemetry/health": () => json(200, HEALTH),
  "GET /api/v1/telemetry/summary": () => json(200, SUMMARY),
  "GET /api/v1/telemetry/events": () => json(200, { items: [EVENT_FLOW], next_cursor: null, limit: 50 }),
};

function ui(role: "admin" | "analyst", routes: Parameters<typeof stubFetch>[0]) {
  const f = stubFetch(routes);
  // The view calls the module-level fetch; the provider's fetchImpl covers the session context only.
  vi.stubGlobal("fetch", f);
  return renderWithSession(
    <AuthGate labels={tr.auth.states}>
      <TelemetryView labels={tr.telemetry} locale="tr" />
    </AuthGate>,
    role,
    f as unknown as typeof fetch,
  );
}

describe("TelemetryView with a session", () => {
  it("calls the same-origin telemetry endpoints with credentials", async () => {
    const f = stubFetch(ready);
    vi.stubGlobal("fetch", f);
    renderWithSession(<TelemetryView labels={tr.telemetry} locale="tr" />, "admin");
    await waitFor(() => expect(screen.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready"));
    for (const [url, init] of f.mock.calls) {
      expect(String(url).startsWith("/api/v1/telemetry/")).toBe(true);
      expect(init?.credentials).toBe("same-origin");
    }
    vi.unstubAllGlobals();
  });

  it("replaces the view with the expired-session state when the API answers 401", async () => {
    ui("analyst", {
      "GET /api/v1/telemetry/health": () => json(401, { error: "session_expired" }),
      "GET /api/v1/telemetry/summary": () => json(401, { error: "session_expired" }),
      "GET /api/v1/telemetry/events": () => json(401, { error: "session_expired" }),
    });
    expect(await screen.findByTestId("session-expired")).toBeInTheDocument();
    expect(screen.queryByTestId("telemetry-state")).toBeNull();
    vi.unstubAllGlobals();
  });

  it("tells an analyst that no data is visible to THEM (never that no data exists)", async () => {
    ui("analyst", {
      ...ready,
      "GET /api/v1/telemetry/summary": () => json(200, { ...SUMMARY, total_events: 0, by_engine: {}, by_kind: {}, by_app_protocol: {}, runs_total: 0, last_run: null }),
    });
    const empty = await screen.findByTestId("telemetry-empty");
    expect(screen.getByTestId("telemetry-empty-analyst")).toHaveTextContent(tr.telemetry.states.emptyAnalystTitle);
    expect(empty).not.toHaveTextContent(tr.telemetry.states.emptyTitle);
    expect(empty).toHaveTextContent(tr.telemetry.states.labHint);
    vi.unstubAllGlobals();
  });

  it("keeps the generic empty state with the CLI hints for admins", async () => {
    ui("admin", {
      ...ready,
      "GET /api/v1/telemetry/summary": () => json(200, { ...SUMMARY, total_events: 0, by_engine: {}, by_kind: {}, by_app_protocol: {}, runs_total: 0, last_run: null }),
    });
    const empty = await screen.findByTestId("telemetry-empty");
    expect(empty).toHaveTextContent(tr.telemetry.states.emptyTitle);
    expect(empty).toHaveTextContent("scripts.v1_local_acceptance");
    vi.unstubAllGlobals();
  });

  it("shows a forbidden API error as an error state, not as an expired session", async () => {
    ui("analyst", {
      "GET /api/v1/telemetry/health": () => json(403, { error: "forbidden" }),
      "GET /api/v1/telemetry/summary": () => json(403, { error: "forbidden" }),
      "GET /api/v1/telemetry/events": () => json(403, { error: "forbidden" }),
    });
    expect(await screen.findByTestId("telemetry-error")).toBeInTheDocument();
    expect(screen.getByTestId("telemetry-error-code")).toHaveTextContent("forbidden");
    expect(screen.queryByTestId("session-expired")).toBeNull();
    vi.unstubAllGlobals();
  });
});
