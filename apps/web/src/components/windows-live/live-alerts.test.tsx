import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { freshLiveAlerts, parseAlert, parseIdsStatus, parseReplayResult, type LiveAlert } from "@/lib/live-ids";
import { parseSummary } from "@/lib/detections";
import { SUMMARY } from "@/lib/detections.fixtures";
import { headerOf, json, renderWithSession, stubFetch } from "@/test-utils";
import { LiveAlerts, NOTIFY_KEY } from "./live-alerts";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

const SHA = "a".repeat(64);
const alertFixture = (over: Record<string, unknown> = {}) => ({
  id: "al-1", source: "live", detector: "portscan_behavior", detectorVersion: "1.0.0", gate: "live_candidate",
  liveVerified: false, category: "reconnaissance", attackType: "port_scan", rule: "vertical_tcp_probe",
  severity: "high", confidence: 0.9, mitre: ["T1046"], firstSeen: "2026-12-08T10:00:00Z", lastSeen: "2026-12-08T10:00:09Z",
  window: { start: "2026-12-08T10:00:00Z", end: "2026-12-08T10:00:10Z", seconds: 10 },
  sourceEndpoint: "IPv4 · 1a2b3c4d", destinationEndpoint: "IPv4 · 5e6f7a8b", destinationPort: null,
  metrics: { distinctPorts: 999, payloadAnsweredShare: 0 },
  conditions: [{ metric: "distinct_probed_ports", operator: ">=", threshold: 20, observed: 999, met: true }],
  reason: { en: "999 ports probed", tr: "999 port yoklandı" },
  dataQuality: { status: "ok", flags: [], packets: 2028, incompleteTransportRatio: 0, timestampRegressions: 0, capacityEvents: 0, snaplenBytes: 128 },
  evidence: { windowSha256: SHA, captureSession: "abcd", samples: [
    { index: 4, time: "2026-12-08T10:00:01Z", source: "IPv4 · 1a2b3c4d", destination: "IPv4 · 5e6f7a8b", sourcePort: 40000, destinationPort: 22, protocol: "TCP", tcpFlags: 2 }] },
  evidenceRefs: ["live_capture:abcd"], dedupKey: "d".repeat(24), occurrences: 2, status: "new", version: 1,
  createdAt: "2026-12-08T10:00:10Z", updatedAt: "2026-12-08T10:00:10Z", isSynthetic: false, shadowMode: false,
  incidentId: "inc-9", history: [{ status: "new", at: "2026-12-08T10:00:10Z", actor: null, actorType: "alert_engine", reason: null }],
  ...over,
});

const counts = (over: Record<string, unknown> = {}) => ({
  total: 0, open: 0, byStatus: { new: 0, acknowledged: 0, false_positive: 0, closed: 0 },
  bySeverity: {}, decisions: {}, lastAlertAt: null, ...over,
});
const detectors = [
  { id: "portscan_behavior", kind: "rule", version: "1.0.0", category: "reconnaissance", attackType: "port_scan", gate: "live_candidate",
    liveAlert: true, observability: "headers", falsePositiveRisk: "low", acceptance: { basis: "offline", criteria: "3/3 episodes, 0 FP", liveVerified: false } },
  { id: "ddos_relative_window", kind: "model", version: "1.0", category: "availability", attackType: "ddos", gate: "shadow_ready",
    liveAlert: false, observability: "flows", falsePositiveRisk: "nat", acceptance: { basis: "offline", criteria: "independent validation pending", liveVerified: false } },
  { id: "ctu13_botnet_model", kind: "model", version: "1", category: "c2", attackType: "botnet", gate: "blocked",
    liveAlert: false, observability: "flows", falsePositiveRisk: "high", acceptance: { basis: "cross-network failed", criteria: "n/a", liveVerified: false } },
];
const shadowRow = {
  id: "sh-1", decision: "shadow", source: "offline_replay", detector: "single_source_flood", detectorVersion: "1.0.0", gate: "shadow_ready",
  rule: "visible_source_packet_rate", attackType: "dos", severity: "medium", confidence: 0.5, firstSeen: "2026-12-08T10:00:00Z",
  lastSeen: "2026-12-08T10:00:10Z", sourceEndpoint: "IPv4 · ffff", destinationEndpoint: null, destinationPort: 80, metrics: {},
  reason: { en: "rate", tr: "oran" }, dataQuality: {}, dedupKey: "x", occurrences: 1, liveAlert: false,
};
const status = (over: Record<string, unknown> = {}) => ({
  gates: [], detectors,
  engine: { alerts: { live: counts({ total: 1, open: 1, byStatus: { new: 1, acknowledged: 0, false_positive: 0, closed: 0 } }), offline_replay: counts() },
    shadowObservations: [shadowRow], policy: { cooldownSeconds: 300, rateWindowSeconds: 60, ratePerDetector: 10, rateGlobal: 30, maxAlerts: 500, alertSources: [] }, persistErrors: 0 },
  liveCapture: { state: "stopped", pipeline: null }, lastReplay: null, replayCases: ["portscan", "dos", "ddos"],
  engines: { suricata: "blocked", zeek: "blocked" }, ...over,
});
const pipeline = { source: "offline_replay", packets: 2028, parsed: 2028, nonIp: 0, incompleteTransportHeaders: 0, timestampRegressions: 0,
  capacityEvents: 0, stateItems: 10, stateBudget: 120000, ringSize: 2028, ringCapacity: 2048, signals: 1 };

