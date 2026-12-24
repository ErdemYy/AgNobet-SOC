import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { readDdosShadow } from "@/lib/ddos-shadow";
import { json, renderWithSession, stubFetch } from "@/test-utils";
import { DdosShadowCard } from "./ddos-shadow-card";
import { LiveNetwork } from "./live-network";
import { ReplayPanel } from "./replay-panel";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

const warmup = {
  shadowMode: true, source: "live", status: "INSUFFICIENT_BASELINE", threshold: 3.1596,
  detectorName: "ddos-relative-window-v1", modelVersion: "1.0",
  modelValidationStatus: "research_shadow_only", calibrationStatus: "benign_q99_calibrated",
  alertsGenerated: 0, incidentsGenerated: 0, warmupWindows: 3, abstainedWindows: 3,
  evaluatedWindows: 0, aboveThresholdCandidates: 0, duplicateWindowsSkipped: 0, maxScore: null,
  baselines: { "target-1": { count: 3, ready: false, reliability: "insufficient", frozen: false } },
  recentObservations: [{
    eventId: "handoff-example", timestamp: "2026-12-07T19:00:00+00:00", detectionSource: "live",
    shadowMode: true, abstentionReason: "INSUFFICIENT_BASELINE", score: null, maskedEndpoints: ["target-1"],
  }],
};

const live = {
  source: "local_wifi_metadata", synthetic: false, state: "stopped", dependency: "ready",
  packets: 1, bytes: 64, pps: 0, bps: 0, detections: 0, adapters: [], active: [], packetsRecent: [], protocols: {},
};

