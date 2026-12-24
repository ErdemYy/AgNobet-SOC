import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SNAPSHOT_IDLE } from "@/lib/live-feed.fixtures";
import { json, renderWithSession, stubFetch } from "@/test-utils";
import { AttackLab } from "./attack-lab";
import { LiveNetworkStudio } from "./live-network-studio";
import { SectionNav } from "./section-nav";
import { SessionBar } from "./session-bar";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

const LAB = "/api/v1/windows/live/attack-lab";
const summary = { scenarios: 1, run: 0, attacksDetected: 0, attacksRun: 0, falsePositives: null, extraDetections: 0 };
const scenario = { id: "normal", expected: [], seconds: 20, title: { tr: "Normal", en: "Normal" }, description: { tr: "a", en: "b" }, last: null };
const lab = (running: boolean) => ({ running: running ? { scenario: "normal", phase: "attacking", expectedSeconds: 20 } : null, queue: [], isolation: "", summary, scenarios: [scenario] });
const active = { ...SNAPSHOT_IDLE, mode: "isolated_lab", session: { ...SNAPSHOT_IDLE.session, state: "running", captureSource: "lab_live", packets: 4512 },
  traffic: { ...SNAPSHOT_IDLE.traffic, pps: 123 } };
const routes = (testing: boolean, snapshot: unknown = active) => stubFetch({
  "GET /api/v1/live/snapshot": () => json(200, snapshot), [`GET ${LAB}`]: () => json(200, lab(testing)),
  [`POST ${LAB}/stop`]: () => json(200, lab(true)), "POST /api/v1/live/session/stop": () => json(200, {}) });
const posted = (f: ReturnType<typeof stubFetch>) => f.mock.calls.filter(([, i]) => i?.method === "POST").map(([u]) => String(u));
const narrow = (on: boolean) => vi.stubGlobal("matchMedia", (query: string) => ({ matches: on, media: query, addEventListener() {}, removeEventListener() {} }));

beforeEach(() => narrow(true));
afterEach(() => vi.unstubAllGlobals());

