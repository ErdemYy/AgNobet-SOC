import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { json, renderWithSession, stubFetch } from "@/test-utils";
import { bucketLabel, orderedSnapshot, parseFeed, parseSnapshot, staleSample, subscribeLive, type LiveSnapshot } from "@/lib/live-network";
import { QualityPanel } from "./runtime-panels";
import { render } from "@testing-library/react";
import { LiveNetworkStudio } from "./live-network-studio";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

const PHYSICAL_ID = "00000000-0000-4000-8000-00000000F1A7";
const LAB_ID = "AGNOBET-VIRTUAL-LAB-LOOPBACK";

function idle(over: Partial<LiveSnapshot> = {}): LiveSnapshot {
  return {
    contract: "agnobet.live.v1", schemaVersion: 1, generatedAt: "2026-12-12T10:00:00Z", mode: "idle",
    session: { state: "idle", reason: null, captureSource: null, dependency: "not_scanned", packets: 0, bytes: 0,
      elapsedSeconds: null, limitSeconds: 60, maxPackets: null, selectedAdapter: null, payloadRetention: "none",
      snaplenBytes: 128, rawPcap: "not_recorded" },
    traffic: { pps: 0, bps: 0, packets: 0, bytes: 0, series: [], seriesSeconds: 120 },
    protocols: [], connections: { active: 0, items: [], restricted: false, evicted: 0 },
    devices: { count: 0, evicted: 0, byClass: {}, local: 0, peer: 0, restricted: false, items: [] }, pairs: [],
    events: { items: [], liveDetectors: [{ id: "portscan_behavior", gate: "live_candidate", liveAlert: true },
      { id: "single_source_flood", gate: "shadow_ready", liveAlert: false }], counts: { live: 0, lab_live: 0 } },
    timeline: [],
    engines: { suricata: { state: "ready", expectedVersion: "8.0.8", mode: "offline_pcap", live: "blocked" },
      zeek: { state: "ready", expectedVersion: "9.0.2", mode: "offline_pcap", live: "blocked" } },
    authorization: { physicalLive: "BLOCKED", npcap: "PASS", canStart: true, canStop: true, autoStart: false },
    adapters: [], limits: { maxSeconds: 60 },
    ...over,
  };
}

const series = (n: number, gapAt = -1) => Array.from({ length: n }, (_, i) => i).filter(i => i !== gapAt)
  .map(i => ({ t: 1_800_000_000 + i, packets: 10 + i, bytes: 1000 + i * 100 }));

function lab(): LiveSnapshot {
  const base = idle();
  return idle({
    mode: "isolated_lab",
    session: { ...base.session, state: "running", captureSource: "lab_live", packets: 60, bytes: 6000, elapsedSeconds: 12,
      selectedAdapter: { id: LAB_ID, name: "AğNöbet virtual lab", kind: "isolated_lab" } },
    traffic: { pps: 5, bps: 500, packets: 60, bytes: 6000, series: series(10, 4), seriesSeconds: 120 },
    protocols: [{ protocol: "TCP", packets: 60, share: 1 }],
    connections: { active: 1, restricted: false, evicted: 0, items: [{ protocol: "TCP", sourcePort: 40001, destinationPort: 8080,
      packets: 3, bytes: 180, durationSeconds: 0.02, lastSeen: "2026-12-12T10:00:00Z", source: "IPv4 peer · aa11bb22", destination: "IPv4 local · cc33dd44" }] },
    devices: { count: 2, evicted: 0, byClass: { loopback: 2 }, local: 1, peer: 1, restricted: false, items: [
      { tag: "IPv4 local · cc33dd44", role: "local", addressClass: "loopback", version: 4, packets: 60, bytes: 6000, lastSeen: "2026-12-12T10:00:00Z" }] },
    pairs: [{ source: "IPv4 peer · aa11bb22", destination: "IPv4 local · cc33dd44", connections: 1, packets: 3 }],
    timeline: [{ at: "2026-12-12T10:00:00Z", kind: "session_started", source: "lab_live", purpose: "virtual_lab_portscan" }],
  });
}

const posts = (fetch: ReturnType<typeof stubFetch>) =>
  fetch.mock.calls.filter(([, init]) => (init?.method ?? "GET").toUpperCase() === "POST").map(([url, init]) =>
    [new URL(String(url), "http://localhost").pathname, init?.body ? JSON.parse(String(init.body)) : null] as const);

