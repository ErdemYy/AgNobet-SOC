import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { headerOf, json, renderWithSession, stubFetch, type Route } from "@/test-utils";
import { demoStudioLabels } from "@/i18n/demo-studio";
import { DemoStudio } from "./demo-studio";

vi.mock("next/navigation", () => ({ usePathname: () => "/demo" }));

const SHA = "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c";
const scenario = (id: string, key: string, kind: string, status: string, extra: Record<string, unknown> = {}) => ({
  id, key, kind, status, category: "reconnaissance", engine: "zeek+behaviour", rules: [], recording: null, source: "lab_simulation",
  reasons: [], verified: {}, mitre: [], links: [], ...extra,
});
const catalog = (over: Record<string, unknown> = {}) => ({
  internetRequired: false, maxUploadBytes: 64 * 1024 * 1024,
  scenarios: [
    scenario("01", "portscan", "signals", "ready", { mitre: ["T1046"], recording: "lab-fixture", verified: { signals: 1, severity: ["medium"], origin: ["lab_simulation"] } }),
    scenario("04", "ssh", "signals", "limited", { reasons: ["recording_missing", "signal_missing:ssh_bruteforce.ssh_connection_burst"], verified: { signals: 1 } }),
    scenario("08", "normal", "normal", "ready", { verified: { events: 24, behaviouralSignals: 0, signatureCanary: 1 } }),
    scenario("10", "live_portscan", "live", "blocked", { reasons: ["bitlocker_protection_on"], source: "lab_live" }),
  ],
  recordings: [{ id: "lab-fixture", file: "agnobet-lab-fixture.pcap", sha256: SHA, size: 3136, packets: 36, origin: "lab_simulation",
    classification: "lab_fixture", synthetic: true, source: "agnobet_ingest.fixture", license: "project_own", engines: ["suricata", "zeek"],
    available: true, integrity: "verified", inSoc: true },
  { id: "cicids2017-portscan", file: "portscan.pcap", sha256: "6c529ee4a0e8994ae81399dfb512fc0cab955f12fd5fae77e7c4201cf26c3e84", size: 146412,
    packets: 2028, origin: "pcap_replay", classification: "public_dataset", synthetic: false, source: "CIC-IDS2017", license: "UNB CIC: citation required",
    engines: ["live_ids_replay"], available: false, integrity: "recording_missing", inSoc: false, distribution: "not_distributed", required: false }],
  ...over,
});
const conditions = (ok: boolean) => ["bitlocker_protection_on", "isolation_attestation", "memory"].map(id => ({ id, ok }));
const health = (startEnabled = false, analysisAvailable = true) => ({
  checks: [{ id: "suricata", ok: true }, { id: "zeek", ok: false }, { id: "internet", ok: true, detail: "not_required" }],
  liveLab: { conditions: conditions(startEnabled), startEnabled, requiresAdmin: true, requiresExplicitConsent: true, armed: false, pipelineState: "idle" },
  fallbackAvailable: true, analysisAvailable,
});
const recorded = { label: "recorded", integrity: "verified", recordedAt: "2026-12-11", incidents: [{ severity: "high", rules: ["repeated_activity"], signals: 1, mitre: ["T1071.004"], detectors: ["dns_tunneling"],
    titleTr: "10.30.0.77 kaynağından olası DNS tünelleme", titleEn: "Possible DNS tunnelling from 10.30.0.77" },
    { severity: "low", rules: ["repeated_activity"], signals: 1, mitre: [] }],
  udpIcmpShadow: { total: { tp: 409, fp: 0, tn: 7036, fn: 0 } },
  runs: {
    "lab-fixture": { runId: "r1", events: 24, pcapSha256: SHA, eventKinds: { flow: 12 }, engines: {}, manifestSha256: SHA,
      signals: [{ detector: "ids_signature", rule: "suricata_sid_9000001", severity: "low", mitre: [], detectedAt: "x", evidence: 1 }] },
    "detection-scenarios": { runId: "r2", events: 837, pcapSha256: SHA, eventKinds: {}, engines: {}, manifestSha256: SHA,
      signals: [{ detector: "port_scan", rule: "vertical_port_scan", severity: "medium", mitre: ["T1046"], detectedAt: "x", evidence: 3 }] },
  } };
