import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { tr } from "@/i18n/dictionaries/tr";

import { HealthProvider } from "./health-provider";
import { StatusPanel } from "./status-panel";
import { StatusPill } from "./status-pill";

function ui() {
  return render(
    <HealthProvider apiUrl="http://api.test">
      <StatusPill labels={tr.status} />
      <StatusPanel labels={tr.status} locale="tr" />
    </HealthProvider>,
  );
}

async function flush() {
  await act(async () => {
    await Promise.resolve();
    await new Promise((r) => setTimeout(r, 0));
  });
}

describe("health UI", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("starts in the checking state, never pre-claiming a connection", () => {
    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));
    ui();
    expect(screen.getByTestId("status-pill")).toHaveAttribute("data-state", "checking");
    expect(screen.queryByText(tr.status.states.connected)).toBeNull();
  });

  it("shows disconnected when the API is unreachable", async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError("Failed to fetch"));
    ui();
    await flush();
    expect(screen.getByTestId("status-pill")).toHaveAttribute("data-state", "disconnected");
    expect(screen.getByText(tr.status.stateHints.disconnected)).toBeInTheDocument();
    expect(screen.getByTestId("component-api")).toHaveTextContent(tr.status.componentStates.down);
  });

  it("shows connected with component states from a real ready payload", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(
        JSON.stringify({ status: "ready", checks: { database: { status: "up" }, redis: { status: "up" } } }),
        { status: 200 },
      ),
    );
    ui();
    await flush();
    expect(screen.getByTestId("status-pill")).toHaveAttribute("data-state", "connected");
    expect(screen.getByTestId("component-database")).toHaveTextContent(tr.status.componentStates.up);
    expect(screen.getByTestId("component-redis")).toHaveTextContent(tr.status.componentStates.up);
  });
});