describe("agnobet.live.v1 parser", () => {
  it("accepts a valid snapshot and rejects mixed or invented data", () => {
    expect(parseSnapshot(idle())).not.toBeNull();
    expect(parseSnapshot(lab())).not.toBeNull();
    expect(parseSnapshot({ ...lab(), mode: "real_live" })).toBeNull();                         // lab shown as real live
    expect(parseSnapshot({ ...idle(), mode: "isolated_lab" })).toBeNull();                     // mode without a source
    expect(parseSnapshot({ ...idle(), contract: "agnobet.live.v2" })).toBeNull();
    expect(parseSnapshot({ ...idle(), traffic: { ...idle().traffic, series: [{ t: 1, packets: -5, bytes: 0 }] } })).toBeNull();
    expect(parseSnapshot({ ...idle(), session: { ...idle().session, payloadRetention: "full" } })).toBeNull();
    expect(parseSnapshot({ ...idle(), authorization: { ...idle().authorization, autoStart: true } })).toBeNull();
    const replay = { ...lab(), events: { ...lab().events, items: [{ id: "x", source: "offline_replay" }] } };
    expect(parseSnapshot(replay)).toBeNull();                                                  // replay is never live
  });

  it("falls back to polling after two stream failures and stops on session end", async () => {
    vi.useFakeTimers();
    const sources: { onerror: (() => void) | null; listeners: Record<string, (e: MessageEvent) => void>; close: () => void }[] = [];
    class FakeSource {
      onerror: (() => void) | null = null;
      listeners: Record<string, (e: MessageEvent) => void> = {};
      constructor() { sources.push(this); }
      addEventListener(name: string, fn: (e: MessageEvent) => void) { this.listeners[name] = fn; }
      close() { /* noop */ }
    }
    const states: string[] = [];
    const poll = vi.fn(async () => idle());
    const stop = subscribeLive({ onSnapshot: () => undefined, onState: s => states.push(s), poll,
      eventSource: FakeSource as unknown as typeof EventSource });
    sources[0]!.listeners.snapshot!({ data: JSON.stringify(idle()) } as MessageEvent);
    expect(states).toEqual(["stream"]);
    sources[0]!.onerror!();
    await vi.advanceTimersByTimeAsync(2100);
    sources[1]!.onerror!();
    await vi.advanceTimersByTimeAsync(10);
    expect(states).toContain("polling");
    expect(poll).toHaveBeenCalled();
    stop();
    const ended: string[] = [];
    subscribeLive({ onSnapshot: () => undefined, onState: s => ended.push(s), poll, eventSource: FakeSource as unknown as typeof EventSource });
    sources[2]!.listeners.end!({ data: JSON.stringify({ reason: "session_ended" }) } as MessageEvent);
    expect(ended).toEqual(["ended"]);
    vi.useRealTimers();
  });

  it("hands polling back to the stream after a refused stream (transient stream_limit)", async () => {
    vi.useFakeTimers();
    const sources: { onerror: (() => void) | null; listeners: Record<string, (e: MessageEvent) => void> }[] = [];
    class FakeSource {
      onerror: (() => void) | null = null;
      listeners: Record<string, (e: MessageEvent) => void> = {};
      constructor() { sources.push(this); }
      addEventListener(name: string, fn: (e: MessageEvent) => void) { this.listeners[name] = fn; }
      close() { /* noop */ }
    }
    const states: string[] = [];
    const poll = vi.fn(async () => idle());
    const stop = subscribeLive({ onSnapshot: () => undefined, onState: s => states.push(s), poll, streamRetryMs: 15_000,
      eventSource: FakeSource as unknown as typeof EventSource });
    sources[0]!.onerror!();                                   // e.g. 429 while the previous page's stream closes
    await vi.advanceTimersByTimeAsync(2100);
    sources[1]!.onerror!();
    await vi.advanceTimersByTimeAsync(10);
    expect(states.at(-1)).toBe("polling");
    expect(sources).toHaveLength(2);
    await vi.advanceTimersByTimeAsync(14_000);
    expect(sources).toHaveLength(2);                          // no stream attempt during the back-off
    await vi.advanceTimersByTimeAsync(2_000);
    expect(sources).toHaveLength(3);                          // one new attempt, not a loop
    const polled = poll.mock.calls.length;
    sources[2]!.listeners.snapshot!({ data: JSON.stringify(idle()) } as MessageEvent);
    expect(states.at(-1)).toBe("stream");
    await vi.advanceTimersByTimeAsync(5_000);
    expect(poll.mock.calls.length).toBe(polled);              // polling stopped once the stream is back
    stop();
    vi.useRealTimers();
  });
});