const analysis = { label: "analysed_now", liveCounted: false, duplicate: false, sha256: SHA, displayName: "agnobet-lab-fixture.pcap",
  recording: "lab-fixture", publishedToSoc: false, socReason: "bytes_already_in_soc", addedEvents: 0, elapsedMs: 812, signals: [],
  comparison: { recordedRunId: "r1", eventKindsMatch: true, suricataLogsMatch: true, recordedSignals: 1 },
  run: { runId: "r9", origin: "lab_simulation", classification: "lab_fixture", pcapSha256: SHA, events: 24, eventKinds: { flow: 12 },
    engines: { suricata: { version: "8.0.8", status: "succeeded", logFiles: {} } } } };

function routes(over: Record<string, Route> = {}, h = health()) {
  return stubFetch({
    "GET /api/v1/demo/catalog": () => json(200, catalog()),
    "GET /api/v1/demo/health": () => json(200, h),
    "GET /api/v1/demo/recorded": () => json(200, recorded),
    ...over,
  });
}

describe("Demo Studio scenario library", () => {
  it.each(["tr", "en"] as const)("shows statuses and MITRE from the API, never from the list (%s)", async locale => {
    const t = demoStudioLabels[locale];
    renderWithSession(<DemoStudio locale={locale} />, "analyst", routes());
    expect(await screen.findByTestId("scenario-01")).toHaveTextContent(t.scenarios.portscan!.title);
    const statuses = screen.getAllByTestId("scenario-status").map(e => e.getAttribute("data-status"));
    expect(statuses.slice(0, 4)).toEqual(["ready", "limited", "ready", "blocked"]);
    expect(screen.getByTestId("scenario-mitre")).toHaveTextContent("T1046");
    fireEvent.click(screen.getByTestId("scenario-04"));
    expect(screen.getByTestId("scenario-mitre")).toHaveTextContent(t.fields.noMitre);
    const reasons = screen.getByTestId("scenario-reasons");
    expect(reasons).toHaveTextContent(t.reasons.recording_missing!);
    expect(reasons).toHaveTextContent(`${t.reasons.signal_missing} ssh_bruteforce.ssh_connection_burst`);
    expect(reasons).not.toHaveTextContent("recording_missing");
    fireEvent.click(screen.getByTestId("scenario-10"));
    expect(screen.getByTestId("scenario-reasons")).toHaveTextContent(`${t.live.notOk}: ${t.live.condition.bitlocker_protection_on}`);
  });

  it("refuses a catalogue that claims a live offline source", async () => {
    const bad = catalog();
    (bad.scenarios[0] as Record<string, unknown>).source = "live";
    renderWithSession(<DemoStudio locale="en" />, "admin", routes({ "GET /api/v1/demo/catalog": () => json(200, bad) }));
    expect(await screen.findByTestId("demo-unavailable")).toBeVisible();
  });

  it("keeps analysis admin-only", async () => {
    renderWithSession(<DemoStudio locale="en" />, "analyst", routes());
    expect(await screen.findByTestId("scenario-analyse")).toBeDisabled();
    fireEvent.click(screen.getByTestId("demo-tab-pcap"));
    expect(screen.getByTestId("pcap-input")).toBeDisabled();
    expect(screen.getByTestId("pcap-input").className).toContain("disabled:opacity-50");
  });

  it.each(["tr", "en"] as const)("shows licences in the interface language (%s)", async locale => {
    const t = demoStudioLabels[locale];
    renderWithSession(<DemoStudio locale={locale} />, "analyst", routes());
    fireEvent.click(await screen.findByTestId("demo-tab-pcap"));
    expect(screen.getByTestId("recording-lab-fixture")).toHaveTextContent(`${t.licenseOwn} (agnobet_ingest.fixture)`);
    expect(screen.getByTestId("recording-cicids2017-portscan")).toHaveTextContent(t.licenseCic);
    // Phase 4J-R: the CIC excerpt is catalogued (hash kept) but marked as not distributed, with no analyse action.
    const row = screen.getByTestId("recording-cicids2017-portscan");
    expect(row).toHaveTextContent(t.pcap.notDistributed);
    expect(screen.getByTestId("not-distributed-cicids2017-portscan")).toHaveTextContent(t.pcap.notDistributedNote);
    expect(row).toHaveTextContent("6c529ee4a0e8");
    expect(within(row).queryByRole("button")).toBeNull();
    expect(screen.queryByTestId("not-distributed-lab-fixture")).toBeNull();
  });

  it.each(["tr", "en"] as const)("keeps health green when only the optional CIC recordings are absent (%s)", async locale => {
    const t = demoStudioLabels[locale];
    const h = { ...health(), checks: [{ id: "recordings", ok: true, detail: [] },
      { id: "external_recordings", ok: true, optional: true, detail: { available: [], notDistributed: ["cicids2017-portscan", "cicids2017-dos", "cicids2017-ddos"] } }] };
    renderWithSession(<DemoStudio locale={locale} />, "analyst", routes({}, h as unknown as ReturnType<typeof health>));
    fireEvent.click(await screen.findByTestId("demo-tab-health"));
    expect(screen.getByTestId("check-recordings")).toHaveTextContent(t.health.ok);
    const external = screen.getByTestId("check-external_recordings");
    expect(external).toHaveAttribute("data-ok", "true");
    expect(external).toHaveTextContent(t.health.optional);
    expect(external).not.toHaveTextContent(t.health.notOk);
    expect(screen.getByTestId("external-note")).toHaveTextContent(t.health.externalNote(3));
  });

  it("moves between sections with the keyboard", async () => {
    renderWithSession(<DemoStudio locale="en" />, "analyst", routes());
    const first = await screen.findByTestId("demo-tab-library");
    fireEvent.keyDown(first, { key: "ArrowRight" });
    expect(screen.getByTestId("demo-tab-pcap")).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("demo-tab-pcap")).toHaveFocus();
    fireEvent.keyDown(screen.getByTestId("demo-tab-pcap"), { key: "End" });
    expect(screen.getByTestId("demo-tab-health")).toHaveAttribute("aria-selected", "true");
  });
});

