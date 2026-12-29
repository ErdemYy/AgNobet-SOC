import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { json, renderWithSession, stubFetch } from "@/test-utils";
import { LiveNetwork } from "./live-network";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

const notScanned = {
  source: "local_wifi_metadata", synthetic: false, state: "idle", dependency: "not_scanned", reason: null,
  packets: 0, bytes: 0, pps: 0, bps: 0, detections: 0, adapters: [], active: [], packetsRecent: [], protocols: {},
};

const posts = (fetch: ReturnType<typeof stubFetch>) =>
  fetch.mock.calls.filter(([, init]) => (init?.method ?? "GET").toUpperCase() === "POST").map(([url]) => new URL(String(url), "http://localhost").pathname);

describe("Live adapter discovery (Phase 4I-R)", () => {
  it.each([["tr", "Henüz taranmadı"], ["en", "Not scanned yet"]] as const)(
    "%s: opening Live shows 'not scanned' and never asks the API to discover adapters", async (locale, text) => {
      const fetch = stubFetch({ "GET /api/v1/windows/live": () => json(200, notScanned) });
      renderWithSession(<LiveNetwork locale={locale} />, "admin", fetch);
      const line = await screen.findByTestId("capture-dependency");
      await waitFor(() => expect(line).toHaveAttribute("data-dependency", "not_scanned"));
      expect(line).toHaveTextContent(text);
      await new Promise(resolve => setTimeout(resolve, 50));
      expect(posts(fetch)).toEqual([]);
    });

  it("discovers adapters only when the admin presses Refresh", async () => {
    const fetch = stubFetch({
      "GET /api/v1/windows/live": () => json(200, notScanned),
      "POST /api/v1/windows/live/adapters": () => json(200, { ...notScanned, dependency: "wifi_unavailable" }),
    });
    renderWithSession(<LiveNetwork locale="en" />, "admin", fetch);
    await screen.findByText(/Not scanned yet/);
    expect(posts(fetch)).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "Refresh network connections" }));
    await waitFor(() => expect(posts(fetch)).toEqual(["/api/v1/windows/live/adapters"]));
  });
});
