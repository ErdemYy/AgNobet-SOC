import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { floodEvidence, freshLiveAlerts, parseAlert, parseClassification, parseIdsStatus, parseReplayResult, type LiveAlert } from "@/lib/live-ids";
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

  it("never presents a flood alert as a verified DoS or DDoS class", () => {
    const flood = (over: Record<string, unknown> = {}) => parseAlert(alertFixture({ detector: "single_source_flood", category: "availability",
      attackType: "single_source_dos_candidate", rule: "visible_source_packet_rate", metrics: { packets: 2400, natSourceCountUncertain: true }, ...over })) as LiveAlert;
    expect(floodEvidence(flood())).toEqual({ sourcesUnverified: true, evidenceInsufficient: false });
    expect(floodEvidence(flood({ detector: "distributed_flood", metrics: { spoofingOrNatUncertain: true } }))?.sourcesUnverified).toBe(true);
    expect(floodEvidence(flood({ metrics: { independentSourcesVerified: true } }))?.sourcesUnverified).toBe(false);
    const degraded = flood({ dataQuality: { ...alertFixture().dataQuality, status: "degraded", flags: ["capacity_exceeded"] } });
    expect(floodEvidence(degraded)?.evidenceInsufficient).toBe(true);
    expect(floodEvidence(parseAlert(alertFixture()) as LiveAlert)).toBeNull();
  });

  it("reads the optional versioned flood classification and drops a malformed one", () => {
    const c = { schema: "agnobet-flood-classification-v1", candidate: "volumetric_flood", legacyAttackType: "distributed_dos_candidate",
      evidenceQuality: "sufficient", evidenceFlags: [], visibleSources: 40, independentSources: null, sourceAttribution: "unverified",
      verifiedClass: null, displayClass: "flood_unattributed" };
    const base = { detector: "distributed_flood", category: "availability", attackType: "distributed_dos_candidate" };
    const parsed = parseAlert(alertFixture({ ...base, classification: c })) as LiveAlert;
    expect(parsed.classification?.visibleSources).toBe(40);
    expect(floodEvidence(parsed)).toEqual({ sourcesUnverified: true, evidenceInsufficient: false });
    // Older engines omit it; a malformed or unknown-version one never breaks the alert, it is just dropped.
    expect(parseAlert(alertFixture(base))?.classification).toBeUndefined();
    expect(parseAlert(alertFixture({ ...base, classification: { ...c, schema: "v9" } }))?.classification).toBeUndefined();
    expect(parseClassification({ ...c, visibleSources: -1 })).toBeUndefined();
    expect(parseClassification({ ...c, verifiedClass: 7 })).toBeUndefined();
    // A class only counts as verified with verified attribution; insufficient evidence is reported even with an ok window.
    expect(floodEvidence({ ...parsed, classification: { ...parsed.classification!, verifiedClass: "ddos" } })?.sourcesUnverified).toBe(true);
    expect(floodEvidence({ ...parsed, classification: { ...parsed.classification!, verifiedClass: "ddos", sourceAttribution: "verified" } })?.sourcesUnverified).toBe(false);
    expect(floodEvidence({ ...parsed, classification: { ...parsed.classification!, evidenceQuality: "insufficient" } })?.evidenceInsufficient).toBe(true);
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
    const row = within(await screen.findByTestId("ids-alert-detail"));
    expect(screen.getByTestId("ids-alert-severity")).toHaveTextContent("High");
    for (const heading of ["What happened, and when?", "Which traffic?", "Which rule marked it, on what evidence?", "Why is it suspicious?", "What should be checked?"]) expect(row.getByText(heading)).toBeInTheDocument();
    expect(row.getByTestId("ids-alert-gate")).toHaveTextContent("Live candidate");
    expect(row.getByTestId("ids-alert-incident")).toHaveAttribute("href", "/incidents/inc-9");
    expect(row.getByTestId("ids-alert-fingerprint")).toHaveTextContent(SHA);
    expect(row.getByText("portscan_behavior 1.0.0")).toBeInTheDocument();
    expect(screen.getByTestId("ids-shadow")).toHaveTextContent("Observations that are only noted (not alerts)");
    expect(within(screen.getByTestId("ids-alert-list")).queryByText(/single_source_flood/)).toBeNull();
    expect(screen.getAllByTestId("ids-gate-row").map((r) => r.dataset.gate)).toEqual(["live_candidate", "shadow_ready", "blocked"]);
    expect(screen.queryByTestId("ids-replay")).toBeNull(); // analyst: no replay control
  });

  it.each([
    ["offline_replay", "tr", "Kayıttan deneme", "Kontrolün kabul durumu", "Canlı aday"],
    ["offline_replay", "en", "Recorded test", "Acceptance state of the check", "Live candidate"],
    ["lab_live", "tr", "Güvenli deneme", "Kontrolün kabul durumu", "Canlı aday"],
    ["lab_live", "en", "Safe test", "Acceptance state of the check", "Live candidate"],
    ["live", "tr", "Gerçek ağ", "Kontrolün kabul durumu", "Canlı aday"],
    ["live", "en", "Real network", "Acceptance state of the check", "Live candidate"],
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
    const row = within(screen.getByTestId("ids-alert-detail"));
    const badge = row.getByTestId("ids-alert-source");
    expect(badge).toHaveAttribute("data-value", source);
    expect(badge.textContent).toBe(badgeText);
    // A detector not yet verified on a real network says so on every alert.
    expect(row.getByTestId("ids-alert-unverified").textContent).toBe(locale === "tr" ? "Doğrulanmamış" : "Unverified");
    // The detector gate is a labelled detail field, never a badge beside the source.
    const gateField = row.getByTestId("ids-alert-gate");
    expect(gateField.tagName).toBe("DD");
    expect(gateField).toHaveAttribute("data-value", "live_candidate");
    expect(gateField.textContent).toBe(gate);
    expect(gateField.previousElementSibling?.textContent).toBe(gateLabel);
    expect(badge.parentElement).not.toHaveTextContent(gate);
  });

  it.each(["tr", "en"] as const)("shows a flood alert as an unattributed candidate with insufficient evidence (%s)", async (locale) => {
    const flood = alertFixture({ detector: "single_source_flood", category: "availability", attackType: "single_source_dos_candidate",
      rule: "visible_source_packet_rate", metrics: { packets: 2400, natSourceCountUncertain: true },
      dataQuality: { ...alertFixture().dataQuality, status: "degraded", flags: ["incomplete_transport_headers"] } });
    renderWithSession(<LiveAlerts locale={locale} />, "analyst", routes({
      "GET /api/v1/windows/ids/alerts": (url) => json(200, url.searchParams.get("source") === "live" ? { items: [flood], total: 1 } : { items: [], total: 0 }),
    }));
    const row = within(await screen.findByTestId("ids-alert-detail"));
    expect(row.getByTestId("ids-alert-unverified").textContent).toBe(locale === "tr" ? "Doğrulanmamış" : "Unverified");
    expect(row.getByTestId("ids-alert-flood-attribution").querySelector("[data-code]")).toHaveAttribute("data-code", "single_source_dos_candidate");
    expect(row.getByTestId("ids-alert-evidence-insufficient")).toHaveTextContent(locale === "tr" ? "Kanıt yetersiz" : "Insufficient evidence");
    // Legitimate heavy traffic can look like this; the page says so instead of accusing an address.
    expect(row.getByText(locale === "tr" ? "Ne kontrol edilmeli?" : "What should be checked?").nextElementSibling?.textContent).not.toMatch(/engellendi|blocked/i);
  });

  it.each([
    ["tr", "Eksik: Kapasite doldu, Diğer neden", "Bu kayıtta bağlantı denemelerine gelen yanıt ölçülmemiş", "Erişilebilirlik"],
    ["en", "Incomplete: Capacity exceeded, Another reason", "Replies to connection attempts were not measured for this record", "Availability"],
  ] as const)("says in words what an older flood alert cannot tell (%s)", async (locale, quality, replies, category) => {
    // The shape of the LIVE-03 alert (B14): stored before the reply observation existed.
    const flood = alertFixture({ detector: "single_source_flood", category: "availability", attackType: "single_source_dos_candidate",
      rule: "visible_source_packet_rate", metrics: { packets: 3940, natSourceCountUncertain: true },
      dataQuality: { ...alertFixture().dataQuality, status: "degraded", flags: ["capacity_exceeded", "something_new"] } });
    renderWithSession(<LiveAlerts locale={locale} />, "analyst", routes({
      "GET /api/v1/windows/ids/alerts": (url) => json(200, url.searchParams.get("source") === "live" ? { items: [flood], total: 1 } : { items: [], total: 0 }),
    }));
    const row = within(await screen.findByTestId("ids-alert-detail"));
    expect(row.getByTestId("ids-alert-quality")).toHaveTextContent(quality);
    expect(row.getByTestId("ids-alert-quality")).toHaveAttribute("data-code", "degraded capacity_exceeded something_new");
    expect(row.getByTestId("ids-alert-replies-missing")).toHaveTextContent(replies);
    expect(row.getByTestId("ids-alert-category")).toHaveTextContent(category);
    expect(row.getByTestId("ids-alert-flood-state")).not.toHaveTextContent(/[a-z]_[a-z]/);
  });

  it("keeps candidate, evidence quality, visible sources and verified class apart on a flood alert", async () => {
    const flood = alertFixture({ detector: "distributed_flood", category: "availability", attackType: "distributed_dos_candidate",
      rule: "many_source_unsolicited_rate", metrics: { unsolicitedPackets: 4800, visibleSources: 40, spoofingOrNatUncertain: true },
      classification: { schema: "agnobet-flood-classification-v1", candidate: "volumetric_flood", legacyAttackType: "distributed_dos_candidate",
        evidenceQuality: "sufficient", evidenceFlags: [], visibleSources: 40, independentSources: null, sourceAttribution: "unverified",
        verifiedClass: null, displayClass: "flood_unattributed" } });
    renderWithSession(<LiveAlerts locale="tr" />, "analyst", routes({
      "GET /api/v1/windows/ids/alerts": (url) => json(200, url.searchParams.get("source") === "live" ? { items: [flood], total: 1 } : { items: [], total: 0 }),
    }));
    const row = within(await screen.findByTestId("ids-alert-detail"));
    expect(row.getByTestId("ids-alert-flood-state")).toHaveAttribute("data-schema", "agnobet-flood-classification-v1");
    expect(row.getByTestId("ids-alert-flood-quality").textContent).toBe("Yeterli");
    expect(row.getByTestId("ids-alert-flood-visible").textContent).toBe("40");
    expect(row.getByTestId("ids-alert-flood-verified").textContent).toBe("Doğrulanmadı (bağımsız kaynak bilinmiyor)");
    expect(row.queryByTestId("ids-alert-evidence-insufficient")).toBeNull();
  });

  it("shows an honest empty state instead of placeholder alerts", async () => {
    const fetch = stubFetch({
      "GET /api/v1/windows/ids": () => json(200, status({ engine: { ...status().engine, alerts: { live: counts(), offline_replay: counts() }, shadowObservations: [] } })),
      "GET /api/v1/windows/ids/alerts": () => json(200, { items: [], total: 0 }),
    });
    renderWithSession(<LiveAlerts locale="tr" />, "analyst", fetch);
    expect(await screen.findByTestId("ids-empty")).toHaveTextContent("Gerçek ağdan uyarı yok");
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
    const row = within(await screen.findByTestId("ids-alert-detail"));
    fireEvent.change(row.getByLabelText("Reason (optional)"), { target: { value: "lab printer" } });
    fireEvent.click(row.getByTestId("ids-alert-false_positive"));
    await waitFor(() => expect(screen.getByTestId("ids-alert-status")).toHaveAttribute("data-value", "false_positive"));
    expect(sent).toMatchObject({ body: { status: "false_positive", expected_version: 1, reason: "lab printer" } });
    expect((sent as { csrf?: string }).csrf).toBeTruthy();
  });

  it("reports a version conflict instead of overwriting", async () => {
    const fetch = routes({ "POST /api/v1/windows/ids/alerts/al-1/status": () => json(409, { error: "alert_changed" }) });
    renderWithSession(<LiveAlerts locale="en" />, "analyst", fetch);
    fireEvent.click(await screen.findByTestId("ids-alert-acknowledged"));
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
    expect(screen.getByTestId("ids-capture-source")).toHaveTextContent("Güvenli deneme");
    expect(screen.getByTestId("ids-capture-source")).not.toHaveTextContent("Fiziksel");
  });

  it("opens on the source being captured and keeps the user's own choice", async () => {
    const lab = { ...pipeline, source: "lab_live" };
    const fetch = stubFetch({
      "GET /api/v1/windows/ids": () => json(200, status({ liveCapture: { state: "running", pipeline: lab } })),
      "GET /api/v1/windows/ids/alerts": () => json(200, { items: [], total: 0 }),
    });
    renderWithSession(<LiveAlerts locale="tr" />, "analyst", fetch);
    await waitFor(() => expect(screen.getByTestId("ids-source-lab_live")).toHaveAttribute("aria-selected", "true"));
    fireEvent.click(screen.getByTestId("ids-source-live"));
    expect(screen.getByTestId("ids-source-live")).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("ids-source-lab_live")).toHaveAttribute("aria-selected", "false");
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

describe("alert latency (DETECT-02A.2)", () => {
  const lat = {
    schema: "agnobet-detection-latency-v1", packetWindowEndUtc: "2026-12-08T10:00:10+00:00", packetClock: "pcap_header_host_utc",
    decision: { stage: "detector_decision", utc: "2026-12-08T10:00:10.100000Z", utcDomain: "sensor-host-utc", monotonic: 10.1, clockDomain: "sensor-proc/aa" },
    persisted: { stage: "alert_persisted", utc: "2026-12-08T10:00:10.104000Z", utcDomain: "sensor-host-utc", monotonic: 10.104, clockDomain: "sensor-proc/aa" },
  };

  it("parses latency on alerts and leaves legacy alerts unchanged", () => {
    expect(parseAlert(alertFixture({ latency: lat }))?.latency?.persisted.stage).toBe("alert_persisted");
    const legacy = parseAlert(alertFixture());
    expect(legacy).not.toBeNull();
    expect(legacy?.latency).toBeUndefined();
    const broken = parseAlert(alertFixture({ latency: { ...lat, decision: null } }));
    expect(broken).not.toBeNull();
    expect(broken?.latency).toBeUndefined();
  });

  it("stamps the first render of a measured alert in the DOM and nothing else", async () => {
    const served = { stage: "alert_served", utc: "2026-12-08T10:00:11.000000Z", utcDomain: "sensor-host-utc", monotonic: 11, clockDomain: "sensor-proc/aa" };
    renderWithSession(<LiveAlerts locale="en" />, "analyst", stubFetch({
      "GET /api/v1/windows/ids": () => json(200, status()),
      "GET /api/v1/windows/ids/alerts": (url) => json(200, url.searchParams.get("source") === "live"
        ? { items: [alertFixture({ latency: lat })], total: 1, timing: served } : { items: [], total: 0 }),
    }));
    const row = await screen.findByTestId("ids-alert");
    await waitFor(() => expect(row.dataset.visibleClock).toMatch(/^browser\//));
    const el = row;
    expect(el.dataset.servedUtc).toBe(served.utc);
    expect(Number.isNaN(Date.parse(el.dataset.visibleUtc ?? ""))).toBe(false);
    expect(el.dataset.visibleState).toBe(document.visibilityState);
    // The research reader consumes exactly these attributes (shared fixture).
    const fixture = JSON.parse(readFileSync(resolve(process.cwd(), "../../research/validation/tests/latency_row.json"), "utf8")) as Record<string, string>;
    expect(Object.keys(el.dataset).sort()).toEqual(Object.keys(fixture).sort());
    expect([el.dataset.servedMonotonic, el.dataset.servedClock]).toEqual(["11", "sensor-proc/aa"]);
  });

  it("keeps the first stamp when the row is mounted again", async () => {
    const routes = () => stubFetch({
      "GET /api/v1/windows/ids": () => json(200, status()),
      "GET /api/v1/windows/ids/alerts": () => json(200, { items: [alertFixture({ id: "al-remount", latency: lat })], total: 1 }),
    });
    const first = renderWithSession(<LiveAlerts locale="en" />, "analyst", routes());
    const before = { ...(await screen.findByTestId("ids-alert")).dataset };
    first.unmount();
    await new Promise((r) => setTimeout(r, 15));
    renderWithSession(<LiveAlerts locale="en" />, "analyst", routes());
    expect({ ...(await screen.findByTestId("ids-alert")).dataset }).toEqual(before);
  });
});