describe("session bar", () => {
  it("shows state, rate, packets, sensor health and alerts, and stops a capture", async () => {
    const f = routes(false);
    renderWithSession(<SessionBar locale="tr" />, "admin", f);
    const bar = await screen.findByTestId("session-bar");
    expect(bar).toHaveTextContent("İzleme sürüyor");
    expect(screen.getByTestId("bar-rate")).toHaveTextContent("123 paket/sn");
    expect(screen.getByTestId("bar-packets")).toHaveTextContent("4.512 paket");
    expect(screen.getByTestId("bar-health")).toHaveAttribute("href", "#quality");
    // The alert status is not readable here: unknown, never zero.
    expect(screen.getByTestId("bar-alerts")).toHaveTextContent("Alarm sayısı bilinmiyor");
    fireEvent.click(screen.getByTestId("session-bar-stop"));
    expect(screen.getByTestId("session-bar-stop")).toHaveTextContent("Durduruluyor…");
    expect(bar).not.toHaveTextContent("Durduruldu");
    await waitFor(() => expect(posted(f)).toEqual(["/api/v1/live/session/stop"]));
  });

  it("stops the test, not only its capture, and shares the state with the lab's own button", async () => {
    const f = routes(true);
    renderWithSession(<><SessionBar locale="en" /><AttackLab locale="en" /></>, "admin", f);
    await waitFor(() => expect(screen.getByTestId("session-bar")).toHaveAttribute("data-target", "lab"));
    fireEvent.click(screen.getByTestId("session-bar-stop"));
    expect(screen.getByTestId("attack-lab-stop")).toHaveTextContent("Stopping…");
    expect(screen.getByTestId("attack-lab-stop")).toBeDisabled();
    expect(screen.getByTestId("attack-lab-running")).toHaveTextContent("Stopping…");
    expect(screen.getByTestId("attack-lab-running")).not.toHaveTextContent("Generating");
    await waitFor(() => expect(posted(f)).toEqual([`${LAB}/stop`]));
    expect(f.mock.calls.filter(([u, i]) => String(u) === LAB && i?.method !== "POST").length).toBeLessThanOrEqual(3);
  });

  it("agrees with the page's own button, and says stopped only after the server's status does", async () => {
    let state = "running";
    const at = () => ({ generatedAt: new Date().toISOString() });
    const f = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, state === "running" ? { ...active, ...at() } : { ...SNAPSHOT_IDLE, ...at() }),
      [`GET ${LAB}`]: () => json(200, lab(false)), "POST /api/v1/live/session/stop": () => { state = "stopped"; return json(200, {}); } });
    renderWithSession(<><LiveNetworkStudio locale="tr" /><SessionBar locale="tr" /></>, "admin", f);
    await screen.findByTestId("session-bar");
    fireEvent.click(await screen.findByTestId("stop-capture"));
    for (const id of ["stop-capture", "session-bar-stop"]) expect(screen.getByTestId(id)).toHaveTextContent("Durduruluyor…");
    await waitFor(() => expect(screen.getByTestId("session-bar-note")).toHaveAttribute("data-phase", "stopped"));
    expect(screen.getByTestId("live-network-studio")).toHaveAttribute("data-mode", "idle");
    expect(screen.getByTestId("session-bar-note")).toHaveTextContent("Durduruldu.");
    expect(screen.queryByTestId("stop-capture-note")).toBeNull();      // said once on a phone
    expect(screen.getByTestId("bar-facts")).toHaveTextContent("Oturum bitti");
    expect(screen.getByTestId("session-bar")).not.toHaveTextContent("sürüyor");
    expect(screen.queryByTestId("session-bar-stop")).toBeNull();
    expect(posted(f)).toHaveLength(1);
  });

  it("does not call an ended test running: it speaks of the observation that still runs", async () => {
    let testing = true;
    const f = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, active), [`GET ${LAB}`]: () => json(200, lab(testing)),
      [`POST ${LAB}/stop`]: () => { testing = false; return json(200, {}); } });
    renderWithSession(<SessionBar locale="tr" />, "admin", f);
    await waitFor(() => expect(screen.getByTestId("bar-facts")).toHaveTextContent("Test sürüyor"));
    fireEvent.click(screen.getByTestId("session-bar-stop"));
    await waitFor(() => expect(screen.getByTestId("session-bar")).toHaveAttribute("data-target", "capture"));
    expect(screen.getByTestId("bar-facts")).toHaveTextContent("İzleme sürüyor");
    expect(screen.getByTestId("session-bar-stop")).toHaveTextContent(/^Durdur$/);
  });

  it("keeps saying stopping until the capture state is as new as the end of the test", async () => {
    let testing = true, hold = false;
    let release: () => void = () => {};
    const gate = new Promise<void>(r => { release = r; });
    const f = stubFetch({
      "GET /api/v1/live/snapshot": async () => { if (hold) { await gate; return json(200, { ...SNAPSHOT_IDLE, generatedAt: new Date().toISOString() }); } return json(200, active); },
      [`GET ${LAB}`]: () => json(200, lab(testing)), [`POST ${LAB}/stop`]: () => { testing = false; hold = true; return json(200, {}); } });
    const seen: string[] = [];
    renderWithSession(<SessionBar locale="tr" />, "admin", f);
    await waitFor(() => expect(screen.getByTestId("bar-facts")).toHaveTextContent("Test sürüyor"));
    const watch = new MutationObserver(() => seen.push(screen.queryByTestId("bar-facts")?.textContent ?? ""));
    watch.observe(document.body, { subtree: true, childList: true, characterData: true });
    fireEvent.click(screen.getByTestId("session-bar-stop"));
    await new Promise(r => setTimeout(r, 1500));
    expect(screen.getByTestId("bar-facts")).toHaveTextContent("Durduruluyor…");
    release();
    await waitFor(() => expect(screen.getByTestId("bar-facts")).toHaveTextContent("Oturum bitti"), { timeout: 4000 });
    watch.disconnect();
    expect(seen.some(s => s.includes("İzleme sürüyor"))).toBe(false);
  });

  it("explains a refused stop without its technical code", async () => {
    const f = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, active), [`GET ${LAB}`]: () => json(200, lab(false)),
      "POST /api/v1/live/session/stop": () => json(409, { error: "guard_unavailable" }) });
    renderWithSession(<SessionBar locale="tr" />, "admin", f);
    fireEvent.click(await screen.findByTestId("session-bar-stop"));
    const note = await screen.findByTestId("session-bar-note");
    await waitFor(() => expect(note).toHaveAttribute("data-code", "guard_unavailable"));
    expect(note).toHaveTextContent("sunucu isteği kabul etmedi");
    expect(note).not.toHaveTextContent("guard_unavailable");
  });

  it("gives an analyst the facts without a stop button, and is absent when nothing runs", async () => {
    const first = renderWithSession(<SessionBar locale="tr" />, "analyst", routes(false));
    await screen.findByTestId("session-bar");
    expect(screen.queryByTestId("session-bar-stop")).toBeNull();
    first.unmount();
    const f = routes(false, SNAPSHOT_IDLE);
    renderWithSession(<SessionBar locale="tr" />, "admin", f);
    await waitFor(() => expect(f).toHaveBeenCalled());
    expect(screen.queryByTestId("session-bar")).toBeNull();
  });
});

