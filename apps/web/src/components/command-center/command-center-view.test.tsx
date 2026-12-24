import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { commandLabels } from "@/i18n/command-center";
import { tr } from "@/i18n/dictionaries/tr";
import { DETAIL, SIGNAL_LAB, SIGNAL_REAL, SUMMARY as DET_SUMMARY } from "@/lib/detections.fixtures";
import { SUMMARY as INC_SUMMARY } from "@/lib/incidents.fixtures";
import { HEALTH } from "@/lib/ml.fixtures";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { CommandCenterView, threatsHref } from "./command-center-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/command-center", useRouter: () => ({ push: vi.fn() }) }));

const T = commandLabels.tr.cc;
const history = tr.incidents.history as Record<string, string>;
const page = (items: unknown[]) => ({ items, total: items.length, limit: 25, offset: 0 });
const SENSOR = {
  id: "s-1", name: "lab-zeek", kind: "zeek", mode: "offline_pcap", status: "active", status_reason: "recent_ingestion",
  engine_version: null, config_version: null, description: null, hostname: null, network_scope: null,
  registered_at: "2026-11-14T10:00:00Z", updated_at: "2026-11-14T10:00:00Z", last_activity_at: null, last_traffic_at: null,
  observation_count: 0, enabled: true, analyst_visible: true,
};
const TELEMETRY = {
  total_events: 10, synthetic_events: 0, by_engine: { zeek: 10 }, by_kind: { dns: 6, http: 4 }, by_app_protocol: { dns: 6, http: 4 },
  first_observed_at: null, last_observed_at: null, runs_total: 1, last_run: null,
};

function routes(over: Record<string, Route> = {}): Record<string, Route> {
  return {
    "GET /api/v1/detections/summary": () => json(200, DET_SUMMARY),
    "GET /api/v1/detections/signals": (url) => {
      const sev = url.searchParams.get("severity");
      const items = [SIGNAL_LAB, SIGNAL_REAL].filter(s => !sev || s.severity === sev);
      return json(200, page(items));
    },
    [`GET /api/v1/detections/signals/${SIGNAL_REAL.id}`]: () => json(200, { ...DETAIL, ...SIGNAL_REAL }),
    "GET /api/v1/incidents/summary": () => json(200, INC_SUMMARY),
    "GET /api/v1/sensors": () => json(200, { items: [SENSOR], active_window_minutes: 15 }),
    "GET /api/v1/ml/health": () => json(200, HEALTH),
    ...over,
  };
}

async function load(over: Record<string, Route> = {}, role: "admin" | "analyst" = "analyst") {
  vi.stubGlobal("fetch", stubFetch({ "GET /api/v1/telemetry/summary": () => json(200, TELEMETRY) }));
  const fetch = stubFetch(routes(over));
  renderWithSession(<CommandCenterView locale="tr" incidentHistory={history} />, role, fetch as unknown as typeof globalThis.fetch);
  return fetch;
}

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