afterEach(() => { window.localStorage.clear(); });

describe("live IDS parsers", () => {
  it("accepts a valid live alert and rejects synthetic, shadow or ungated payloads", () => {
    expect(parseAlert(alertFixture())?.incidentId).toBe("inc-9");
    expect(parseAlert(alertFixture({ isSynthetic: true }))).toBeNull();
    expect(parseAlert(alertFixture({ shadowMode: true }))).toBeNull();
    expect(parseAlert(alertFixture({ source: "lab_simulation" }))).toBeNull();
    expect(parseAlert(alertFixture({ gate: "shadow_ready" }))).toBeNull();
    expect(parseAlert(alertFixture({ gate: "live_candidate", liveVerified: true }))).toBeNull();
    expect(parseAlert(alertFixture({ evidence: { windowSha256: "short", samples: [] } }))).toBeNull();
    // A degraded window must name its flags.
    expect(parseAlert(alertFixture({ dataQuality: { ...alertFixture().dataQuality, status: "degraded", flags: [] } }))).toBeNull();
  });

  it("parses status, rejects a detector that alerts from a Shadow gate, and keeps replay out of live", () => {
    const s = parseIdsStatus(status());
    expect(s?.counts.live.open).toBe(1);
    expect(s?.engines).toEqual({ suricata: "blocked", zeek: "blocked" });
    const bad = status({ detectors: [{ ...detectors[1], liveAlert: true }] });
    expect(parseIdsStatus(bad)).toBeNull();
    const replay = { source: "offline_replay", case: "portscan", id: "r1", time: "t", signals: 1, decisions: { alerted: 1 },
      alertIds: ["al-2"], incidentIds: [], liveCounted: false, elapsedMs: 4, pipeline };
    expect(parseReplayResult(replay)?.liveCounted).toBe(false);
    expect(parseReplayResult({ ...replay, liveCounted: true })).toBeNull();
    expect(parseReplayResult({ ...replay, source: "live" })).toBeNull();
  });

  it("notifies only for new live alerts after the first poll", () => {
    const a = parseAlert(alertFixture()) as LiveAlert;
    const r = parseAlert(alertFixture({ id: "al-2", source: "offline_replay", evidenceRefs: [] })) as LiveAlert;
    expect(freshLiveAlerts(null, [a])).toEqual([]);
    expect(freshLiveAlerts(new Set(), [a, r]).map((x) => x.id)).toEqual(["al-1"]);
    expect(freshLiveAlerts(new Set(["al-1"]), [a])).toEqual([]);
  });

  it("keeps virtual lab alerts apart from live ones", () => {
    const lab = parseAlert(alertFixture({ id: "al-lab", source: "lab_live", evidenceRefs: [] })) as LiveAlert;
    expect(lab.source).toBe("lab_live");
    expect(freshLiveAlerts(new Set(), [lab])).toEqual([]);           // never notified as a live alert
    const s = parseIdsStatus(status());                                  // older API without lab counters
    expect(s?.counts.lab_live.total).toBe(0);
    const withLab = parseIdsStatus(status({ engine: { ...status().engine, alerts: { ...status().engine.alerts,
      lab_live: counts({ total: 1, open: 1, byStatus: { new: 1, acknowledged: 0, false_positive: 0, closed: 0 } }) } } }));
    expect(withLab?.counts.lab_live.open).toBe(1);
    expect(withLab?.counts.live.total).toBe(1);
    expect(parseSummary({ ...SUMMARY, by_origin: { ...SUMMARY.by_origin, lab_live: 2 } })?.by_origin.lab_live).toBe(2);
  });

  it("keeps older signal summaries without live counters compatible", () => {
    expect(parseSummary(SUMMARY)?.by_origin).toEqual({ derived: 1, lab_simulation: 1, live: 0, lab_live: 0, offline_replay: 0 });
    expect(parseSummary({ ...SUMMARY, by_origin: { ...SUMMARY.by_origin, live: 3, offline_replay: 2 } })?.by_origin.live).toBe(3);
    expect(parseSummary({ ...SUMMARY, by_origin: { ...SUMMARY.by_origin, live: "x" } })).toBeNull();
  });
});

