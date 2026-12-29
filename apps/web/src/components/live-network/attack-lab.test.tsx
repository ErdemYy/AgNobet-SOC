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
    expect(within(panel).getByText("Güvenli deneme · ağa paket çıkmaz")).toBeInTheDocument();
    expect(screen.getByTestId("attack-result-ddos")).toHaveTextContent("Tespit edildi · 2.9 sn içinde tespit");
    expect(screen.getByTestId("attack-result-normal")).toHaveTextContent("Uyarı yok ✓");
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

  it.each([
    ["tr", "normal", "Normal test trafiği oluşturuluyor", "Saldırı trafiği gönderiliyor"],
    ["en", "normal", "Generating normal test traffic", "Sending attack traffic"],
    ["tr", "ddos", "Saldırı trafiği gönderiliyor", "Normal test trafiği oluşturuluyor"],
    ["en", "ddos", "Sending attack traffic", "Generating normal test traffic"],
  ] as const)("names the traffic of the running scenario (%s, %s)", async (locale, id, shown, hidden) => {
    const state = lab({ running: { scenario: id, phase: "attacking", expectedSeconds: 25 } });
    renderWithSession(<AttackLab locale={locale} />, "admin", stubFetch({ "GET /api/v1/windows/live/attack-lab": () => json(200, state) }));
    expect(await screen.findByTestId("attack-lab-running")).toHaveTextContent(shown);
    expect(screen.getByTestId(`attack-result-${id}`)).toHaveTextContent(shown);
    expect(screen.getByTestId("attack-lab")).not.toHaveTextContent(hidden);
  });

  it("does not present the normal scenario as an attack", async () => {
    const only = lab({ summary: { scenarios: 3, run: 1, attacksDetected: 0, attacksRun: 0, falsePositives: 0, extraDetections: 0 } });
    renderWithSession(<AttackLab locale="tr" />, "admin", stubFetch({ "GET /api/v1/windows/live/attack-lab": () => json(200, only) }));
    const panel = await screen.findByTestId("attack-lab");
    expect(panel).toHaveTextContent("Normal trafik senaryosu yalnız olağan istekler üretir; saldırı içermez");
    expect(panel).not.toHaveTextContent("Her düğme gerçek saldırı");
    expect(screen.getByTestId("attack-lab-summary")).toHaveTextContent("Saldırı senaryosu çalıştırılmadı");
  });

  it("folds the scenarios away, opens them while one runs and never folds the stop button", async () => {
    const quiet = renderWithSession(<AttackLab locale="tr" />, "admin", stubFetch({ "GET /api/v1/windows/live/attack-lab": () => json(200, lab()) }));
    expect(await screen.findByTestId("attack-lab-scenarios")).not.toHaveAttribute("open");
    quiet.unmount();
    const state = lab({ running: { scenario: "normal", phase: "attacking", expectedSeconds: 25 } });
    renderWithSession(<AttackLab locale="tr" />, "admin", stubFetch({ "GET /api/v1/windows/live/attack-lab": () => json(200, state) }));
    const fold = await screen.findByTestId("attack-lab-scenarios");
    expect(fold).toHaveAttribute("open");
    expect(fold).not.toContainElement(screen.getByTestId("attack-lab-stop"));
    expect(fold).not.toContainElement(screen.getByTestId("attack-lab-running"));
  });

  it("explains a refused run", async () => {
    renderWithSession(<AttackLab locale="en" />, "admin", stubFetch({
      "GET /api/v1/windows/live/attack-lab": () => json(200, lab()),
      "POST /api/v1/windows/live/attack-lab/run": () => json(409, { error: "capture_busy" }),
    }));
    fireEvent.click(await screen.findByTestId("attack-lab-run-all"));
    expect(await screen.findByText("Stop the running live monitoring first.")).toBeInTheDocument();
  });

  it.each([["tr", "en az 10 GB boş disk gerekir"], ["en", "at least 10 GB of free disk space"]] as const)(
    "says how much free disk a run needs (%s)", async (locale, text) => {
      renderWithSession(<AttackLab locale={locale} />, "admin", stubFetch({
        "GET /api/v1/windows/live/attack-lab": () => json(200, lab()),
        "POST /api/v1/windows/live/attack-lab/run": () => json(409, { error: "lab_budget_exceeded" }),
      }));
      fireEvent.click(await screen.findByTestId("attack-run-ddos"));
      expect(await screen.findByText(new RegExp(text))).toBeInTheDocument();
    });

  it("writes a readable validation report", () => {
    const md = reportMarkdown(parseAttackLab(lab())!, "tr", DETECTOR_NAMES.tr, new Date("2026-12-14T16:00:00Z"));
    expect(md).toContain("Tespit edilen saldırı: 1/1 · Normal trafikte yanlış alarm: 0");
    expect(md).toContain("| TR ddos | Çok kaynaktan yoğun paket (DDoS) | pass | 2.9 | 33094 |");
    expect(md).toContain("| TR udp_flood | Yoğun UDP/ICMP paketi | çalıştırılmadı |");
    expect(md).toContain("gerçek ağa paket çıkmadı");
  });
});