describe("Live Network Studio (Phase 4K)", () => {
  it.each([["tr", "İzleme kapalı", "Uygulama açıldığından beri izleme oturumu yok"], ["en", "Monitoring is off", "No monitoring session since the application started"]] as const)(
    "%s: idle shows truthful empty states, unmeasured rates and never discovers or starts anything", async (locale, badge, empty) => {
      const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, idle()) });
      renderWithSession(<LiveNetworkStudio locale={locale} />, "admin", fetch);
      expect(await screen.findByTestId("idle-state")).toHaveTextContent(empty);
      expect(screen.getByTestId("mode-badge")).toHaveTextContent(badge);
      for (const id of ["kpi-pps", "chart-pps", "protocols", "pairs", "connections"]) expect(screen.queryByTestId(id)).toBeNull();
      expect(screen.getByTestId("no-adapter")).toBeInTheDocument();
      expect(screen.getByTestId("stream-state")).toHaveAttribute("data-state", "polling");     // jsdom: no EventSource
      expect(posts(fetch)).toEqual([]);
    });

  // B11: the total is a number only while it is known; an unknown one is said to be unknown, never 256 devices.
  it.each([["few", 14, 0, "14", "14"], ["exactly full", 256, 0, "256", "256"], ["over the limit", 256, 1, "256+", "Bilinmiyor"]])("endpoints: %s", async (_name, count, evicted, shown, unique) => {
    const devices = { ...lab().devices, count, evicted, local: 1, peer: count - 1, capacity: 256, peerByClass: { private: 3, public: count - 6 } };
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, { ...lab(), devices }) });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    expect(await screen.findByTestId("kpi-devices")).toHaveTextContent(new RegExp(`^${shown.replace("+", "\\+")}$`));
    const box = screen.getByTestId("endpoint-summary");
    expect(box).toHaveAttribute("data-capped", String(evicted > 0));
    expect([...box.querySelectorAll("dd")].map(e => e.textContent)).toEqual(["1", "3", (count - 6).toLocaleString("tr"), "2", unique]);
    expect(screen.queryByTestId("endpoint-capacity") !== null).toBe(evicted > 0);
    expect(box.textContent).not.toMatch(/256 cihaz/);
  });

  it("renders real lab telemetry, breaks the line at a missing second and exposes a table view", async () => {
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, lab()) });
    const { container } = renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    expect(await screen.findByTestId("mode-badge")).toHaveTextContent("İzole laboratuvar");
    const chart = screen.getByTestId("chart-pps");
    expect(chart).toHaveAttribute("data-points", "9");
    expect(chart.querySelectorAll("path.ts-line")).toHaveLength(2);                           // gap -> two segments
    expect(screen.getByTestId("kpi-packets")).toHaveTextContent("60");
    expect(within(screen.getByTestId("protocols")).getByText("TCP")).toBeInTheDocument();
    expect(within(screen.getByTestId("connections")).getByText(/aa11bb22/)).toBeInTheDocument();
    expect(screen.getByTestId("security-events")).toHaveTextContent("Alarmlar şüpheli davranışları bildirir. Yanlış pozitifler olabilir ve analist incelemesi gerekebilir.");
    expect(container).not.toHaveTextContent("saldırı yoksa alarm üretilmez");
    const plot = within(chart).getByRole("img");
    fireEvent.keyDown(plot, { key: "ArrowLeft" });
    expect(chart.querySelector(".ts-tip-value")).toHaveTextContent("19");
    // Touch reads a second and keeps it; a second without a record says so.
    plot.getBoundingClientRect = () => ({ left: 0, width: 119, top: 0, height: 100, right: 119, bottom: 100, x: 0, y: 0, toJSON: () => ({}) });
    fireEvent.pointerDown(plot, { clientX: 119 - 5, pointerType: "touch" });
    expect(chart.querySelector(".ts-tip-value")).toHaveTextContent("Kayıt yok");
    fireEvent.click(within(chart).getByRole("button", { name: "Tablo" }));
    expect(within(chart).getByRole("table")).toBeInTheDocument();
    // A lab view never uses the words of a real live view.
    const text = container.querySelector("[data-testid=live-network-studio] .lns-main")!.textContent ?? "";
    expect(text).not.toMatch(/canlı/i);
    expect(text).toMatch(/Laboratuvar paket\/sn/);
  });

  it("titles only a real physical capture as live", async () => {
    const l = lab();
    const real = { ...l, mode: "real_live" as const, session: { ...l.session, captureSource: "live" as const } };
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, real) }));
    expect(await screen.findByTestId("mode-badge")).toHaveTextContent("Live network");
    expect(screen.getByRole("heading", { name: "Live packets/s" })).toBeInTheDocument();
  });

  it("offers no recorded demo view: the screen shows only this computer's own data", async () => {
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, idle()) });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    await screen.findByTestId("mode-badge");
    expect(screen.queryByTestId("view-recorded")).toBeNull();
    expect(fetch.mock.calls.some(([url]) => String(url).includes("/demo/recorded"))).toBe(false);
  });

  it("gives analysts aggregates only and no capture controls", async () => {
    const l = lab();
    const restricted = { ...l, devices: { ...l.devices, items: undefined, restricted: true }, connections: { ...l.connections, restricted: true } };
    delete (restricted.devices as Partial<typeof restricted.devices>).items;
    renderWithSession(<LiveNetworkStudio locale="tr" />, "analyst", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, restricted) }));
    expect(await screen.findByTestId("devices-restricted")).toBeInTheDocument();
    expect(screen.queryByTestId("session-controls")).toBeNull();
    expect(screen.getByText("Yakalamayı yalnız yönetici başlatıp durdurabilir.")).toBeInTheDocument();
  });

  it("shows every physical gate from the API and keeps start disabled while physical live is BLOCKED", async () => {
    const snap = idle({ adapters: [
      { id: PHYSICAL_ID, name: "Wi-Fi", kind: "physical", ready: true, network: { category: "Public", tag: "a1b2c3d4" },
        decision: { allowed: false, kind: "physical", physicalLive: "BLOCKED",
          reasons: ["network_authorization_required", "physical_live_not_accepted"] } },
      { id: LAB_ID, name: "AğNöbet virtual lab", kind: "isolated_lab", ready: true, decision: { allowed: true, kind: "isolated_lab", reasons: [] } },
    ] });
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("adapter-physical"));
    const gates = screen.getByTestId("start-gates");
    expect(gates).toHaveAttribute("data-allowed", "false");
    expect(gates.querySelectorAll("[data-reason]")).toHaveLength(2);
    expect(gates).toHaveTextContent("Fiziksel canlı izleme ürün ayarında kapalı");
    expect(screen.getByTestId("physical-live-state")).toHaveAttribute("data-value", "BLOCKED");
    fireEvent.click(screen.getByTestId("attest-all"));
    expect(screen.getByTestId("start-physical")).toBeDisabled();                             // the product switch is off
    expect(posts(fetch)).toEqual([]);
  });
  it("says why no adapter is listed: administrator rights, not a missing Wi-Fi", async () => {
    const base = idle();
    const snap = idle({ session: { ...base.session, dependency: "administrator_required" } });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) }));
    const empty = await screen.findByTestId("no-adapter");
    expect(empty).toHaveAttribute("data-dependency", "administrator_required");
    expect(empty).toHaveTextContent("Yönetici yetkisi gerekli");
    expect(empty).not.toHaveTextContent("Wi-Fi/Ethernet");
  });

  it("names the stop reason when a physical capture ends because its network changed or its authorization ran out", async () => {
    const base = idle();
    for (const [reason, text] of [["network_changed", "Ağ değiştiği için durduruldu"], ["authorization_expired", "süresi doldu"],
      ["adapter_unavailable", "bağlantısı kesildi"]] as const) {
      const snap = idle({ session: { ...base.session, state: "stopped", reason, captureSource: "live", packets: 10 } });
      const view = renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) }));
      await waitFor(() => expect(document.body.textContent).toContain(text));
      view.unmount();
    }
  });

  it("starts the isolated lab in one click with a fresh single-use consent and never shows the token", async () => {
    const snap = idle({ adapters: [{ id: LAB_ID, name: "AğNöbet virtual lab", kind: "isolated_lab", ready: true,
      decision: { allowed: true, kind: "isolated_lab", reasons: [] } }] });
    const fetch = stubFetch({
      "GET /api/v1/live/snapshot": () => json(200, snap),
      "POST /api/v1/windows/live/consents": () => json(201, { id: "c1", token: "t".repeat(43), state: "active" }),
      "POST /api/v1/live/session/start": () => json(200, {}),
    });
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("adapter-isolated_lab"));
    expect(posts(fetch)).toEqual([]);
    fireEvent.click(screen.getByTestId("start-lab"));
    await waitFor(() => expect(posts(fetch).map(p => p[0])).toEqual(["/api/v1/windows/live/consents", "/api/v1/live/session/start"]));
    expect(document.body.textContent).not.toContain("t".repeat(43));
    expect(posts(fetch)[0]![1]).toMatchObject({ purpose: "virtual_lab_portscan", interface: LAB_ID, noRawPcap: true, condition: null });
    expect(posts(fetch)[1]![1]).toEqual({ interface: LAB_ID, consent: "t".repeat(43) });
  });
  const physicalRow = (reasons: string[], allowed = false) => ({ id: PHYSICAL_ID, name: "Wi-Fi", kind: "physical" as const, ready: true,
    network: { category: "Private", tag: "a1b2c3d4" }, decision: { allowed, kind: "physical" as const, physicalLive: allowed ? "ACCEPTED" : "BLOCKED", reasons } });

  it("enables physical live only after all three acknowledgements, and the switch alone starts nothing", async () => {
    const snap = idle({ adapters: [physicalRow(["network_authorization_required", "physical_live_not_accepted"])] });
    const fetch = stubFetch({
      "GET /api/v1/live/snapshot": () => json(200, snap),
      "POST /api/v1/live/settings/physical": () => json(200, { enabled: true }),
    });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    const panel = await screen.findByTestId("physical-setting");
    expect(panel).toHaveAttribute("data-enabled", "false");
    expect(within(panel).getByText("Kapalı")).toBeInTheDocument();
    expect(panel).toHaveTextContent("Bu ayarı açmak yakalama başlatmaz");
    const enable = screen.getByTestId("physical-enable");
    expect(enable).toBeDisabled();
    fireEvent.click(screen.getByTestId("ack-passiveMetadataOnly"));
    fireEvent.click(screen.getByTestId("ack-ownAuthorizedNetworksOnly"));
    expect(enable).toBeDisabled();                                                             // one still missing
    fireEvent.click(screen.getByTestId("ack-perSessionAuthorizationRequired"));
    fireEvent.click(enable);
    await waitFor(() => expect(posts(fetch)).toHaveLength(1));
    expect(posts(fetch)[0]).toEqual(["/api/v1/live/settings/physical", { enabled: true, acknowledgements: {
      passiveMetadataOnly: true, ownAuthorizedNetworksOnly: true, perSessionAuthorizationRequired: true } }]);
  });

  it("turns physical live off from the panel when it is on", async () => {
    const snap = idle({ authorization: { ...idle().authorization, physicalLive: "ACCEPTED" } });
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap),
      "POST /api/v1/live/settings/physical": () => json(200, { enabled: false }) });
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", fetch);
    expect(await screen.findByTestId("physical-setting")).toHaveAttribute("data-enabled", "true");
    expect(screen.getByText("Turning it off stops a running physical session at once.")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("physical-disable"));
    await waitFor(() => expect(posts(fetch)).toEqual([["/api/v1/live/settings/physical", { enabled: false }]]));
  });

  it("one user tick covers all six statements; start is off until it is ticked; 5 minutes by default, 30 at most", async () => {
    const snap = idle({ authorization: { ...idle().authorization, physicalLive: "ACCEPTED" },
      adapters: [physicalRow(["network_authorization_required"])] });
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap),
      "POST /api/v1/live/authorizations": () => json(201, { id: "a1", state: "active" }),
      "POST /api/v1/windows/live/consents": () => json(201, { id: "c1", token: "p".repeat(43), state: "active" }),
      "POST /api/v1/live/session/start": () => json(200, {}) });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("adapter-physical"));
    const minutes = screen.getByTestId("auth-minutes") as HTMLSelectElement;
    expect(minutes.value).toBe("5");
    expect(Array.from(minutes.options).map(o => Number(o.value))).toEqual([5, 10, 15, 20, 30]);
    const ids = ["networkOwnerOrAdministrator", "ownTrustedPrivateNetwork", "householdInformed", "passiveMetadataOnly",
      "noContentInspection", "revocableAnyTime"];
    const box = screen.getByTestId("attestations");
    expect(within(box).getAllByRole("checkbox")).toHaveLength(1);
    expect(within(box).getAllByRole("listitem")).toHaveLength(6);                             // every statement shown
    expect(box).toHaveTextContent("Bu ağdaki diğer kullanıcıları bilgilendirdim.");
    const start = screen.getByTestId("start-physical");
    expect(start).toBeDisabled();
    fireEvent.click(screen.getByTestId("attest-all"));
    expect(start).toBeEnabled();
    expect(posts(fetch)).toEqual([]);                                                          // ticking posts nothing
    fireEvent.click(start);
    await waitFor(() => expect(posts(fetch).map(p => p[0])).toEqual(
      ["/api/v1/live/authorizations", "/api/v1/windows/live/consents", "/api/v1/live/session/start"]));
    expect(posts(fetch)[0]![1]).toEqual({ interface: PHYSICAL_ID, scopeKind: "own_home_network",
      scope: "Kendi ev ağım", durationMinutes: 5, attestations: Object.fromEntries(ids.map(i => [i, true])) });
    expect(posts(fetch)[1]![1]).toMatchObject({ purpose: "physical_live_monitoring", durationMinutes: 5, noRawPcap: true });
    expect(posts(fetch)[2]![1]).toEqual({ interface: PHYSICAL_ID, consent: "p".repeat(43) });
    expect(document.body.textContent).not.toContain("p".repeat(43));
  });
  it("keeps Revoke visible for an active authorization, also while a physical session runs", async () => {
    const base = idle();
    const snap = idle({ mode: "real_live",
      session: { ...base.session, state: "running", captureSource: "live", packets: 4, bytes: 400, elapsedSeconds: 3,
        selectedAdapter: { id: PHYSICAL_ID, name: "Wi-Fi", kind: "physical" } },
      authorization: { ...base.authorization, physicalLive: "ACCEPTED", authorizations: [{ id: "auth-1", interface: PHYSICAL_ID,
        state: "active", expiresAt: "2026-12-13T12:05:00Z", networkTag: "a1b2c3d4", networkCategory: "Private", used: true }] },
      adapters: [physicalRow([])] });
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap),
      "POST /api/v1/live/authorizations/auth-1/revoke": () => json(200, { id: "auth-1", state: "revoked" }) });
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", fetch);
    expect(await screen.findByTestId("mode-badge")).toHaveAttribute("data-mode", "real_live");
    expect(screen.getByTestId("authorization-row")).toHaveTextContent("used by a session");
    expect(screen.getByTestId("stop-capture")).toBeEnabled();
    fireEvent.click(screen.getByTestId("revoke-authorization"));
    await waitFor(() => expect(posts(fetch).map(p => p[0])).toEqual(["/api/v1/live/authorizations/auth-1/revoke"]));
  });

  it("stops at the first refused step and says why, starting nothing", async () => {
    const snap = idle({ authorization: { ...idle().authorization, physicalLive: "ACCEPTED" },
      adapters: [physicalRow(["network_authorization_required"])] });
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap),
      "POST /api/v1/live/authorizations": () => json(409, { error: "network_identity_unknown" }) });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("adapter-physical"));
    fireEvent.click(screen.getByTestId("attest-all"));
    fireEvent.click(screen.getByTestId("start-physical"));
    expect(await screen.findByTestId("control-error")).toHaveAttribute("data-code", "network_identity_unknown");
    expect(posts(fetch).map(p => p[0])).toEqual(["/api/v1/live/authorizations"]);
  });
  it("names every fail-closed stop reason of a physical session", async () => {
    const base = idle();
    for (const [reason, text] of [["npcap_unavailable", "Npcap hazır değil"], ["network_category_not_private", "Ağ profili okunamadığı için durduruldu"],
      ["physical_live_not_accepted", "Fiziksel izleme ayarı kapatıldı"], ["administrator_required", "Yönetici yetkisi koşulu sağlanmadı"]] as const) {
      const snap = idle({ session: { ...base.session, state: "stopped", reason, captureSource: "live", packets: 3 } });
      const view = renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) }));
      await waitFor(() => expect(document.body.textContent).toContain(text));
      view.unmount();
    }
  });

  it("gives analysts no setting, wizard or revoke controls", async () => {
    const snap = idle({ adapters: [{ id: PHYSICAL_ID, name: "Wi-Fi", kind: "physical", ready: true }] });
    renderWithSession(<LiveNetworkStudio locale="en" />, "analyst", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) }));
    await screen.findByTestId("mode-badge");
    for (const id of ["physical-setting", "physical-enable", "attestations", "revoke-authorization", "start-capture"]) {
      expect(screen.queryByTestId(id)).toBeNull();
    }
  });

  it("lists shadow observations apart from alerts and says they are not alerts", async () => {
    const base = idle();
    const snap = idle({ mode: "real_live",
      session: { ...base.session, state: "running", captureSource: "live", packets: 9, bytes: 900 },
      events: { ...base.events, liveDetectors: [{ id: "portscan_behavior", gate: "live_candidate", liveAlert: true },
        { id: "dns_anomaly", gate: "shadow_ready", liveAlert: false }, { id: "beacon_periodicity", gate: "shadow_ready", liveAlert: false }],
        shadow: [{ id: "s1", source: "live", detector: "dns_anomaly", gate: "shadow_ready", attackType: "dns_anomaly",
          severity: "low", confidence: 0.61, firstSeen: "2026-12-13T12:00:00Z", lastSeen: "2026-12-13T12:00:05Z", occurrences: 3,
          sourceEndpoint: null }] } });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) }));
    const panel = await screen.findByTestId("shadow-observations");
    expect(panel).toHaveTextContent("Gölge gözlemler (alarm değil)");
    expect(screen.getByTestId("detector-gates")).toHaveTextContent("Port tarama");
    expect(screen.getByTestId("detector-gates")).toHaveTextContent("Yalnız gölge: 2");
    expect(within(panel).getByTestId("shadow-row")).toHaveTextContent("DNS anomalisi");
    expect(within(panel).getByTestId("shadow-row")).toHaveTextContent("×3");
    expect(screen.getByTestId("no-events")).toBeInTheDocument();                 // a shadow row is never an alert
  });

  it("rejects a snapshot whose shadow list is out of contract", async () => {
    const bad = { ...idle(), events: { ...idle().events, shadow: [{ id: "x", source: "offline_replay", detector: "d" }] } };
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, bad) }));
    await waitFor(() => expect(screen.queryByTestId("shadow-observations")).toBeNull());
    await waitFor(() => expect(document.body.textContent).toMatch(/server is unreachable/i));
  });

  it("reports an unavailable API instead of rendering numbers", async () => {
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, { ...idle(), contract: "other" }) });
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", fetch);
    await waitFor(() => expect(screen.getByTestId("stream-state")).toHaveAttribute("data-state", "unavailable"));
    expect(screen.getAllByText("Server connection lost").length).toBeGreaterThan(0);
    expect(screen.queryByTestId("kpi-pps")).toBeNull();
  });
});

