import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { parseAttackLab, reportMarkdown } from "@/lib/attack-lab";
import { json, renderWithSession, stubFetch } from "@/test-utils";
import { AttackLab, DETECTOR_NAMES } from "./attack-lab";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

const scenario = (id: string, expected: string[], last: unknown = null) => ({
  id, expected, seconds: 10, title: { tr: `TR ${id}`, en: `EN ${id}` },
  description: { tr: `tr açıklama ${id}`, en: `en description ${id}` }, last,
});
const result = (scenario: string, verdict: string, over: Record<string, unknown> = {}) => ({
  scenario, verdict, startedAt: "2026-12-14T15:00:00+00:00", durationSeconds: 20, isolation: true, generator: {},
  error: null, expected: ["distributed_flood"], missed: [], unexpected: [], capturedPackets: 33094,
  detected: verdict === "fail" ? [] : [{ detector: "distributed_flood", rules: ["many_source_unsolicited_rate"], signals: 1,
    severity: "high", detectedAfterSeconds: 2.9, metrics: {} }], ...over,
});
const lab = (over: Record<string, unknown> = {}) => ({
  running: null, queue: [], isolation: "loopback 127.77.0.0/24 · Npcap loopback adapter",
  summary: { scenarios: 3, run: 2, attacksDetected: 1, attacksRun: 1, falsePositives: 0, extraDetections: 0 },
  scenarios: [
    scenario("normal", [], result("normal", "pass", { expected: [], detected: [] })),
    scenario("ddos", ["distributed_flood"], result("ddos", "pass")),
    scenario("udp_flood", ["udp_icmp_flood"]),
  ],
  ...over,
});

describe("Attack Test Lab", () => {
  it("parses the status and refuses malformed results", () => {
    expect(parseAttackLab(lab())?.scenarios).toHaveLength(3);
    expect(parseAttackLab({ scenarios: [{ id: "x" }], summary: {} })).toBeNull();
    expect(parseAttackLab(lab({ scenarios: [scenario("ddos", ["distributed_flood"], { verdict: "maybe" })] }))?.scenarios[0]?.last).toBeNull();
  });

  it("shows expected vs detected, the false-alarm control and the isolation note to analysts without run buttons", async () => {
    renderWithSession(<AttackLab locale="tr" />, "analyst", stubFetch({ "GET /api/v1/windows/live/attack-lab": () => json(200, lab()) }));
    const panel = await screen.findByTestId("attack-lab");
    expect(within(panel).getByText("İzole lab · ağa paket çıkmaz")).toBeInTheDocument();
    expect(screen.getByTestId("attack-result-ddos")).toHaveTextContent("Tespit edildi · 2.9 sn içinde tespit");
    expect(screen.getByTestId("attack-result-normal")).toHaveTextContent("Alarm yok ✓");
    expect(screen.getByTestId("attack-result-udp_flood")).toHaveTextContent("Çalıştırılmadı");
    expect(screen.getByTestId("attack-lab-summary")).toHaveTextContent("Tespit edilen saldırı: 1/1");
    expect(screen.queryByTestId("attack-lab-run-all")).toBeNull();
    expect(screen.queryByTestId("attack-run-ddos")).toBeNull();
  });

  it("lets an administrator run one scenario or all, and shows the running phase and errors", async () => {
    let body: unknown = null;
    let state = lab();
    const fetch = stubFetch({
      "GET /api/v1/windows/live/attack-lab": () => json(200, state),
      "POST /api/v1/windows/live/attack-lab/run": (_u, init) => {
        body = JSON.parse(String(init.body));
        state = lab({ running: { scenario: "udp_flood", phase: "attacking", expectedSeconds: 60 } });
        return json(202, state);
      },
    });
    renderWithSession(<AttackLab locale="en" />, "admin", fetch);
    fireEvent.click(await screen.findByTestId("attack-run-udp_flood"));
    await waitFor(() => expect(body).toEqual({ scenarios: ["udp_flood"] }));
    expect(await screen.findByTestId("attack-lab-running")).toHaveTextContent("EN udp_flood · Sending attack traffic (~60 s)");
    expect(screen.getByTestId("attack-lab-stop")).toBeInTheDocument();
  });

  it("explains a refused run", async () => {
    renderWithSession(<AttackLab locale="en" />, "admin", stubFetch({
      "GET /api/v1/windows/live/attack-lab": () => json(200, lab()),
      "POST /api/v1/windows/live/attack-lab/run": () => json(409, { error: "capture_busy" }),
    }));
    fireEvent.click(await screen.findByTestId("attack-lab-run-all"));
    expect(await screen.findByText("Stop the running live monitoring first.")).toBeInTheDocument();
  });

  it("writes a readable validation report", () => {
    const md = reportMarkdown(parseAttackLab(lab())!, "tr", DETECTOR_NAMES.tr, new Date("2026-12-14T16:00:00Z"));
    expect(md).toContain("Tespit edilen saldırı: 1/1 · Normal trafikte yanlış alarm: 0");
    expect(md).toContain("| TR ddos | Dağıtık flood (DDoS) | pass | 2.9 | 33094 |");
    expect(md).toContain("| TR udp_flood | UDP/ICMP flood | çalıştırılmadı |");
    expect(md).toContain("gerçek ağa paket çıkmadı");
  });
});
