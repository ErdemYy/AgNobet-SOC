import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SNAPSHOT_IDLE } from "@/lib/live-feed.fixtures";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { SourcesNow } from "./sources-now";

describe("where the data comes from", () => {
  it("one line each for monitoring, Npcap, Suricata and Zeek; reads one status and starts nothing", async () => {
    const f = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, { ...SNAPSHOT_IDLE, authorization: { ...SNAPSHOT_IDLE.authorization, npcap: "PASS" } }) });
    renderWithSession(<SourcesNow locale="tr" />, "analyst", f);
    await waitFor(() => expect(screen.getByTestId("source-now-npcap")).toHaveTextContent("Hazır"));
    expect(screen.getByTestId("source-now-npcap")).toHaveTextContent("Tek başına hiçbir şey izlemez.");
    for (const id of ["suricata", "zeek"]) expect(screen.getByTestId(`source-now-${id}`)).toHaveTextContent("Canlı izlemede kullanılmaz.");
    expect(f.mock.calls.some(([, i]) => i?.method === "POST")).toBe(false);
  });

  it("says unknown when the status cannot be read, never ready", async () => {
    renderWithSession(<SourcesNow locale="en" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(503, {}) }));
    await waitFor(() => expect(screen.getByTestId("source-now-npcap")).toHaveTextContent("Unknown"));
    expect(screen.getByTestId("sources-now")).not.toHaveTextContent("Ready");
  });
});