describe("DDoS Shadow Mode", () => {
  it("maps the handoff payload on Live without treating a stopped capture as a detection result", async () => {
    const capacityTelemetry = { maxFlows: 4096, flowTableEvicted: 2, featureCapacityDrops: 3,
      natSourceCountUncertain: true, observationPolicy: "strict_complete_flows_only" };
    const fetch = stubFetch({ "GET /api/v1/windows/live": () => json(200, { ...live, ddosShadow: warmup, capacityTelemetry }) });
    renderWithSession(<LiveNetwork locale="tr" />, "analyst", fetch);
    const card = within(await screen.findByTestId("ddos-shadow"));
    expect(card.getByText("Canlı ağ")).toBeVisible();
    expect(card.getByText("3,1596")).toBeVisible();
    expect(card.getByText("3 / 12")).toBeVisible();
    expect(card.getByTestId("ddos-shadow-status")).toHaveTextContent("Alışılmış trafik henüz öğreniliyor");
    expect(card.getByTestId("ddos-shadow-status")).toHaveAttribute("data-code", "INSUFFICIENT_BASELINE");
    expect(card.getByTestId("ddos-shadow-status")).toHaveTextContent("12 gözlem penceresi");
    expect(card.getByTestId("ddos-shadow-capacity")).toHaveTextContent("Yalnız eksiksiz gözlenen akışlar");
    expect(card.getByTestId("ddos-shadow-capacity")).toHaveTextContent("kapanışı gözlemlenebilen");
    expect(card.getByTestId("ddos-shadow-model")).toHaveTextContent("Yalnızca araştırma amaçlı gölge analiz");
    expect(card.getByTestId("ddos-shadow-model")).toHaveAttribute("data-validation", "research_shadow_only");
    expect(card.getByText(/Model araştırma amaçlı çalışır/)).toBeVisible();
    expect(screen.queryByText("NO ATTACK OBSERVED")).toBeNull();
  });

  it("shows a calm ready state with the supplied score and a neutral tone", () => {
    const summary = { ...warmup, status: "NO_ATTACK_OBSERVED", maxScore: 2.2254, evaluatedWindows: 1,
      baselines: { "target-1": { count: 12, ready: true, reliability: "warmup_minimal", frozen: true } } };
    render(<DdosShadowCard locale="en" data={readDdosShadow(summary, "live")} />);
    expect(screen.getByText("2.2254")).toBeVisible();
    expect(screen.getByText("Ready")).toBeVisible();
    expect(screen.getByText(/enough baseline observations/)).toBeVisible();
    expect(screen.getByTestId("ddos-shadow-status")).toHaveAttribute("data-code", "NO_ATTACK_OBSERVED");
    expect(screen.getByTestId("ddos-shadow-status")).toHaveAttribute("data-tone", "info");
    expect(screen.getByTestId("ddos-shadow-status")).toHaveTextContent("No DDoS candidate exceeded the threshold in the evaluated traffic windows.");
  });

  it("explains a ready baseline with zero scored windows", () => {
    render(<DdosShadowCard locale="en" data={readDdosShadow({ ...warmup, status: "NO_ATTACK_OBSERVED" }, "live")} />);
    expect(screen.getByTestId("ddos-shadow-status")).toHaveTextContent("The first score will appear");
    expect(screen.queryByText(/No DDoS candidate exceeded/)).toBeNull();
  });

  it("honors API warmup length, evaluation state, and chronological milestones", () => {
    const transition = { timestamp: "2026-12-07T19:00:00Z", target: "target-1", threshold: 3.1596,
      baselineReadiness: { count: 4, ready: true }, score: null };
    const data = readDdosShadow({
      ...warmup, minWarmupWindows: 4, status: "NO_ATTACK_OBSERVED", evaluationState: "ready_awaiting_evaluation",
      evaluatedWindows: null, capabilityStatus: "live_research_shadow",
      baselines: { "target-1": { count: 4, ready: true } },
      transitions: [{ ...transition, sequence: 4, milestone: "baseline_ready" }, { ...transition, sequence: 1, milestone: "first_warmup" }],
    }, "live");
    render(<DdosShadowCard locale="en" data={data} />);
    expect(screen.getByText("4 / 4")).toBeVisible();
    expect(screen.getByTestId("ddos-shadow-status")).toHaveTextContent("The first score will appear");
    expect(screen.getByTestId("soc-capability")).toHaveAttribute("data-capability", "live_research_shadow");
    const timeline = screen.getByTestId("shadow-transitions");
    expect(Array.from(timeline.querySelectorAll("li"), row => row.dataset.milestone)).toEqual(["first_warmup", "baseline_ready"]);
  });

  it("shows the advertised extended case and uses the returned score and transitions", async () => {
    const caseId = "ddos_friday_extended";
    const prediction = { ...warmup, source: "offline_replay", capabilityStatus: "offline_research",
      status: "SHADOW_CANDIDATE_OBSERVED", evaluationState: "evaluated", evaluatedWindows: 4, maxScore: 4.1234 };
    const post = vi.fn(() => json(200, {
      source: "offline_replay", case: caseId, id: "replay", time: "2026-12-07T19:00:00Z", input: { sha256: "hash", packets: 12 },
      elapsedMs: 1, ddosShadow: prediction,
      transitions: [{ timestamp: "2026-12-07T19:00:00Z", target: "target-1", sequence: 5, milestone: "peak_score", score: 4.1234, threshold: 3.1596 }],
    }));
    const fetch = stubFetch({
      "GET /api/v1/windows/replay": () => json(200, { source: "research", cases: {
        [caseId]: { name_tr: "Uzun kayıt", name_en: "Extended capture" },
      }, evaluation: { confusion_matrix: [[1, 0], [0, 1]], macro_f1: 1, false_positive_rate: 0,
        classes: { attack: { f1: 1, support: 1 } } } }),
      "POST /api/v1/windows/replay": post,
    });
    renderWithSession(<ReplayPanel locale="tr" />, "analyst", fetch);
    fireEvent.click(await screen.findByRole("button", { name: "Uzun kayıt" }));
    const card = within(await screen.findByTestId("ddos-shadow"));
    const requestBody = fetch.mock.calls.find(([, init]) => init?.method === "POST")?.[1]?.body;
    expect(JSON.parse(String(requestBody))).toEqual({ case: caseId });
    expect(card.getByText("4,1234")).toBeVisible();
    expect(card.getByTestId("shadow-transitions")).toHaveTextContent("En yüksek skor");
    expect(card.getByTestId("soc-capability")).toHaveAttribute("data-capability", "offline_research");
  });

  it("keeps candidate replay evidence offline and displays API evidence references", async () => {
    const ddosShadow = { ...warmup, source: "offline_replay", status: "SHADOW_CANDIDATE_OBSERVED",
      maxScore: 3.6624, recentObservations: [{ ...warmup.recentObservations[0], detectionSource: "offline_replay",
        score: 3.6624, abstentionReason: null, evidenceRef: { windowSha256: "abc123" },
        dataQuality: { incompleteObservation: true } }] };
    const fetch = stubFetch({
      "GET /api/v1/windows/replay": () => json(200, { source: "research", evaluation: {
        confusion_matrix: [[10, 0], [16, 55]], macro_f1: 0.8, false_positive_rate: 0, classes: { attack: { f1: 0.873, support: 71 } },
      } }),
      "POST /api/v1/windows/replay": () => json(200, { source: "offline_replay", case: "ddos", id: "replay-id",
        time: "2026-12-07T19:00:00Z", input: { sha256: "replay-digest", packets: 1 }, elapsedMs: 1, ddosShadow }),
    });
    renderWithSession(<ReplayPanel locale="en" />, "analyst", fetch);
    const button = screen.getByRole("button", { name: "DDoS recording context" });
    await vi.waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    const card = await screen.findByTestId("ddos-shadow");
    expect(card).toHaveAttribute("data-source", "offline_replay");
    expect(within(card).getByText("Offline recording")).toBeVisible();
    expect(within(card).getByTestId("ddos-shadow-status")).toHaveAttribute("data-tone", "warning");
    expect(card).toHaveTextContent("Live alerting is disabled");
    expect(card).toHaveTextContent("Incidents generated 0");
    expect(card).toHaveTextContent("Window SHA-256");
    expect(within(card).getByText("abc123")).not.toBeVisible();
    expect(card).toHaveTextContent("Incomplete observation");
  });

  it("copies full API identifiers and SHA-256 values from the disclosure", async () => {
    const eventId = "824f5ece-f0f5-4077-a4e4-ad63bcf379a2";
    const windowSha256 = "0123456789abcdef".repeat(4);
    const inputSha256 = "ffeeddccbbaa9988".repeat(4);
    const writeText = vi.fn<(value: string) => Promise<void>>().mockResolvedValue(undefined);
    const originalClipboard = Object.getOwnPropertyDescriptor(navigator, "clipboard");
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
    try {
      const summary = { ...warmup, recentObservations: [{ ...warmup.recentObservations[0],
        eventId, evidenceRef: { id: eventId, windowSha256, inputSha256 } }] };
      render(<DdosShadowCard locale="en" data={readDdosShadow(summary, "live")} />);
      const evidence = screen.getByTestId("evidence-references");
      expect(evidence).not.toHaveAttribute("open");
      expect(within(evidence).getByText(windowSha256)).not.toBeVisible();
      screen.getByText(/Recent window evidence/).closest("details")?.setAttribute("open", "");
      evidence.setAttribute("open", "");
      for (const [label, value] of [["Observation ID", eventId], ["Window SHA-256", windowSha256], ["Input SHA-256", inputSha256]]) {
        fireEvent.click(within(evidence).getByRole("button", { name: new RegExp("Copy " + label) }));
        expect(writeText).toHaveBeenLastCalledWith(value);
      }
      await expect.poll(() => within(evidence).getAllByText("Copied to clipboard.").length).toBe(3);
    } finally {
      if (originalClipboard) Object.defineProperty(navigator, "clipboard", originalClipboard);
      else Reflect.deleteProperty(navigator, "clipboard");
    }
  });

  it("rejects an unexpected payload source and suppresses mixed-source evidence", () => {
    expect(readDdosShadow(warmup, "offline_replay")).toBeNull();
    expect(readDdosShadow({ ...warmup, source: "offline_replay" }, "offline_replay")?.observations).toEqual([]);
    expect(readDdosShadow(null, "live")).toBeNull();
  });

  it("labels virtual lab shadow windows as lab_live, never as live Wi-Fi, and never as alerts", () => {
    const lab = { ...warmup, source: "lab_live", capabilityStatus: "lab_research_shadow", physicalNetwork: false,
      recentObservations: [{ ...warmup.recentObservations[0], detectionSource: "lab_live" }] };
    expect(readDdosShadow(lab, "live")).toBeNull();                      // a lab window cannot be read as live
    expect(readDdosShadow(warmup, "lab_live")).toBeNull();               // nor a live one as lab
    const data = readDdosShadow(lab, "lab_live");
    expect(data?.capability).toBe("lab_research_shadow");
    expect(data?.observations).toHaveLength(1);
    expect(readDdosShadow({ ...lab, capabilityStatus: "live_research_shadow" }, "lab_live")?.capability).toBeNull();
    render(<DdosShadowCard locale="tr" data={data} />);
    expect(screen.getByTestId("ddos-shadow-lab")).toHaveTextContent("İzole laboratuvar");
    expect(screen.queryByText("Canlı ağ")).toBeNull();
    expect(data?.alertsGenerated).toBe(0);
    expect(data?.incidentsGenerated).toBe(0);
  });

  it("titles a stopped virtual lab capture as the lab, never as LIVE, in both languages", async () => {
    const lab = { ...live, captureScope: "isolated_virtual_lab", captureSource: "lab_live" };
    const fetch = stubFetch({ "GET /api/v1/windows/live": () => json(200, lab) });
    const { unmount } = renderWithSession(<LiveNetwork locale="tr" />, "analyst", fetch);
    expect(await screen.findByTestId("capture-title")).toHaveTextContent("İzole laboratuvar · Yakalama durumu");
    expect(screen.getByTestId("capture-title")).not.toHaveTextContent("LIVE");
    expect(screen.getByTestId("capture-state")).toHaveTextContent("Durduruldu");
    expect(screen.getByTestId("capture-scope")).toHaveAttribute("data-source", "lab_live");
    unmount();
    renderWithSession(<LiveNetwork locale="en" />, "analyst", stubFetch({ "GET /api/v1/windows/live": () => json(200, lab) }));
    expect(await screen.findByTestId("capture-title")).toHaveTextContent("Isolated lab · Capture status");
    expect(screen.getByTestId("capture-state")).toHaveTextContent("Stopped");
  });

  it("keeps the LIVE title for a physical capture", async () => {
    renderWithSession(<LiveNetwork locale="en" />, "analyst",
      stubFetch({ "GET /api/v1/windows/live": () => json(200, { ...live, captureSource: "live" }) }));
    expect(await screen.findByTestId("capture-title")).toHaveTextContent("LIVE · Capture status");
  });

  it("keeps old live responses usable when ddosShadow is absent", async () => {
    const fetch = stubFetch({ "GET /api/v1/windows/live": () => json(200, live) });
    renderWithSession(<LiveNetwork locale="en" />, "analyst", fetch);
    expect(await screen.findByTestId("ddos-shadow-empty")).toBeVisible();
    expect(screen.getByTestId("capture-count")).toHaveTextContent("1");
    expect(screen.queryByText("3.1596")).toBeNull();
  });

  it("shows replay loading and error states without rendering an invented score", async () => {
    let finish = (response: Response) => { void response; };
    const pending = new Promise<Response>(resolve => { finish = resolve; });
    const fetch = stubFetch({
      "GET /api/v1/windows/replay": () => pending,
      "POST /api/v1/windows/replay": () => json(503, { error: "local_evidence_unavailable" }),
    });
    renderWithSession(<ReplayPanel locale="en" />, "analyst", fetch);
    const button = screen.getByRole("button", { name: "DDoS recording context" });
    expect(screen.getByText("Loading previous evidence.")).toBeVisible();
    expect(button).toBeDisabled();
    finish(json(503, { error: "local_evidence_unavailable" }));
    expect(await screen.findByText("Previous replay evidence could not be loaded.")).toBeVisible();
    fireEvent.click(button);
    expect(await screen.findByText("Replay failed.")).toBeVisible();
    expect(screen.queryByTestId("ddos-shadow")).toBeNull();
  });
});
