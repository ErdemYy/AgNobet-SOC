import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { COVERAGE_CLASSES, coverageText } from "@/i18n/coverage";
import { tr } from "@/i18n/dictionaries/tr";
import { parseCoverage } from "@/lib/coverage";
import { CATALOG_ADMIN } from "@/lib/detections.fixtures";
import { parseCatalog } from "@/lib/detections";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { DetectorCatalogView } from "./detector-catalog";
import { CoverageSection } from "./threat-coverage";

const rule = (id: string, liveAlert = true) => ({ id, version: "1.0.0", gate: "live_candidate", liveAlert });
const STATE: Record<string, [string, string[]]> = {
  dos: ["partial", ["single_source_flood", "udp_icmp_flood"]], ddos: ["partial", ["distributed_flood"]],
  port_scan: ["supported", ["portscan_behavior"]], auth_abuse: ["partial", ["auth_abuse_rate"]],
  dns_tunnel: ["partial", ["dns_anomaly"]], dga: ["partial", ["dns_anomaly"]], botnet: ["unsupported", []],
  c2_beacon: ["partial", ["beacon_periodicity"]], exfiltration: ["partial", ["outbound_volume"]],
  arp_spoofing: ["unsupported", []], mitm: ["unsupported", []], lateral_movement: ["research", []], unusual_behaviour: ["research", []],
};
const COVERAGE = {
  schema: "agnobet-threat-coverage-v1", profile: "windows_local",
  classes: COVERAGE_CLASSES.map((id) => ({
    id, state: STATE[id]![0], direct: STATE[id]![1].map((d) => rule(d)), indirect: id === "botnet" ? [rule("beacon_periodicity")] : [],
    sharesSignalWith: id === "dga" ? ["dns_tunnel"] : id === "dns_tunnel" ? ["dga"] : [], measuredRate: null,
  })),
  counts: { supported: 1, partial: 7, research: 2, unsupported: 3 },
};
const change = (id: string, patch: object) => ({ ...COVERAGE, classes: COVERAGE.classes.map((c) => (c.id === id ? { ...c, ...patch } : c)) });

function ui(body: unknown, locale = "tr", status = 200) {
  const f = stubFetch({ "GET /api/v1/detections/coverage": () => json(status, body) });
  renderWithSession(<CoverageSection locale={locale} />, "analyst", f as unknown as typeof fetch);
}

describe("ThreatCoverage", () => {
  it("lists all 13 classes with a state in words and says that it is not a success rate", async () => {
    ui(COVERAGE);
    const rows = await screen.findAllByTestId("coverage-row");
    expect(rows.map((r) => r.dataset.class)).toEqual([...COVERAGE_CLASSES]);
    for (const r of rows) expect(within(r).getByTestId("coverage-state")).toHaveTextContent(coverageText.tr.state[STATE[r.dataset.class!]![0] as "partial"]);
    expect(screen.getByTestId("threat-coverage")).toHaveTextContent("başarı oranı değildir");
    expect(screen.getByTestId("coverage-counts")).toHaveTextContent("Kısmi gösterge7");
  });

  it("an unsupported class shows no rule; a side effect is not counted as one", async () => {
    ui(COVERAGE, "en");
    const botnet = (await screen.findAllByTestId("coverage-row")).find((r) => r.dataset.class === "botnet")!;
    expect(within(botnet).getByTestId("coverage-rule")).toHaveTextContent("No rule");
    expect(within(botnet).getByTestId("coverage-indirect")).toHaveTextContent("Connections at regular intervals");
  });

  it("says that tunneling and DGA share one signal", async () => {
    ui(COVERAGE);
    const dga = (await screen.findAllByTestId("coverage-row")).find((r) => r.dataset.class === "dga")!;
    expect(within(dga).getByTestId("coverage-shared")).toHaveTextContent("DNS tünelleme");
  });

  it("a server that cannot answer leaves a sentence, never an empty or invented table", async () => {
    ui({ error: "not_found" }, "tr", 404);
    await waitFor(() => expect(screen.getByTestId("coverage-failed")).toBeInTheDocument());
    expect(screen.queryByTestId("threat-coverage")).toBeNull();
  });

  it("refuses a table that promises more than its rules or carries an unapproved rate", () => {
    expect(parseCoverage(COVERAGE)?.counts).toEqual(COVERAGE.counts);
    expect(parseCoverage(change("dos", { measuredRate: 0.97 }))).toBeNull();
    expect(parseCoverage(change("botnet", { state: "supported" }))).toBeNull();
    expect(parseCoverage(change("dos", { direct: [rule("single_source_flood", false)] }))).toBeNull();
    expect(parseCoverage({ ...COVERAGE, classes: COVERAGE.classes.slice(1) })).toBeNull();
  });
});

describe("the rule catalogue of the Windows profile", () => {
  const recorded = { ...CATALOG_ADMIN, scope: "recorded_runs",
    detectors: CATALOG_ADMIN.detectors.map((d, i) => ({ ...d, status: i === 0 ? "recorded_only" : "not_deployed" })) };

  it("never calls a rule enabled when it only reads recorded runs, and shows no idle worker", () => {
    renderWithSession(<DetectorCatalogView catalog={parseCatalog(recorded)!} labels={tr.detections} locale="tr" />, "admin");
    const section = screen.getByTestId("detector-catalog");
    expect(section).toHaveAttribute("data-scope", "recorded_runs");
    expect(section).toHaveTextContent(tr.detections.catalog.recordedTitle);
    expect(section).toHaveTextContent("canlı trafiği izlemez");
    expect(screen.getAllByTestId("detector-status").map((x) => x.textContent)).toEqual(
      [tr.detections.catalog.status.recorded_only, ...Array(5).fill(tr.detections.catalog.status.not_deployed)]);
    expect(section).not.toHaveTextContent(tr.detections.catalog.status.enabled);
    expect(screen.queryByTestId("worker-status")).toBeNull();
  });

  it("an API without a scope is the main system's stream", () => {
    expect(parseCatalog(CATALOG_ADMIN)?.scope).toBe("stream");
    expect(parseCatalog({ ...CATALOG_ADMIN, scope: "everything" })).toBeNull();
  });
});
