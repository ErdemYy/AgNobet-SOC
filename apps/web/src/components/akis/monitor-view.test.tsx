import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SNAPSHOT_IDLE } from "@/lib/live-feed.fixtures";
import type { LiveSnapshot } from "@/lib/live-network";
import { byteParts, clockTime, monitorPhase, readingState, wayRates } from "@/lib/monitor-state";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { MonitorView } from "./monitor-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

const idle = SNAPSHOT_IDLE as unknown as LiveSnapshot;
const running = (over: object = {}, session: object = {}) => ({ ...idle, generatedAt: new Date().toISOString(), mode: "real_live",
  session: { ...idle.session, state: "running", captureSource: "live", packets: 120, bytes: 9000, elapsedSeconds: 768, ...session }, ...over }) as LiveSnapshot;
const posts = (f: ReturnType<typeof stubFetch>) => f.mock.calls.filter(([, i]) => i?.method === "POST").map(([u]) => String(u));
const phase = () => screen.getByTestId("monitor").getAttribute("data-phase");

describe("what the start page may claim", () => {
  it("keeps not knowing apart from off", () => {
    expect(monitorPhase({ snap: null, state: "connecting" }, "idle")).toBe("connecting");
    expect(monitorPhase({ snap: null, state: "unavailable" }, "idle")).toBe("lost");
    expect(monitorPhase({ snap: idle, state: "stream" }, "idle")).toBe("off");
    expect(monitorPhase({ snap: running(), state: "stream" }, "idle")).toBe("on");
    expect(monitorPhase({ snap: running({ mode: "isolated_lab" }, { captureSource: "lab_live" }), state: "stream" }, "idle")).toBe("test");
    expect(monitorPhase({ snap: running(), state: "stream" }, "stopping")).toBe("stopping");
  });

  it("keeps the first seconds, a quiet network, a missing counter and lost packets apart", () => {
    const health = (h: string) => running({ runtime: { health: h } });
    expect(readingState(running({}, { packets: 0, elapsedSeconds: 3 }))).toBe("first");
    expect(readingState(running({}, { packets: 0, elapsedSeconds: 40 }))).toBe("quiet");
    expect(readingState(health("partial"))).toBe("partial");
    expect(readingState(health("degraded"))).toBe("loss");
    expect(readingState(health("healthy"))).toBe("ok");
  });

  it("gives rates only when the server says which way the traffic went", () => {
    const at = (rows: object[], more: object = {}) => running({ traffic: { ...idle.traffic, series: rows, ...more } });
    expect(wayRates(at([{ t: 10, packets: 1, bytes: 10 }]))).toBeNull();
    const rows = [6, 7, 8, 9, 10].map(t => ({ t, packets: 2, bytes: 300, inboundBytes: 200, outboundBytes: 100 }));
    expect(wayRates(at(rows))).toEqual({ inbound: 200, outbound: 100 });
    expect(wayRates(at(rows, { seriesThrough: 20 }))).toEqual({ inbound: 0, outbound: 0 });      // observed and quiet
    expect(byteParts(1_240_000, "tr")).toEqual({ value: "1,2", unit: "MB" });
    expect(clockTime(768)).toBe("00:12:48");
  });
});

describe("the one button", () => {
  it("off: says that the internet goes on, opens the steps, starts nothing by itself", async () => {
    const f = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, idle) });
    renderWithSession(<MonitorView locale="tr" />, "admin", f);
    await waitFor(() => expect(phase()).toBe("off"));
    expect(screen.getByTestId("monitor")).toHaveTextContent("Yetki gerekiyorBu bilgisayarda ağ izlemeye henüz izin verilmedi. İnternet bağlantınız devam ediyor.");
    fireEvent.click(screen.getByTestId("monitor-action"));
    fireEvent.click(screen.getByTestId("monitor-action"));
    expect(await screen.findAllByTestId("start-dialog")).toHaveLength(1);
    expect(posts(f)).toEqual([]);
  });

  it("without an answer it offers no new session and no zero", async () => {
    renderWithSession(<MonitorView locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(503, { error: "x" }) }));
    await waitFor(() => expect(phase()).toBe("lost"));
    expect(screen.getByTestId("monitor")).toHaveTextContent("İzlemenin durup durmadığını doğrulayamıyoruz.");
    expect(screen.getByTestId("monitor-timer")).toHaveTextContent("--:--:--");
    expect(screen.getByTestId("monitor-action")).toBeDisabled();
  });

  it("on: one request for any number of clicks, and off only after the server says so", async () => {
    let snap: LiveSnapshot = running(), answer: () => void = () => {};
    const held = new Promise<void>(r => { answer = r; });
    const f = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap), "POST /api/v1/live/session/stop": async () => { await held; return json(200, {}); } });
    renderWithSession(<MonitorView locale="tr" />, "admin", f);
    await waitFor(() => expect(phase()).toBe("on"));
    expect(screen.getByTestId("monitor-timer")).toHaveTextContent("00:12:48");
    const button = screen.getByTestId("monitor-action");
    for (let i = 0; i < 3; i += 1) fireEvent.click(button);
    await waitFor(() => expect(phase()).toBe("stopping"));
    expect(screen.getByTestId("monitor")).toHaveTextContent("Uygulamadan onay bekleniyor.");
    expect(button).toBeDisabled();
    expect(posts(f)).toEqual(["/api/v1/live/session/stop"]);
    snap = { ...idle, generatedAt: new Date(Date.now() + 1000).toISOString() };
    answer();
    await waitFor(() => expect(phase()).toBe("off"), { timeout: 4000 });
    expect(posts(f)).toHaveLength(1);
  });

  it("a refused stop leaves monitoring on and is said in words", async () => {
    const f = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, running({ generatedAt: new Date().toISOString() })), "POST /api/v1/live/session/stop": () => json(409, { error: "guard_unavailable" }) });
    renderWithSession(<MonitorView locale="tr" />, "admin", f);
    await waitFor(() => expect(phase()).toBe("on"));
    fireEvent.click(screen.getByTestId("monitor-action"));
    const note = await screen.findByTestId("monitor-stop-note");
    await waitFor(() => expect(note).toHaveAttribute("data-code", "guard_unavailable"));
    expect(note).not.toHaveTextContent("guard_unavailable");
    expect(phase()).toBe("on");
    expect(screen.getByTestId("monitor-action")).toBeEnabled();
  });

  it("off with the permission given, or for a person who cannot give it: just off", async () => {
    const allowed = { ...idle, authorization: { ...idle.authorization, physicalLive: "ACCEPTED" } };
    const { unmount } = renderWithSession(<MonitorView locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, allowed) }));
    await waitFor(() => expect(phase()).toBe("off"));
    expect(screen.getByTestId("monitor")).toHaveTextContent("İzleme kapalıİnternet bağlantınız devam ediyor.");
    unmount();
    renderWithSession(<MonitorView locale="tr" />, "analyst", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, idle) }));
    await waitFor(() => expect(phase()).toBe("off"));
    expect(screen.getByTestId("monitor")).not.toHaveTextContent("Yetki gerekiyor");
  });

  it("the ring is a picture: hidden from readers; its measured value stands beside it in words", async () => {
    renderWithSession(<MonitorView locale="en" />, "analyst", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, running()) }));
    await waitFor(() => expect(phase()).toBe("on"));
    expect(screen.getByTestId("flow-ring")).toHaveAttribute("aria-hidden", "true");
    expect(screen.getByTestId("flow-ring")).toHaveAttribute("data-mode", "on");
    expect(screen.getByTestId("monitor-action")).toBeDisabled();                       // an analyst reads, the API refuses as well
  });
});
