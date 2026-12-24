import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DetectorSummary } from "@/components/windows-live/detector-health";
import { SessionProvider } from "@/components/auth/session-provider";
import { json, makeSession, stubFetch } from "@/test-utils";
import type { RequestFn } from "./api";
import { IDS_ACTIVE_MS, IDS_IDLE_MS, useIdsStatus } from "./ids-feed";
import { untilNext } from "./shared-poll";

let state = "running", fail = false, hang = false, packets = 0;
const read = vi.fn();
const makeRequest = () => vi.fn(async () => {
  read();
  if (hang) return new Promise(() => {});
  packets += 1;
  return fail ? { ok: false, failure: { kind: "network" } } : { ok: true, data: { liveCapture: { state, pipeline: { packets } } } };
}) as unknown as RequestFn;
const User = ({ id, request, session }: { id: string; request: RequestFn; session?: string }) => {
  const p = useIdsStatus(request, session === undefined ? {} : { session });
  return <p data-testid={id} data-packets={p.data?.liveCapture.pipeline?.packets} data-read={p.readAt} data-stale={p.stale} data-failed={p.failed} />;
};
const wait = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });
const hide = (hidden: boolean) => {
  Object.defineProperty(document, "hidden", { configurable: true, value: hidden });
  act(() => { document.dispatchEvent(new Event("visibilitychange")); });
};

beforeEach(() => { vi.useFakeTimers({ now: 1_800_000_000_000 }); state = "running"; fail = hang = false; packets = 0; read.mockClear(); });
afterEach(() => { Object.defineProperty(document, "hidden", { configurable: true, value: false }); vi.useRealTimers(); });

describe("shared detector status", () => {
  it("gives two views the same measurement and the same time from one request", async () => {
    const request = makeRequest();
    render(<><User id="a" request={request} /><User id="b" request={request} /></>);
    for (const step of [1, 2, 3]) {
      await wait(step === 1 ? 1 : IDS_ACTIVE_MS);
      expect(read).toHaveBeenCalledTimes(step);
      const [a, b] = ["a", "b"].map((id) => screen.getByTestId(id));
      expect(a).toHaveAttribute("data-packets", String(step));
      for (const k of ["data-packets", "data-read"]) expect(b!.getAttribute(k)).toBe(a!.getAttribute(k));
    }
  });

  it("asks at most once every two seconds while measuring and every ten seconds otherwise", async () => {
    expect(IDS_ACTIVE_MS).toBeLessThanOrEqual(2_000);   // two windows may differ by this much at most
    const view = render(<User id="a" request={makeRequest()} />);
    await wait(60_000);
    expect(read.mock.calls.length).toBeLessThanOrEqual(31);
    view.unmount(); state = "idle"; read.mockClear();
    render(<User id="a" request={makeRequest()} />);
    await wait(60_000);
    expect(read.mock.calls.length).toBeLessThanOrEqual(60_000 / IDS_IDLE_MS + 1);
  });

  it("reads at the same moments in every window", () => {
    for (const now of [1_000, 1_499, 1_501, 3_999]) expect((now + untilNext(2_000, now)) % 2_000).toBe(0);
    expect(untilNext(2_000, 1_999)).toBeGreaterThanOrEqual(500);
  });

  it("does not ask while hidden, says so when old data is shown again and reads at once", async () => {
    render(<User id="a" request={makeRequest()} />);
    await wait(1);
    hide(true);
    await wait(60_000);
    expect(read).toHaveBeenCalledTimes(1);
    hang = true;
    hide(false);
    expect(screen.getByTestId("a")).toHaveAttribute("data-stale", "true");
    expect(read).toHaveBeenCalledTimes(2);
  });

  it("marks an answer that does not get replaced as stale and keeps its real time", async () => {
    render(<User id="a" request={makeRequest()} />);
    await wait(1);
    const at = screen.getByTestId("a").getAttribute("data-read");
    hang = true;
    await wait(IDS_ACTIVE_MS * 5);
    expect(screen.getByTestId("a")).toHaveAttribute("data-stale", "true");
    expect(screen.getByTestId("a")).toHaveAttribute("data-read", at);
  });

  it("reports a failed read and recovers with the next one", async () => {
    fail = true;
    render(<User id="a" request={makeRequest()} />);
    await wait(1);
    expect(screen.getByTestId("a")).toHaveAttribute("data-failed", "true");
    fail = false;
    await wait(IDS_IDLE_MS + 3_000);
    expect(screen.getByTestId("a")).toHaveAttribute("data-failed", "false");
  });

  it("keeps the reading when the user moves to the other page, but not for another session", async () => {
    const request = makeRequest();
    const first = render(<User id="a" request={request} />);
    await wait(1);
    const at = screen.getByTestId("a").getAttribute("data-read");
    first.unmount(); hang = true;
    const second = render(<User id="b" request={request} />);
    expect(screen.getByTestId("b")).toHaveAttribute("data-read", at);
    second.unmount();
    render(<User id="c" request={makeRequest()} />);
    expect(screen.getByTestId("c")).not.toHaveAttribute("data-read");
  });

  it("reads at once when the live connection reports another capture state", async () => {
    const request = makeRequest();
    const view = render(<User id="a" request={request} session="running" />);
    await wait(1);
    expect(read).toHaveBeenCalledTimes(1);
    state = "stopped";
    view.rerender(<User id="a" request={request} session="stopped" />);
    await wait(1);
    expect(read).toHaveBeenCalledTimes(2);
  });

  it("shows the reading time in both languages on the Command Center line", async () => {
    vi.useRealTimers();
    const at = "2026-12-22T10:00:10Z";
    const row = { capacityEvents: 0, losses: {}, detailLimits: {}, stateItems: 1, windows: 1, degradedWindows: 0, degradedSignals: 0, withheld: {}, lastWindowAt: at, lastReliableWindowAt: at };
    const counts = { total: 0, open: 0, byStatus: { new: 0, acknowledged: 0, false_positive: 0, closed: 0 }, decisions: {}, lastAlertAt: null };
    const body = { gates: [], detectors: [], engine: { alerts: { live: counts, offline_replay: counts, lab_live: counts }, shadowObservations: [],
      policy: { cooldownSeconds: 1, ratePerDetector: 1, rateGlobal: 1, rateWindowSeconds: 1 } }, lastReplay: null, engines: { suricata: "blocked", zeek: "blocked" },
      liveCapture: { state: "running", pipeline: { source: "lab_live", packets: 1, parsed: 1, incompleteTransportHeaders: 0, timestampRegressions: 0, capacityEvents: 0,
        stateItems: 1, stateBudget: 120000, signals: 0, detectors: { schema: "agnobet-detector-capacity-v1", items: { portscan_behavior: row } } } } };
    for (const [locale, word] of [["tr", "Güncellendi"], ["en", "Updated"]] as const) {
      const view = render(<SessionProvider initialSession={makeSession("analyst")} fetchImpl={stubFetch({ "GET /api/v1/windows/ids": () => json(200, body) }) as unknown as typeof fetch}>
        <DetectorSummary locale={locale} unavailable={false} capture="running" /></SessionProvider>);
      expect(await screen.findByTestId("detector-read-at")).toHaveTextContent(word);
      view.unmount();
    }
  });
});