describe("Command Center (deployment without live API)", () => {
  it("shows real API values and states, never invented live traffic", async () => {
    await load();
    expect(screen.getByRole("heading", { level: 1, name: T.title })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("kpi-incidents")).toHaveTextContent("2"));
    expect(screen.getByTestId("kpi-critical")).toHaveTextContent("1");   // one high signal, no critical
    expect(screen.getByTestId("kpi-critical")).toHaveAttribute("data-tone", "warning");
    expect(screen.getByTestId("kpi-sensors")).toHaveTextContent("1/1");
    // No live API in this deployment: "unsupported", not 0.
    expect(screen.getByTestId("kpi-throughput")).toHaveAttribute("data-state", "unsupported");
    expect(screen.getByTestId("kpi-throughput")).toHaveTextContent(T.unsupported);
    expect(screen.getByTestId("kpi-devices")).toHaveAttribute("data-state", "unsupported");
    expect(screen.getByTestId("monitor-absent")).toBeInTheDocument();
    expect(screen.queryByTestId("panel-topology")).toBeNull();   // nothing to draw: no empty panel
    expect(screen.queryByTestId("monitor-start")).toBeNull();
    // Historical protocol distribution comes from the telemetry summary.
    const traffic = screen.getByTestId("panel-traffic");
    expect(within(traffic).getByRole("heading", { name: T.traffic.historicalTitle })).toBeInTheDocument();
    await waitFor(() => expect(within(traffic).getByText("DNS")).toBeInTheDocument());
  });

  it("shows the first signal of the rule-based ranking and never presents it as AI output", async () => {
    await load();
    const review = await screen.findByTestId("panel-review");
    expect(within(review).getByRole("heading", { name: "Öncelikli inceleme" })).toBeInTheDocument();
    expect(within(review).getByTestId("analysis-method")).toHaveAttribute("data-method", "rules");
    expect(within(review).getByTestId("analysis-method")).toHaveTextContent(T.review.method);
    expect(review).toHaveTextContent(SIGNAL_REAL.title_tr);
    expect(review).toHaveTextContent(T.origins.derived);
    expect(review).toHaveTextContent("Yapay zekâ çıktısı değildir");
    fireEvent.click(within(review).getByRole("button", { name: T.review.inspect }));
    expect(await screen.findByTestId("signal-drawer")).toBeInTheDocument();
  });

  it("ranks threats by severity, labels lab signals and filters through the API", async () => {
    const fetch = await load();
    const rows = await screen.findAllByTestId("threat-row");
    expect(rows[0]).toHaveTextContent(SIGNAL_REAL.title_tr);   // high before medium
    expect(rows[0]).toHaveTextContent(SIGNAL_REAL.src_ip);
    expect(rows[1]).toHaveTextContent(T.threats.synthetic);     // the lab signal is labelled as lab, never as live
    fireEvent.change(screen.getByTestId("threat-severity"), { target: { value: "medium" } });
    await waitFor(() => expect(screen.getAllByTestId("threat-row")).toHaveLength(1));
    const urls = fetch.mock.calls.map(([u]) => new URL(String(u), "http://localhost"));
    expect(urls.some(u => u.pathname === "/api/v1/detections/signals" && u.searchParams.get("severity") === "medium")).toBe(true);
    // Default range is 24 h: every list request carries a since bound.
    expect(urls.filter(u => u.pathname === "/api/v1/detections/signals").every(u => u.searchParams.has("since"))).toBe(true);
    // "View all" keeps the filter.
    const all = within(screen.getByTestId("panel-threats")).getByRole("link", { name: new RegExp(T.viewAll) });
    expect(all.getAttribute("href")).toMatch(/^\/detections\?severity=medium&since=/);
  });

  it("lists recent signals in the events table, newest first, within the range", async () => {
    const fresh = { ...SIGNAL_REAL, detected_at: new Date(Date.now() - 5 * 60_000).toISOString() };
    await load({ "GET /api/v1/detections/signals": () => json(200, page([fresh, SIGNAL_LAB])) });
    const table = await screen.findByTestId("cc-timeline");
    await waitFor(() => expect(within(table).getByText(SIGNAL_REAL.title_tr)).toBeInTheDocument());
    expect(within(table).getByRole("columnheader", { name: T.events.source })).toBeInTheDocument();
    expect(within(table).getByText(SIGNAL_REAL.src_ip)).toBeInTheDocument();
    // The month-old lab signal is outside the 24 h range.
    expect(within(table).queryByText(SIGNAL_LAB.title_tr)).toBeNull();
  });

  it("opens the signal detail drawer, closes it on Escape and returns focus", async () => {
    await load();
    const row = (await screen.findAllByTestId("threat-row"))[0]!;
    fireEvent.click(row);
    const drawer = await screen.findByTestId("signal-drawer");
    expect(drawer).toHaveAttribute("aria-modal", "true");
    await waitFor(() => expect(within(drawer).getByRole("heading", { name: SIGNAL_REAL.title_tr })).toBeInTheDocument());
    expect(within(drawer).getByRole("button", { name: T.drawer.close })).toHaveFocus();
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(screen.queryByTestId("signal-drawer")).toBeNull());
    expect(row).toHaveFocus();
  });

  it("separates restricted (403) from failed (5xx) sources and never shows them as zero", async () => {
    let fail = true;
    await load({
      "GET /api/v1/sensors": () => json(403, { error: "forbidden" }),
      "GET /api/v1/incidents/summary": () => (fail ? json(503, { error: "unavailable" }) : json(200, INC_SUMMARY)),
    });
    await waitFor(() => expect(screen.getByTestId("kpi-sensors")).toHaveAttribute("data-state", "restricted"));
    expect(screen.getByTestId("kpi-sensors")).toHaveTextContent(T.restricted);
    await waitFor(() => expect(screen.getByTestId("kpi-incidents")).toHaveAttribute("data-state", "error"));
    expect(screen.getByTestId("kpi-incidents")).not.toHaveTextContent("0");
    const events = screen.getByTestId("panel-timeline");
    fail = false;
    fireEvent.click(within(events).getByRole("button", { name: T.retry }));
    await waitFor(() => expect(screen.getByTestId("kpi-incidents")).toHaveTextContent("2"));
  });

  it("shows a sensor-less installation as 'no sensor', not 0/0", async () => {
    await load({ "GET /api/v1/sensors": () => json(200, { items: [], active_window_minutes: 15 }) });
    await waitFor(() => expect(screen.getByTestId("kpi-sensors")).toHaveAttribute("data-state", "unavailable"));
  });

  it("shows an empty threat state instead of placeholder rows", async () => {
    await load({ "GET /api/v1/detections/signals": () => json(200, page([])) });
    expect(await screen.findByTestId("threats-empty")).toHaveTextContent(T.threats.empty);
    expect(screen.getByTestId("review-empty")).toHaveTextContent(T.review.nothing);
  });

  it("shows no DEMO label outside the fixture build", async () => {
    await load();
    expect(screen.queryByText(commandLabels.tr.demo)).toBeNull();
  });

  it("labels every panel DEMO in the fixture build", async () => {
    vi.stubEnv("NEXT_PUBLIC_AGNOBET_DATA_PROFILE", "fixture");
    await load();
    await screen.findByTestId("panel-review");
    for (const id of ["panel-threats", "panel-review", "panel-traffic", "panel-timeline"]) {
      expect(within(screen.getByTestId(id)).getByText(commandLabels.tr.demo)).toBeInTheDocument();
    }
  });
});

