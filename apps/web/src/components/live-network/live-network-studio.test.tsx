import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { json, renderWithSession, stubFetch } from "@/test-utils";
import { parseSnapshot, subscribeLive, type LiveSnapshot } from "@/lib/live-network";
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

const RECORDED = {
  label: "recorded", integrity: "verified", recordedAt: "2026-12-11", schema: "agnobet-demo-recorded-v1",
  runs: { "detection-scenarios": { classification: "lab_fixture", eventKinds: { dns: 243, flow: 464 },
    engines: { suricata: { version: "8.0.8", status: "succeeded" }, zeek: { version: "9.0.1", status: "succeeded" } } } },
  incidents: [{ titleTr: "Olası DNS tünelleme", titleEn: "Suspected DNS tunneling", severity: "high", detectors: ["dns_tunneling"], mitre: ["T1071.004"], signals: 1 }],
};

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
  it.each([["tr", "İZLEME BAŞLATILMADI", "İzleme başlatılmadı · Arayüz seçilmedi"], ["en", "MONITORING NOT STARTED", "Monitoring not started · No interface selected"]] as const)(
    "%s: idle shows truthful empty states, zero values and never discovers or starts anything", async (locale, badge, empty) => {
      const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, idle()) });
      renderWithSession(<LiveNetworkStudio locale={locale} />, "admin", fetch);
      expect(await screen.findByTestId("idle-state")).toHaveTextContent(empty);
      expect(screen.getByTestId("mode-badge")).toHaveTextContent(badge);
      expect(screen.getByTestId("kpi-pps")).toHaveTextContent("0");
      expect(screen.getByTestId("chart-pps")).toHaveAttribute("data-points", "0");
      expect(screen.getByTestId("chart-pps-empty")).toBeInTheDocument();
      expect(screen.getByTestId("no-adapter")).toBeInTheDocument();
      expect(screen.getByTestId("stream-state")).toHaveAttribute("data-state", "polling");     // jsdom: no EventSource
      expect(posts(fetch)).toEqual([]);
    });

  it("renders real lab telemetry, breaks the line at a missing second and exposes a table view", async () => {
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, lab()) });
    const { container } = renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    expect(await screen.findByTestId("mode-badge")).toHaveTextContent("İZOLE LAB");
    const chart = screen.getByTestId("chart-pps");
    expect(chart).toHaveAttribute("data-points", "9");
    expect(chart.querySelectorAll("path[stroke]")).toHaveLength(2);                           // gap -> two segments
    expect(screen.getByTestId("kpi-packets")).toHaveTextContent("60");
    expect(within(screen.getByTestId("protocols")).getByText("TCP")).toBeInTheDocument();
    expect(within(screen.getByTestId("connections")).getByText(/IPv4 peer · aa11bb22/)).toBeInTheDocument();
    expect(screen.getByTestId("no-events")).toHaveTextContent("Gerçek bir saldırı yoksa alarm üretilmez");
    const svg = chart.querySelector("svg")!;
    fireEvent.keyDown(svg, { key: "ArrowLeft" });
    expect(chart.querySelector(".lns-tip-value")).toHaveTextContent("19");
    fireEvent.click(within(chart).getByRole("button", { name: "Tablo görünümü" }));
    expect(within(chart).getByRole("table")).toBeInTheDocument();
    // A lab view never uses the words of a real live view.
    const text = container.querySelector("[data-testid=live-network-studio] .lns-main")!.textContent ?? "";
    expect(text).not.toMatch(/canlı/i);
    expect(text).toMatch(/Lab paket\/s/);
  });

  it("titles only a real physical capture as live", async () => {
    const l = lab();
    const real = { ...l, mode: "real_live" as const, session: { ...l.session, captureSource: "live" as const } };
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, real) }));
    expect(await screen.findByTestId("mode-badge")).toHaveTextContent("REAL LIVE NETWORK");
    expect(screen.getByRole("heading", { name: "Live packets/s" })).toBeInTheDocument();
  });

  it.each(["tr", "en"] as const)("%s: the recorded demo view never carries a LIVE label", async (locale) => {
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, idle()), "GET /api/v1/demo/recorded": () => json(200, RECORDED) });
    renderWithSession(<LiveNetworkStudio locale={locale} />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("view-recorded"));
    const view = await screen.findByTestId("recorded-view");
    expect(screen.getByTestId("mode-badge")).toHaveTextContent(locale === "tr" ? "KAYITLI DEMO" : "RECORDED DEMO");
    const studio = screen.getByTestId("live-network-studio");
    expect(studio.textContent).not.toMatch(/\blive\b|canlı/i);
    expect(within(view).getByText(/zeek 9\.0\.1/)).toBeInTheDocument();
    expect(screen.queryByTestId("chart-pps")).toBeNull();                                      // no invented series
    expect(screen.queryByTestId("session-controls")).toBeNull();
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
          reasons: ["network_category_not_private", "network_authorization_required", "physical_live_not_accepted"] } },
      { id: LAB_ID, name: "AğNöbet virtual lab", kind: "isolated_lab", ready: true, decision: { allowed: true, kind: "isolated_lab", reasons: [] } },
    ] });
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("adapter-physical"));
    const gates = screen.getByTestId("start-gates");
    expect(gates).toHaveAttribute("data-allowed", "false");
    expect(gates.querySelectorAll("[data-reason]")).toHaveLength(3);
    expect(gates).toHaveTextContent("Fiziksel canlı izleme ürün ayarında kapalı");
    expect(screen.getByTestId("physical-live-state")).toHaveAttribute("data-value", "BLOCKED");
    expect(screen.getByTestId("start-capture")).toBeDisabled();
    expect(screen.getByTestId("create-physical-consent")).toBeDisabled();                     // not even after confirming
    expect(screen.getByTestId("save-authorization")).toBeDisabled();                          // attestations unticked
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
    for (const [reason, text] of [["network_changed", "yetkili Özel ağda değil"], ["authorization_expired", "süresi doldu"],
      ["adapter_unavailable", "bağlantısı kesildi"]] as const) {
      const snap = idle({ session: { ...base.session, state: "stopped", reason, captureSource: "live", packets: 10 } });
      const view = renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) }));
      await waitFor(() => expect(document.body.textContent).toContain(text));
      view.unmount();
    }
  });

  it("starts the isolated lab only with a fresh single-use consent and never shows the token", async () => {
    const snap = idle({ adapters: [{ id: LAB_ID, name: "AğNöbet virtual lab", kind: "isolated_lab", ready: true,
      decision: { allowed: true, kind: "isolated_lab", reasons: [] } }] });
    const fetch = stubFetch({
      "GET /api/v1/live/snapshot": () => json(200, snap),
      "POST /api/v1/windows/live/consents": () => json(201, { id: "c1", token: "t".repeat(43), state: "active" }),
      "POST /api/v1/live/session/start": () => json(200, {}),
    });
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("adapter-isolated_lab"));
    expect(screen.getByTestId("start-capture")).toBeDisabled();
    fireEvent.click(screen.getByTestId("create-lab-consent"));
    await screen.findByTestId("consent-ready");
    expect(document.body.textContent).not.toContain("t".repeat(43));
    fireEvent.click(screen.getByTestId("start-capture"));
    await waitFor(() => expect(posts(fetch).map(p => p[0])).toEqual(["/api/v1/windows/live/consents", "/api/v1/live/session/start"]));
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
    expect(within(panel).getByText("KAPALI · BLOCKED")).toBeInTheDocument();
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

  it("creates a network authorization only when all six statements are ticked, 5 minutes by default, 30 at most", async () => {
    const snap = idle({ authorization: { ...idle().authorization, physicalLive: "ACCEPTED" },
      adapters: [physicalRow(["network_authorization_required"])] });
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap),
      "POST /api/v1/live/authorizations": () => json(201, { id: "a1", state: "active" }) });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("adapter-physical"));
    const minutes = screen.getByTestId("auth-minutes") as HTMLSelectElement;
    expect(minutes.value).toBe("5");
    expect(Array.from(minutes.options).map(o => Number(o.value))).toEqual([5, 10, 15, 20, 30]);
    fireEvent.change(screen.getByLabelText("Kapsam açıklaması"), { target: { value: "Evimdeki kendi Wi-Fi ağım" } });
    const save = screen.getByTestId("save-authorization");
    const ids = ["networkOwnerOrAdministrator", "ownTrustedPrivateNetwork", "householdInformed", "passiveMetadataOnly",
      "noContentInspection", "revocableAnyTime"];
    expect(within(screen.getByTestId("attestations")).getAllByRole("checkbox")).toHaveLength(6);
    for (const id of ids.slice(0, 5)) { fireEvent.click(screen.getByTestId(`attest-${id}`)); expect(save).toBeDisabled(); }
    expect(screen.getByText("Bu ağdaki diğer kullanıcıları bilgilendirdim.")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("attest-revocableAnyTime"));
    expect(save).toBeEnabled();
    fireEvent.click(save);
    await waitFor(() => expect(posts(fetch)).toHaveLength(1));
    expect(posts(fetch)[0]).toEqual(["/api/v1/live/authorizations", { interface: PHYSICAL_ID, scopeKind: "own_home_network",
      scope: "Evimdeki kendi Wi-Fi ağım", durationMinutes: 5, attestations: Object.fromEntries(ids.map(i => [i, true])) }]);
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
    expect(await screen.findByTestId("data-source")).toHaveAttribute("data-source", "real_live");
    expect(screen.getByTestId("authorization-row")).toHaveTextContent("used by a session");
    expect(screen.getByTestId("stop-capture")).toBeEnabled();
    fireEvent.click(screen.getByTestId("revoke-authorization"));
    await waitFor(() => expect(posts(fetch).map(p => p[0])).toEqual(["/api/v1/live/authorizations/auth-1/revoke"]));
  });

  it("shows adapter, network, duration and limits before Start and posts nothing until Start is pressed", async () => {
    const snap = idle({ authorization: { ...idle().authorization, physicalLive: "ACCEPTED" }, adapters: [physicalRow([], true)] });
    const fetch = stubFetch({
      "GET /api/v1/live/snapshot": () => json(200, snap),
      "POST /api/v1/windows/live/consents": () => json(201, { id: "c1", token: "p".repeat(43), state: "active" }),
      "POST /api/v1/live/session/start": () => json(200, {}),
    });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", fetch);
    expect(await screen.findByTestId("data-source")).toHaveAttribute("data-source", "preflight");
    fireEvent.click(await screen.findByTestId("adapter-physical"));
    expect(screen.queryByTestId("start-summary")).toBeNull();
    fireEvent.click(screen.getByText("Bu oturumu başlatmayı ayrıca onaylıyorum."));
    fireEvent.click(screen.getByTestId("create-physical-consent"));
    const summary = await screen.findByTestId("start-summary");
    expect(within(summary).getByTestId("summary-adapter")).toHaveTextContent("Wi-Fi");
    expect(summary).toHaveTextContent("Özel ağ · a1b2c3d4");
    expect(summary).toHaveTextContent("5 dk");
    expect(summary).toHaveTextContent("2.000.000 paket");
    expect(summary).toHaveTextContent("Başlat'a basmadan hiçbir paket toplanmaz.");
    expect(posts(fetch).map(p => p[0])).toEqual(["/api/v1/windows/live/consents"]);
    expect(posts(fetch)[0]![1]).toMatchObject({ purpose: "physical_live_monitoring", durationMinutes: 5, noRawPcap: true });
    expect(document.body.textContent).not.toContain("p".repeat(43));
    fireEvent.click(screen.getByTestId("start-capture"));
    await waitFor(() => expect(posts(fetch).map(p => p[0])).toEqual(["/api/v1/windows/live/consents", "/api/v1/live/session/start"]));
  });

  it("names every fail-closed stop reason of a physical session", async () => {
    const base = idle();
    for (const [reason, text] of [["npcap_unavailable", "Npcap hazır değil"], ["network_category_not_private", "Özel değil"],
      ["physical_live_not_accepted", "ürün ayarında kapalı"], ["administrator_required", "Yönetici yetkisi gerekli"]] as const) {
      const snap = idle({ session: { ...base.session, state: "stopped", reason, captureSource: "live", packets: 3 } });
      const view = renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) }));
      await waitFor(() => expect(document.body.textContent).toContain(text));
      view.unmount();
    }
  });

  it("gives analysts no setting, wizard or revoke controls", async () => {
    const snap = idle({ adapters: [{ id: PHYSICAL_ID, name: "Wi-Fi", kind: "physical", ready: true }] });
    renderWithSession(<LiveNetworkStudio locale="en" />, "analyst", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) }));
    await screen.findByTestId("data-source");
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
        shadow: [{ id: "s1", source: "live", detector: "dns_anomaly", gate: "shadow_ready", attackType: "DNS anomaly",
          severity: "low", confidence: 0.61, firstSeen: "2026-12-13T12:00:00Z", lastSeen: "2026-12-13T12:00:05Z", occurrences: 3,
          sourceEndpoint: null }] } });
    renderWithSession(<LiveNetworkStudio locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, snap) }));
    const panel = await screen.findByTestId("shadow-observations");
    expect(panel).toHaveTextContent("Gölge gözlemler (alarm değil)");
    expect(screen.getByTestId("detector-gates")).toHaveTextContent("portscan_behavior");
    expect(screen.getByTestId("detector-gates")).toHaveTextContent("Yalnız gölge: 2");
    expect(within(panel).getByTestId("shadow-row")).toHaveTextContent("DNS anomaly");
    expect(within(panel).getByTestId("shadow-row")).toHaveTextContent("×3");
    expect(screen.getByTestId("no-events")).toBeInTheDocument();                 // a shadow row is never an alert
  });

  it("rejects a snapshot whose shadow list is out of contract", async () => {
    const bad = { ...idle(), events: { ...idle().events, shadow: [{ id: "x", source: "offline_replay", detector: "d" }] } };
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(200, bad) }));
    await waitFor(() => expect(screen.queryByTestId("shadow-observations")).toBeNull());
    await waitFor(() => expect(document.body.textContent).toMatch(/unavailable|not available|could not/i));
  });

  it("reports an unavailable API instead of rendering numbers", async () => {
    const fetch = stubFetch({ "GET /api/v1/live/snapshot": () => json(200, { ...idle(), contract: "other" }) });
    renderWithSession(<LiveNetworkStudio locale="en" />, "admin", fetch);
    await waitFor(() => expect(screen.getByTestId("stream-state")).toHaveAttribute("data-state", "unavailable"));
    expect(screen.getAllByText("Data unavailable").length).toBeGreaterThan(0);
    expect(screen.queryByTestId("kpi-pps")).toBeNull();
  });
});
