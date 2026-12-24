import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SNAPSHOT_IDLE } from "@/lib/live-feed.fixtures";
import { json, renderWithSession, stubFetch } from "@/test-utils";
import { AttackLab } from "./attack-lab";
import { SessionBar } from "./session-bar";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

/** B9 and B10: the card on top and the bar at the bottom tell one story, whatever goes wrong. */
const LAB = "/api/v1/windows/live/attack-lab";
const summary = { scenarios: 1, run: 0, attacksDetected: 0, attacksRun: 0, falsePositives: null, extraDetections: 0 };
const scenario = { id: "normal", expected: [], seconds: 20, title: { tr: "Normal", en: "Normal" }, description: { tr: "a", en: "b" }, last: null };
const lab = (running: boolean) => ({ running: running ? { scenario: "normal", phase: "attacking", expectedSeconds: 20 } : null, queue: [], isolation: "", summary, scenarios: [scenario] });
const active = () => ({ ...SNAPSHOT_IDLE, mode: "isolated_lab", generatedAt: new Date().toISOString(),
  session: { ...SNAPSHOT_IDLE.session, state: "running", captureSource: "lab_live", packets: 4512 } });
const screens = [["phone", true, false], ["phone, scenarios open", true, true], ["desktop", false, false], ["desktop, scenarios open", false, true]] as const;
const view = (narrow: boolean) => vi.stubGlobal("matchMedia", (media: string) => ({ matches: narrow, media, addEventListener() {}, removeEventListener() {} }));

async function start(narrow: boolean, open: boolean, stop: () => Response | Promise<Response>, state: { running: boolean; down: boolean }) {
  view(narrow);
  const guard = <T,>(make: () => T) => { if (state.down) throw new TypeError("offline"); return make(); };
  const f = stubFetch({ "GET /api/v1/live/snapshot": () => guard(() => json(200, state.running ? active() : SNAPSHOT_IDLE)),
    [`GET ${LAB}`]: () => guard(() => json(200, lab(state.running))), [`POST ${LAB}/stop`]: stop });
  renderWithSession(<><SessionBar locale="tr" /><AttackLab locale="tr" /></>, "admin", f);
  await waitFor(() => expect(screen.getByTestId("session-bar")).toHaveAttribute("data-target", "lab"));
  const list = screen.getByTestId<HTMLDetailsElement>("attack-lab-scenarios");
  if (open) { list.open = true; fireEvent(list, new Event("toggle")); await waitFor(() => expect(list).toHaveAttribute("open")); }
  return f;
}
const phases = () => ["session-bar-stop", "attack-lab-stop"].map(id => screen.getByTestId(id).getAttribute("data-phase"));

afterEach(() => vi.unstubAllGlobals());

describe.each(screens)("stopping on a %s", (_name, narrow, open) => {
  it("shows a refusal at both places and says nothing about a stop", async () => {
    const state = { running: true, down: false };
    await start(narrow, open, () => json(409, { error: "guard_unavailable" }), state);
    fireEvent.click(screen.getByTestId("session-bar-stop"));
    await waitFor(() => expect(phases()).toEqual(["refused", "refused"]));
    expect(screen.getByTestId("session-bar-note")).toHaveTextContent("İzleme sürüyor olabilir");
    expect(document.body).not.toHaveTextContent(/Durduruldu|guard_unavailable/);
    expect(screen.getByTestId("session-bar-stop")).toBeEnabled();
  });

  it("claims neither running nor stopped when the connection is gone, and accepts the server's word later", async () => {
    const state = { running: true, down: false };
    await start(narrow, open, () => { state.down = true; throw new TypeError("offline"); }, state);
    fireEvent.click(screen.getByTestId("attack-lab-stop"));
    await waitFor(() => expect(phases()).toEqual(["lost", "lost"]));
    await waitFor(() => expect(screen.getByTestId("bar-facts")).toHaveTextContent("Durum bilinmiyor"), { timeout: 8000 });
    expect(document.body).not.toHaveTextContent(/Durduruldu\./);
    expect(screen.getByTestId("bar-facts")).not.toHaveTextContent(/sürüyor/);
    state.down = false; state.running = false;
    await waitFor(() => expect(screen.getByTestId("session-bar-note")).toHaveAttribute("data-phase", "stopped"), { timeout: 12_000 });
  }, 25_000);
});