describe("Demo Studio PCAP analysis", () => {
  it("runs a catalogued recording through the real endpoint and labels the result as offline", async () => {
    const post = vi.fn(() => json(200, analysis));
    renderWithSession(<DemoStudio locale="tr" />, "admin", routes({ "POST /api/v1/demo/recordings/lab-fixture/analyze": post }));
    const button = await screen.findByTestId("scenario-analyse");
    await vi.waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    const result = await screen.findByTestId("analysis-result");
    expect(result).toHaveAttribute("data-origin", "lab_simulation");
    expect(result).toHaveTextContent(demoStudioLabels.tr.pcap.notPublished);
    expect(screen.getByTestId("analysis-comparison")).toHaveTextContent("eşleşti");
    expect(post).toHaveBeenCalledTimes(1);
  });

  it("uploads the chosen file as raw PCAP with CSRF and a header name, and falls back to recorded results on refusal", async () => {
    const post = vi.fn((...args: Parameters<Route>) => (void args, json(409, { error: "disk_encryption_not_verified" })));
    renderWithSession(<DemoStudio locale="en" />, "admin", routes({ "POST /api/v1/demo/pcap": post }));
    fireEvent.click(await screen.findByTestId("demo-tab-pcap"));
    const file = new File([new Uint8Array([0xd4, 0xc3, 0xb2, 0xa1])], "usb capture.pcap");
    fireEvent.change(screen.getByTestId("pcap-input"), { target: { files: [file] } });
    expect(await screen.findByTestId("pcap-error")).toHaveTextContent(/disk encryption is verified/);
    const fallback = screen.getByTestId("recorded-fallback");
    expect(fallback).toHaveTextContent("Previously recorded analysis");
    expect(fallback).toHaveTextContent("not a new analysis");
    const init = post.mock.calls[0]![1];
    expect(headerOf(init, "Content-Type")).toBe("application/vnd.tcpdump.pcap");
    expect(headerOf(init, "X-Upload-Name")).toBe("usb%20capture.pcap");
    expect(headerOf(init, "X-CSRF-Token")).toBeTruthy();
    expect(init.body).toBeInstanceOf(Blob);
  });

  it("refuses an analysis payload that counts as live", async () => {
    const live = { ...analysis, liveCounted: true };
    renderWithSession(<DemoStudio locale="en" />, "admin", routes({ "POST /api/v1/demo/recordings/lab-fixture/analyze": () => json(200, live) }));
    const button = await screen.findByTestId("scenario-analyse");
    await vi.waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    fireEvent.click(screen.getByTestId("demo-tab-pcap"));
    expect(await screen.findByTestId("pcap-error")).toBeVisible();
    expect(screen.queryByTestId("analysis-result")).toBeNull();
  });

  it("shows recorded results when engines are not available, clearly labelled", async () => {
    renderWithSession(<DemoStudio locale="tr" />, "analyst", routes({}, health(false, false)));
    fireEvent.click(await screen.findByTestId("demo-tab-pcap"));
    expect(await screen.findByTestId("recorded-fallback")).toHaveTextContent("Önceden kaydedilmiş analiz");
  });
});