describe("LiveAlerts", () => {
  function routes(extra: Record<string, Parameters<typeof stubFetch>[0][string]> = {}) {
    return stubFetch({
      "GET /api/v1/windows/ids": () => json(200, status()),
      "GET /api/v1/windows/ids/alerts": (url) => json(200, url.searchParams.get("source") === "live"
        ? { items: [alertFixture()], total: 1 } : { items: [], total: 0 }),
      ...extra,
    });
  }

  it("shows the real live alert with evidence, incident link, gates and Shadow rows kept apart", async () => {
    renderWithSession(<LiveAlerts locale="en" />, "analyst", routes());
    const row = within(await screen.findByTestId("ids-alert"));
    expect(row.getByTestId("ids-alert-severity")).toHaveTextContent("High");
    expect(row.getByTestId("ids-alert-gate")).toHaveTextContent("Live candidate");
    expect(row.getByTestId("ids-alert-incident")).toHaveAttribute("href", "/incidents/inc-9");
    expect(row.getByTestId("ids-alert-fingerprint")).toHaveTextContent(SHA);
    expect(row.getByText("portscan_behavior v1.0.0")).toBeInTheDocument();
    expect(screen.getByTestId("ids-shadow")).toHaveTextContent("Shadow observations (not alerts)");
    expect(within(screen.getByTestId("ids-alert-list")).queryByText(/single_source_flood/)).toBeNull();
    expect(screen.getAllByTestId("ids-gate-row").map((r) => r.dataset.gate)).toEqual(["live_candidate", "shadow_ready", "blocked"]);
    expect(screen.queryByTestId("ids-replay")).toBeNull(); // analyst: no replay control
  });

  it.each([
    ["offline_replay", "tr", "Offline replay · canlı sayılmaz", "Dedektör doğrulama kapısı", "Canlı aday"],
    ["offline_replay", "en", "Offline replay · not live", "Detector validation gate", "Live candidate"],
    ["lab_live", "tr", "Sanal lab · canlı sayılmaz", "Dedektör doğrulama kapısı", "Canlı aday"],
    ["lab_live", "en", "Virtual lab · not live", "Detector validation gate", "Live candidate"],
    ["live", "tr", "Canlı · fiziksel ağ", "Dedektör doğrulama kapısı", "Canlı aday"],
    ["live", "en", "Live · physical network", "Detector validation gate", "Live candidate"],
  ] as const)("labels a %s alert (%s) by its source and keeps the detector gate out of the badges", async (source, locale, badgeText, gateLabel, gate) => {
    const fetch = stubFetch({
      "GET /api/v1/windows/ids": () => json(200, status()),
      "GET /api/v1/windows/ids/alerts": (url) => json(200, url.searchParams.get("source") === source
        ? { items: [source === "live" ? alertFixture() : alertFixture({ id: "al-r", source, evidenceRefs: [], incidentId: null })], total: 1 } : { items: [], total: 0 }),
    });
    renderWithSession(<LiveAlerts locale={locale} />, "analyst", fetch);
    fireEvent.click(await screen.findByTestId(`ids-source-${source}`));
    const card = await screen.findByTestId("ids-alert");
    expect(card).toHaveAttribute("data-source", source);
    const row = within(card);
    const badge = row.getByTestId("ids-alert-source");
    expect(badge).toHaveAttribute("data-value", source);
    expect(badge.textContent).toBe(badgeText);
    // A detector not yet verified on a real network says so on every alert.
    expect(row.getByTestId("ids-alert-unverified").textContent).toBe(locale === "tr" ? "Doğrulanmamış" : "Unverified");
    // Only a physical live capture gets the live (primary) tone.
    expect(badge.className.includes("text-[#8299ff]")).toBe(source === "live");
    // The detector gate is a labelled detail field, never a badge beside the source.
    const gateField = row.getByTestId("ids-alert-gate");
    expect(gateField.tagName).toBe("DD");
    expect(gateField).toHaveAttribute("data-value", "live_candidate");
    expect(gateField.textContent).toBe(gate);
    expect(gateField.previousElementSibling?.textContent).toBe(gateLabel);
    expect(badge.parentElement).not.toHaveTextContent(gate);
  });

  it("shows an honest empty state instead of placeholder alerts", async () => {
    const fetch = stubFetch({
      "GET /api/v1/windows/ids": () => json(200, status({ engine: { ...status().engine, alerts: { live: counts(), offline_replay: counts() }, shadowObservations: [] } })),
      "GET /api/v1/windows/ids/alerts": () => json(200, { items: [], total: 0 }),
    });
    renderWithSession(<LiveAlerts locale="tr" />, "analyst", fetch);
    expect(await screen.findByTestId("ids-empty")).toHaveTextContent("Canlı alarm üretilmedi");
    expect(screen.queryByTestId("ids-alert")).toBeNull();
  });

  it("sends the analyst decision with expected_version and the optional reason", async () => {
    let sent: unknown = null;
    const fetch = routes({
      "POST /api/v1/windows/ids/alerts/al-1/status": (_url, init) => {
        sent = { body: JSON.parse(String(init.body)), csrf: headerOf(init, "X-CSRF-Token") };
        return json(200, alertFixture({ status: "false_positive", version: 2 }));
      },
    });
    renderWithSession(<LiveAlerts locale="en" />, "analyst", fetch);
    const row = within(await screen.findByTestId("ids-alert"));
    fireEvent.change(row.getByLabelText("Reason (optional)"), { target: { value: "lab printer" } });
    fireEvent.click(row.getByTestId("ids-alert-false_positive"));
    await waitFor(() => expect(screen.getByTestId("ids-alert-status")).toHaveAttribute("data-value", "false_positive"));
    expect(sent).toMatchObject({ body: { status: "false_positive", expected_version: 1, reason: "lab printer" } });
    expect((sent as { csrf?: string }).csrf).toBeTruthy();
  });

  it("reports a version conflict instead of overwriting", async () => {
    const fetch = routes({ "POST /api/v1/windows/ids/alerts/al-1/status": () => json(409, { error: "alert_changed" }) });
    renderWithSession(<LiveAlerts locale="en" />, "analyst", fetch);
    fireEvent.click(within(await screen.findByTestId("ids-alert")).getByTestId("ids-alert-acknowledged"));
    expect(await screen.findByTestId("ids-error")).toHaveTextContent("changed elsewhere");
  });

  it("lets an admin run an offline replay that is labelled and not counted as live", async () => {
    const fetch = routes({
      "POST /api/v1/windows/ids/replay": () => json(200, { source: "offline_replay", case: "portscan", id: "r1", time: "t", signals: 1,
        decisions: { alerted: 1 }, alertIds: ["al-2"], incidentIds: [], liveCounted: false, elapsedMs: 5, pipeline }),
    });
    renderWithSession(<LiveAlerts locale="en" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("ids-replay-portscan"));
    expect(await screen.findByTestId("ids-replay-result")).toHaveTextContent("Not counted as live");
    await waitFor(() => expect(screen.getByTestId("ids-source-offline_replay")).toHaveAttribute("aria-selected", "true"));
  });

  it("hides the replay controls when the package carries no replay capture, and says why when some are missing", async () => {
    const none = routes({ "GET /api/v1/windows/ids": () => json(200, status({ replayAvailable: { portscan: false, dos: false, ddos: false } })) });
    const view = renderWithSession(<LiveAlerts locale="tr" />, "admin", none);
    await waitFor(() => expect(none).toHaveBeenCalled());
    await screen.findByTestId("ids-gates");
    expect(screen.queryByTestId("ids-replay")).toBeNull();                                     // no dead buttons
    view.unmount();
    const some = routes({ "GET /api/v1/windows/ids": () => json(200, status({ replayAvailable: { portscan: true, dos: false, ddos: false } })) });
    renderWithSession(<LiveAlerts locale="tr" />, "admin", some);
    expect(await screen.findByTestId("ids-replay-not-distributed")).toHaveTextContent(/dağıtıma dahil değil/);
    expect(screen.getByTestId("ids-replay-dos")).toBeDisabled();
    expect(screen.getByTestId("ids-replay-portscan")).toBeEnabled();
  });

  it("treats an older status without availability as runnable and rejects a malformed one", () => {
    expect(parseIdsStatus(status())?.replayAvailable).toEqual({ portscan: true, dos: true, ddos: true });
    expect(parseIdsStatus(status({ replayAvailable: { portscan: true, dos: false, ddos: true } }))?.replayAvailable.dos).toBe(false);
    expect(parseIdsStatus(status({ replayAvailable: { portscan: "yes" } }))).toBeNull();
  });

  it("translates the stopped capture state and names the isolated lab as the capture source", async () => {
    const lab = { ...pipeline, source: "lab_live" };
    const fetch = stubFetch({
      "GET /api/v1/windows/ids": () => json(200, status({ liveCapture: { state: "running", pipeline: lab } })),
      "GET /api/v1/windows/ids/alerts": () => json(200, { items: [], total: 0 }),
    });
    renderWithSession(<LiveAlerts locale="tr" />, "analyst", fetch);
    const card = await screen.findByTestId("ids-capture");
    expect(card).not.toHaveTextContent("running");
    expect(screen.getByTestId("ids-capture-source")).toHaveAttribute("data-source", "lab_live");
    expect(screen.getByTestId("ids-capture-source")).toHaveTextContent("Sanal lab (izole)");
    expect(screen.getByTestId("ids-capture-source")).not.toHaveTextContent("Fiziksel");
  });

  it("shows a stopped capture in the user's language, never the raw state", async () => {
    renderWithSession(<LiveAlerts locale="tr" />, "analyst", routes());
    const tr = await screen.findByTestId("ids-capture");
    expect(tr).not.toHaveTextContent(/stopped/);
    expect(tr).toHaveTextContent("Durduruldu");
  });

  it("rejects a pipeline that claims an unknown capture source", () => {
    const s = parseIdsStatus(status({ liveCapture: { state: "running", pipeline: { ...pipeline, source: "physical" } } }));
    expect(s?.liveCapture.pipeline?.source ?? null).toBeNull();
  });

  it("keeps notifications off until the user opts in", async () => {
    renderWithSession(<LiveAlerts locale="en" />, "analyst", routes());
    const box = await screen.findByTestId("ids-notify");
    expect(box).not.toBeChecked();
    expect(window.localStorage.getItem(NOTIFY_KEY)).toBeNull();
  });
});