describe("runtime-v2", () => {
  const snapshot = lab();
  const measuredAt = snapshot.generatedAt;
  const sample = {schema:"agnobet-capture-quality-v1", measuredAt, lastDataAt:null, dataAgeSeconds:null,
    intervalSeconds:null, counters:{kernelDropped:null, interfaceDropped:null, idsErrors:0, parseErrors:null,
      idsCapacityEvents:0, featureCapacityDrops:0, flowTableEvicted:1}};
  const quality = {schema:"agnobet-runtime-quality-v1", source:"lab_live", phase:"running", health:"stale",
    coverageUncertain:true, providerFailures:0, physicalVerification:"not_verified", sample,
    captureLoss:{kernelDropped:null, interfaceDropped:null, featureCapacityDrops:0, flowTableEvicted:1, measuredAt}};
  const view = {contract:"agnobet.runtime.v2", schemaVersion:2, role:"admin", startedAt:measuredAt, snapshot, quality};

  it("uses UTC packet time in the local timezone, never monotonic seconds or response time", () => {
    const point = { t: 1861, offset: 1, measuredAt: "2026-12-21T12:05:13.125000+00:00", packets: 825, bytes: 674372 };
    expect(bucketLabel(point, "tr", "Europe/Istanbul")).toBe("15:05:13");
    expect(bucketLabel(point, "en", "UTC")).toBe("12:05:13");
    expect(bucketLabel({ t: 1861, offset: 1, packets: 825, bytes: 674372 }, "tr")).toBe("+1 sn");
    const feed = (points: unknown[]) => parseFeed({ ...view, snapshot: { ...snapshot,
      traffic: { ...snapshot.traffic, series: points } } });
    expect(feed([{...point, measuredAt: 1797854713125}])).toBeNull();
    expect(feed([{...point, measuredAt: "12:05:13"}])).toBeNull();
    expect(feed([{...point, t: 1864}, point, point])?.traffic.series.map(p => p.t)).toEqual([1861,1864]);
  });

  it("rejects late frames on reconnect and permits a new session to start at zero", () => {
    const current = parseFeed(view)!;
    const reset = {...current, session: {...current.session, packets: 0}};
    expect(orderedSnapshot(current, reset)).toBe(current);
    const next = {...reset, runtime: {...current.runtime!, startedAt: "2026-12-13T10:00:00Z"}};
    expect(orderedSnapshot(current, next)).toBe(next);
    expect(orderedSnapshot(next, current)).toBe(next);
    expect(staleSample({...current, generatedAt:"2026-12-12T10:00:05Z"})).toBe(false);
    expect(staleSample({...current, generatedAt:"2026-12-12T10:00:05.001Z"})).toBe(true);
  });

  it("distinguishes unsupported, unknown, reset and measured zero in both locales", () => {
    const snap = parseFeed({...view, quality:{...quality,sample:{...sample,resets:["idsErrors"]}},
      snapshot:{...snapshot,traffic:{...snapshot.traffic,accounting:{physicalDropCounters:"unsupported",
        recordsObserved:61,packetsProcessed:60,telemetrySamplesLost:null}}}})!;
    const panel = render(<QualityPanel snap={snap} locale="tr" />);
    expect(screen.getAllByText("Desteklenmiyor")).toHaveLength(2);
    expect(screen.getByText("Sıfırlanan sayaçlar").nextSibling).toHaveTextContent("1");
    expect(screen.getByText("IDS hatası").nextSibling).toHaveTextContent("0");
    panel.rerender(<QualityPanel snap={snap} locale="en" />);
    expect(screen.getByText("Telemetry samples lost").nextSibling).toHaveTextContent("Unknown");
    expect(screen.getAllByText("Unsupported")).toHaveLength(2);
  });

  it("keeps unmeasured drops, measured zero, stale data and gaps distinct", () => {
    const q = parseFeed(view)?.runtime;
    expect(q?.sample?.counters.kernelDropped).toBeNull();
    expect(q?.sample?.counters.featureCapacityDrops).toBe(0);
    expect(q?.health).toBe("stale");
    expect(q?.coverageUncertain).toBe(true);
  });
  it("rejects unsupported versions, wrong session and source, inconsistent role and DEMO", () => {
    for (const invalid of [{...view,schemaVersion:3}, {...view,role:"analyst"}, {...view,quality:null},
      {...view,startedAt:"2027-01-01T00:00:00Z"}, {...view,quality:{...quality,source:"live"}},
      {...view,quality:{...quality,phase:"stopped"}}, {...view,quality:{...quality,sample:{...sample,schema:"unknown"}}},
      {...view,quality:{...quality,captureLoss:null}}, {...snapshot,fixture:"AGNOBET_TEST_FIXTURE"}]) {
      expect(parseFeed(invalid)).toBeNull();
    }
  });
  it("rejects a stale stream frame following revocation and clears the watchdog", async () => {
    vi.useFakeTimers();
    const listeners: Record<string,(e: MessageEvent)=>void> = {};
    class Source {
      addEventListener(name:string, callback:(e:MessageEvent)=>void) { listeners[name]=callback; }
      close() {}
    }
    try {
      const poll = vi.fn(async()=>null);
      const onSnapshot = vi.fn();
      const onState = vi.fn();
      const stop = subscribeLive({onSnapshot, onState, poll, eventSource:Source as unknown as typeof EventSource});
      listeners.snapshot!(new MessageEvent("snapshot",{data:JSON.stringify(view)}));
      listeners.end!(new MessageEvent("end",{data:JSON.stringify({reason:"session_ended"})}));
      listeners.snapshot!(new MessageEvent("snapshot",{data:JSON.stringify(view)}));
      await vi.advanceTimersByTimeAsync(30_000);
      expect(onSnapshot).toHaveBeenCalledTimes(1);
      expect(onState).toHaveBeenLastCalledWith("ended");
      expect(poll).not.toHaveBeenCalled();
      stop();
    } finally { vi.useRealTimers(); }
  });
});