describe("Demo Studio normal traffic and health", () => {
  it("shows the real baseline counts and that internet is not required", async () => {
    renderWithSession(<DemoStudio locale="en" />, "analyst", routes());
    fireEvent.click(await screen.findByTestId("demo-tab-normal"));
    expect(await screen.findByTestId("normal-baseline")).toHaveTextContent("0 behavioural signals");
    expect(screen.getByTestId("normal-baseline")).toHaveTextContent("1 signature canary");
    fireEvent.click(screen.getByTestId("demo-tab-health"));
    expect(screen.getByTestId("check-internet")).toHaveTextContent("Not required");
    expect(screen.getByTestId("check-zeek")).toHaveAttribute("data-ok", "false");
  });
});

describe("Demo Studio isolated live lab", () => {
  it("keeps start disabled while any condition is unmet", async () => {
    const post = vi.fn(() => json(200, {}));
    renderWithSession(<DemoStudio locale="en" />, "admin", routes({ "POST /api/v1/windows/ids/spool/start": post }));
    fireEvent.click(await screen.findByTestId("demo-tab-live"));
    expect(await screen.findByTestId("live-start")).toBeDisabled();
    expect(screen.getByTestId("condition-bitlocker_protection_on")).toHaveAttribute("data-ok", "false");
    expect(screen.getByTestId("live-disabled")).toBeVisible();
    expect(post).not.toHaveBeenCalled();
  });

  it("starts only after explicit confirmation, through the existing consent and spool APIs", async () => {
    const order: string[] = [];
    const startBody: unknown[] = [];
    const fetch = routes({
      "POST /api/v1/windows/live/consents": () => { order.push("lab"); return json(201, { id: "c1", token: "lab-token" }); },
      "POST /api/v1/windows/ids/spool/consents": () => { order.push("spool"); return json(201, { id: "s1", token: "spool-token" }); },
      "POST /api/v1/windows/ids/spool/start": (_url, init) => { order.push("start"); startBody.push(JSON.parse(String(init.body))); return json(200, {}); },
    }, health(true));
    renderWithSession(<DemoStudio locale="en" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("demo-tab-live"));
    const start = await screen.findByTestId("live-start");
    await vi.waitFor(() => expect(start).toBeEnabled());
    fireEvent.click(start);
    const dialog = await screen.findByTestId("live-confirm");
    expect(within(dialog).getByTestId("live-confirm-start")).toBeDisabled();
    expect(order).toEqual([]);
    fireEvent.click(within(dialog).getByTestId("live-agree"));
    fireEvent.click(within(dialog).getByTestId("live-confirm-start"));
    expect(await screen.findByTestId("live-message")).toHaveTextContent("Live test started.");
    expect(order).toEqual(["lab", "spool", "start"]);
    expect(startBody[0]).toMatchObject({ interface: "AGNOBET-VIRTUAL-LAB-LOOPBACK", consent: "lab-token", spoolConsent: "spool-token" });
    expect((startBody[0] as { requestId: string }).requestId).toMatch(/^[0-9a-f-]{36}$/);
  });

  it("is not offered to analysts even when every condition holds", async () => {
    renderWithSession(<DemoStudio locale="en" />, "analyst", routes({}, health(true)));
    fireEvent.click(await screen.findByTestId("demo-tab-live"));
    expect(await screen.findByTestId("live-start")).toBeDisabled();
  });
});