describe("threatsHref", () => {
  it("carries severity, origin and the range start; the full range has no bound", () => {
    const now = Date.parse("2026-12-20T12:00:00Z");
    expect(threatsHref({ severity: "critical", origin: "derived" }, "1h", now)).toBe("/detections?severity=critical&origin=derived&since=2026-12-20T11%3A00");
    expect(threatsHref({ severity: "", origin: "" }, "all", now)).toBe("/detections");
  });
});

describe("Command Center (Windows live API)", () => {
  const base = {
    contract: "agnobet.live.v1", schemaVersion: 1, generatedAt: "2026-12-20T10:00:00Z", mode: "isolated_lab",
    session: { state: "running", reason: null, captureSource: "lab_live", dependency: "ok", packets: 60, bytes: 6000,
      elapsedSeconds: 12, limitSeconds: 60, maxPackets: null, selectedAdapter: { id: "LAB", name: "lab", kind: "isolated_lab" },
      payloadRetention: "none", snaplenBytes: 128, rawPcap: "not_recorded" },
    traffic: { pps: 42, bps: 4200, packets: 60, bytes: 6000, seriesSeconds: 120,
      series: [{ t: 1, packets: 10, bytes: 1000 }, { t: 2, packets: 42, bytes: 4200 }] },
    protocols: [{ protocol: "TCP", packets: 60, share: 1 }],
    connections: { active: 1, items: [], restricted: false, evicted: 3 },
    devices: { count: 2, evicted: 1, byClass: {}, local: 1, peer: 1, restricted: false,
      items: [{ tag: "L·aa", role: "local", addressClass: "private", version: 4, packets: 60, bytes: 6000, lastSeen: "2026-12-20T10:00:00Z" }] },
    pairs: [{ source: "P·bb", destination: "L·aa", connections: 1, packets: 60 }],
    events: { items: [], liveDetectors: [], counts: {} },
    timeline: [],
    engines: { suricata: { state: "ready", expectedVersion: "8.0.8", mode: "offline_pcap", live: "blocked" } },
    authorization: { physicalLive: "BLOCKED", npcap: "PASS", canStart: true, canStop: true, autoStart: false },
    adapters: [], limits: {},
  };
  const idle = { ...base, mode: "idle", session: { ...base.session, state: "idle", captureSource: null, selectedAdapter: null },
    traffic: { ...base.traffic, pps: 0, bps: 0, series: [] }, devices: { ...base.devices, count: 0, items: [] }, pairs: [] };
  const windows = () => { vi.stubEnv("NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE", "1"); vi.stubGlobal("EventSource", undefined); };

  it("keeps missing seconds empty and never interpolates a repeated bucket", async () => {
    windows();
    const series = [4, 1, 2, 4, 5].map(t => ({ t, offset: t, packets: t, bytes: 100 }));
    await load({ "GET /api/v1/live/snapshot": () => json(200, {...base, traffic:{...base.traffic, series}}) });
    await waitFor(() => expect(screen.getByTestId("cc-pps")).toHaveTextContent("5"));
    const chart = screen.getByTestId("panel-traffic");
    expect(chart.querySelectorAll("path.ts-line")).toHaveLength(2);
    expect(chart.querySelectorAll("path.ts-fill")).toHaveLength(2);
    expect(chart.querySelector(".ts-x")).toHaveTextContent("−120 sn");       // the full window, not the elapsed time
    expect(chart).toHaveTextContent("ölçümü sunucudan gelmedi");
  });

  it("draws an observed quiet second as zero and claims no loss", async () => {
    windows();
    const series = [{ t: 100, offset: 0, packets: 4, bytes: 9 }, { t: 103, offset: 3, packets: 5, bytes: 9 }];
    await load({ "GET /api/v1/live/snapshot": () => json(200, { ...base, traffic: { ...base.traffic, series, seriesThrough: 104 } }) });
    const chart = await screen.findByTestId("panel-traffic");
    await waitFor(() => expect(chart.querySelectorAll("path.ts-line")).toHaveLength(1));
    expect(chart.querySelector(".ts-note")).toBeNull();
    expect(chart.querySelector("[data-zeros]")).toHaveAttribute("data-zeros", "3");
  });

  it("gives a full endpoint table as a lower bound, never as a number of devices", async () => {
    windows();
    await load({ "GET /api/v1/live/snapshot": () => json(200, { ...base, devices: { ...base.devices, count: 256, evicted: 31, unique: null, capacity: 256 } }) });
    await waitFor(() => expect(screen.getByTestId("kpi-devices")).toHaveTextContent("256+"));
    expect(screen.getByTestId("command-center")).toHaveTextContent("Gözlemlenen uç nokta");
    expect(screen.getByTestId("command-center")).toHaveTextContent("Tablo doldu; toplam bilinmiyor");
    expect(screen.getByTestId("command-center")).not.toHaveTextContent(/Gözlemlenen cihaz/);
    expect(screen.getByTestId("panel-topology")).toHaveTextContent("256+ uçtan");
  });

  it("renders live values, the chart and the topology only from the snapshot, labelled LAB", async () => {
    windows();
    await load({ "GET /api/v1/live/snapshot": () => json(200, base) });
    await waitFor(() => expect(screen.getByTestId("kpi-throughput")).toHaveTextContent("42"));
    expect(screen.getByTestId("command-center")).toHaveAttribute("data-mode", "isolated_lab");
    expect(screen.getByTestId("monitor-lab")).toBeInTheDocument();
    expect(screen.getByTestId("kpi-devices")).toHaveTextContent("2");
    expect(screen.getByTestId("kpi-quality")).toHaveTextContent("4");
    expect(screen.getByTestId("cc-pps")).toHaveTextContent("42");
    const node = within(screen.getByTestId("panel-topology")).getAllByTestId("topo-node").find(b => b.getAttribute("aria-label")?.includes("L·aa"))!;
    fireEvent.click(node);
    expect(node).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("topo-detail")).toHaveTextContent("aa · Bu bilgisayar · 60 paket");
  });

  it("shows 'monitoring not started' instead of zeros and offers the start flow only when the API allows it", async () => {
    windows();
    await load({ "GET /api/v1/live/snapshot": () => json(200, idle) }, "admin");
    const banner = await screen.findByTestId("monitor-idle");
    expect(banner).toHaveTextContent(T.monitor.idleTitle);
    expect(within(banner).getByTestId("monitor-start")).toHaveAttribute("href", "/live#capture");
    expect(screen.getByTestId("kpi-throughput")).toHaveAttribute("data-state", "idle");
    expect(screen.getByTestId("kpi-throughput")).not.toHaveTextContent("0");
    expect(screen.getByTestId("kpi-devices")).toHaveTextContent(T.kpi.monitoringOff);
    // One band replaces the empty panels.
    expect(screen.queryByTestId("panel-topology")).toBeNull();
    expect(screen.queryByTestId("panel-traffic")).toBeNull();
    expect(within(banner).getByTestId("readiness")).toHaveTextContent("Canlı ağ izleme ayarıKapalı");
    expect(within(banner).getByTestId("last-session")).toHaveTextContent(T.last.none);
    expect(screen.getByTestId("panel-threats")).toBeInTheDocument();
  });

  it("summarises the session that ended with the values the API still has", async () => {
    windows();
    const ended = { ...idle, session: { ...base.session, state: "stopped", reason: "user_stopped", packets: 281, elapsedSeconds: 59.6 },
      devices: { ...base.devices, count: 2 } };
    await load({ "GET /api/v1/live/snapshot": () => json(200, ended) }, "admin");
    const last = await screen.findByTestId("last-session");
    expect(last).toHaveTextContent("KaynakİzoleLaboratuvar".replace("İzoleL", "İzole l"));
    expect(last).toHaveTextContent("Süre60 sn");
    expect(last).toHaveTextContent("Paket281");
    expect(last).toHaveTextContent("BaşlangıçBilinmiyor");                    // not reported by this server: unknown, not empty
    expect(last).toHaveTextContent("Kullanıcı durdurdu");
  });

  it("never offers the start action when the API does not allow it", async () => {
    windows();
    await load({ "GET /api/v1/live/snapshot": () => json(200, { ...idle, authorization: { ...idle.authorization, canStart: false } }) });
    const banner = await screen.findByTestId("monitor-idle");
    expect(within(banner).queryByTestId("monitor-start")).toBeNull();
    expect(within(banner).getByTestId("monitor-no-start")).toHaveTextContent(T.monitor.noPermission);
  });

  it("presents the HTTP fallback as current data, not as a lost connection", async () => {
    windows();   // jsdom has no EventSource: the page reads over HTTP
    await load({ "GET /api/v1/live/snapshot": () => json(200, base) });
    expect(await screen.findByTestId("cc-fallback")).toHaveTextContent(T.monitor.pollingTitle);
    expect(screen.queryByTestId("cc-disconnected")).toBeNull();
    expect(screen.getByTestId("kpi-throughput")).toHaveTextContent("42");
  });

  it("treats a missing live API (404) as unsupported, and a 403 as restricted", async () => {
    windows();
    await load();
    await waitFor(() => expect(screen.getByTestId("command-center")).toHaveAttribute("data-live", "absent"));
    expect(screen.getByTestId("kpi-throughput")).toHaveAttribute("data-state", "unsupported");
  });

  it("marks a forbidden live API as restricted", async () => {
    windows();
    await load({ "GET /api/v1/live/snapshot": () => json(403, { error: "forbidden" }) });
    await waitFor(() => expect(screen.getByTestId("command-center")).toHaveAttribute("data-live", "restricted"));
    expect(screen.getByTestId("kpi-devices")).toHaveAttribute("data-state", "restricted");
  });

  it("shows the Windows capture and the registered sensors as two separate facts", async () => {
    windows();
    await load({ "GET /api/v1/live/snapshot": () => json(200, base),
      "GET /api/v1/sensors": () => json(200, { items: [{ ...SENSOR, status: "inactive" }], active_window_minutes: 15 }) });
    await waitFor(() => expect(screen.getByTestId("kpi-sensors")).toHaveAttribute("data-state", "running"));
    expect(screen.getByTestId("kpi-sensors")).not.toHaveTextContent("0/1");
    await waitFor(() => expect(screen.getByTestId("kpi-registered")).toHaveTextContent("0/1"));
  });

  it("shows open incidents as unknown once the server is gone, and reads them again when it is back", async () => {
    windows();
    let up = true;
    const answer = (body: unknown) => () => (up ? json(200, body) : json(503, { error: "gone" }));
    await load({ "GET /api/v1/live/snapshot": answer(idle), "GET /api/v1/incidents/summary": answer(INC_SUMMARY),
      "GET /api/v1/incidents": answer(page([])) });
    const cell = () => screen.getByTestId("kpi-incidents");
    await waitFor(() => expect(cell()).toHaveAttribute("data-state", "value"));
    up = false;
    await waitFor(() => expect(cell()).toHaveAttribute("data-state", "error"), { timeout: 4000 });
    expect(cell()).toHaveTextContent(T.unknown);
    expect(cell()).not.toHaveTextContent(/\d/);
    expect(screen.getByTestId("kpi-registered")).toHaveTextContent(T.kpi.registeredUnknown);
    expect(screen.getByTestId("detector-summary")).toHaveAttribute("data-state", "unknown");
    // One alert with the time of the last answer; the panels only say that they do not know.
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(screen.getByTestId("last-read")).toHaveTextContent(/Son başarılı okuma: \d\d:\d\d:\d\d/);
    expect(screen.queryByRole("button", { name: T.retry })).toBeNull();
    expect(screen.queryByTestId("cc-fallback")).toBeNull();
    up = true;
    await waitFor(() => expect(cell()).toHaveAttribute("data-state", "value"), { timeout: 4000 });
  });
});