describe("live page on a phone", () => {
  it("keeps the lab scenarios closed while a test runs, the stop button outside", async () => {
    renderWithSession(<AttackLab locale="tr" />, "admin", routes(true));
    expect(await screen.findByTestId("attack-lab-scenarios")).not.toHaveAttribute("open");
    expect(screen.getByTestId("attack-lab-running")).toBeVisible();
    expect(screen.getByTestId("attack-lab-stop")).toBeEnabled();
  });

  it("folds the scenarios away when a test starts, and lets the user open them again", async () => {
    let testing = false;
    const f = stubFetch({ [`GET ${LAB}`]: () => json(200, lab(testing)), [`POST ${LAB}/run`]: () => { testing = true; return json(200, {}); } });
    renderWithSession(<AttackLab locale="tr" />, "admin", f);
    const list = () => screen.getByTestId<HTMLDetailsElement>("attack-lab-scenarios");
    await screen.findByTestId("attack-lab-scenarios");
    list().open = true;
    fireEvent(list(), new Event("toggle"));
    fireEvent.click(screen.getByTestId("attack-lab-run-all"));
    await waitFor(() => expect(screen.getByTestId("attack-lab-running")).toBeVisible());
    expect(list()).not.toHaveAttribute("open");
    list().open = true;
    fireEvent(list(), new Event("toggle"));
    await waitFor(() => expect(list()).toHaveAttribute("open"));
  });

  it("marks the section that is being read", async () => {
    const top = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return { top: this.id === "a" ? -900 : this.id === "b" ? 40 : 800 } as DOMRect; });
    const items = [{ id: "a", text: "A" }, { id: "b", text: "B" }, { id: "c", text: "C" }];
    renderWithSession(<><SectionNav label="Bölümler" items={items} />{items.map(i => <div key={i.id} id={i.id} />)}</>, "admin", stubFetch({}));
    await waitFor(() => expect(screen.getByText("B")).toHaveAttribute("aria-current", "true"));
    expect(screen.getByText("A")).not.toHaveAttribute("aria-current");
    top.mockRestore();
  });

  it("puts sensor health and alarms before the charts and removes nothing", async () => {
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", routes(false));
    const health = await screen.findByTestId("runtime-health");
    const order = [health, screen.getByTestId("security-events"), screen.getByTestId("chart-pps"), screen.getByTestId("connections")];
    order.slice(1).forEach((e, i) => expect(order[i]!.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy());
    for (const id of ["protocols", "devices", "pairs", "panel-bps", "engine-status", "stop-capture", "adapters-fold"]) expect(screen.getAllByTestId(id)).toHaveLength(1);
    expect(screen.getAllByTestId("runtime-health")).toHaveLength(1);
  });
});