describe("Demo Studio presentation mode", () => {
  it("steps through the flow, skips the unaccepted live lab step and exits with Escape", async () => {
    renderWithSession(<DemoStudio locale="tr" />, "analyst", routes());
    fireEvent.click(await screen.findByTestId("demo-tab-presentation"));
    fireEvent.click(screen.getByTestId("presentation-start"));
    const deck = await screen.findByTestId("presentation");
    expect(deck).toHaveAttribute("aria-modal", "true");
    expect(screen.getByTestId("presentation-progress")).toHaveTextContent("1 / 9");
    expect(screen.getByTestId("presentation-prev")).toBeDisabled();
    for (let i = 0; i < 7; i++) fireEvent.click(screen.getByTestId("presentation-next"));
    expect(screen.getByTestId("presentation-progress")).toHaveTextContent("8 / 9");
    expect(screen.getByTestId("presentation-skipped")).toBeVisible();
    fireEvent.keyDown(window, { key: "ArrowLeft" });
    expect(screen.getByTestId("presentation-progress")).toHaveTextContent("7 / 9");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId("presentation")).toBeNull();
  });

  it("opens the scenario a step refers to", async () => {
    renderWithSession(<DemoStudio locale="en" />, "analyst", routes());
    fireEvent.click(await screen.findByTestId("demo-tab-presentation"));
    fireEvent.click(screen.getByTestId("presentation-start"));
    fireEvent.click(screen.getByTestId("presentation-next"));
    fireEvent.click(screen.getByTestId("presentation-next"));
    fireEvent.click(screen.getByTestId("presentation-open-scenario"));
    expect(screen.queryByTestId("presentation")).toBeNull();
    expect(screen.getByTestId("scenario-08")).toHaveAttribute("aria-pressed", "true");
  });
});

describe("Demo Studio SOC review", () => {
  it.each(["tr", "en"] as const)("names recorded incidents by their SOC title, not the correlation rule (%s)", async locale => {
    const t = demoStudioLabels[locale];
    renderWithSession(<DemoStudio locale={locale} />, "analyst", routes());
    fireEvent.click(await screen.findByTestId("demo-tab-soc"));
    const titles = await screen.findAllByTestId("recorded-incident-title");
    expect(titles[0]).toHaveTextContent(locale === "tr" ? "10.30.0.77 kaynağından olası DNS tünelleme" : "Possible DNS tunnelling from 10.30.0.77");
    expect(titles[1]).toHaveTextContent("repeated_activity");   // an older recorded file without titles still shows something
    expect(screen.getByText(t.severity.high!)).toBeVisible();
  });
});

describe("Demo Studio wording", () => {
  // The live beacon, UDP/ICMP and distributed flood rules raise alerts (live_ids.DETECTORS, liveAlert).
  it.each(["tr", "en"] as const)("never calls a live rule shadow only (%s)", locale => {
    const texts = (value: unknown): string[] => typeof value === "string" ? [value]
      : value && typeof value === "object" ? Object.values(value).flatMap(texts) : [];
    const all = texts(demoStudioLabels[locale]);
    expect(all.length).toBeGreaterThan(80);
    expect(all.filter(text => /shadow|gölge/i.test(text))).toEqual([]);
  });
});
