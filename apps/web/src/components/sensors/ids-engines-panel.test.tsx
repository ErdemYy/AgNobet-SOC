import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { tr } from "@/i18n/dictionaries/tr";
import { parseEnginesStatus, parseUnifiedSummary } from "@/lib/ids-engines";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { IdsEnginesPanel } from "./ids-engines-panel";

vi.mock("next/navigation", () => ({ usePathname: () => "/sensors" }));

const T = tr.sensors.engines;
const RUN = "5f84903d-378e-4c2d-bf49-e0d52061621b";
const limits = { memory_mib: 512, timeout_s: 120, mechanism: "x" };
const health = (zeek: { state: string; reason: string | null }) => ({
  engines: {
    suricata: { engine: "suricata", state: "ready", reason: null, expected_version: "8.0.8", platform: "windows-native", live: "blocked", limits },
    zeek: { engine: "zeek", ...zeek, expected_version: "9.0.2", platform: "wsl2-linux", live: "blocked", limits },
  },
  sensors: [
    { sensor_id: "s1", name: "offline-suricata-8.0.8", kind: "suricata", engine_version: "8.0.8", observation_count: 13, last_run: null },
    { sensor_id: "s2", name: "offline-zeek-9.0.1", kind: "zeek", engine_version: "9.0.1", observation_count: 11, last_run: null },
    { sensor_id: "s3", name: "offline-zeek-9.0.2", kind: "zeek", engine_version: null, observation_count: 0, last_run: null },
  ],
  checked_at: "2026-12-10T08:00:00Z", auto_install: false, auto_start: false,
});
const unifiedRun = {
  run_id: RUN, analyzed_at: "2026-12-09T19:43:37Z", origin: "lab_simulation", classification: "lab_fixture",
  pcap_sha256: "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c",
  engines: { suricata: { version: "8.0.8", status: "succeeded", platform: "windows-native" },
             zeek: { version: "9.0.2", status: "succeeded", platform: "wsl2-linux", error_code: null } },
  records: { total: 24, suricata: 13, zeek: 11 }, suricata_ids_alert_records: 2, shared_flows: 6,
  flows: { suricata: 6, zeek: 6 }, duplicate_event_ids: 0, runs_with_same_pcap: 3,
  signals: { total: 3, by_rule: {} }, incidents: 1, evidence_chains_complete: 1, live_origin_records: 0,
};
const unified = (runs: unknown[]) => ({ runs, audit: { engine_analyses: 1 }, meaning: {} });

describe("ids-engines contract", () => {
  it("accepts real states and refuses auto start, live engines and inconsistent reasons", () => {
    expect(parseEnginesStatus(health({ state: "unavailable", reason: "zeek_wsl_not_installed" }))?.engines.zeek.state).toBe("unavailable");
    expect(parseEnginesStatus({ ...health({ state: "ready", reason: null }), auto_start: true })).toBeNull();
    expect(parseEnginesStatus(health({ state: "ready", reason: "docker_desktop_running" }))).toBeNull();
    const live = health({ state: "ready", reason: null });
    live.engines.suricata.live = "live";
    expect(parseEnginesStatus(live)).toBeNull();
  });

  it("keeps records, signals and incidents apart and rejects live records in an offline run", () => {
    const parsed = parseUnifiedSummary(unified([unifiedRun]));
    expect(parsed?.runs[0]).toMatchObject({ records: { total: 24, suricata: 13, zeek: 11 }, sharedFlows: 6, signals: 3, incidents: 1 });
    expect(parseUnifiedSummary(unified([{ ...unifiedRun, live_origin_records: 1 }]))).toBeNull();
    expect(parseUnifiedSummary(unified([{ ...unifiedRun, origin: "live" }]))).toBeNull();
    expect(parseUnifiedSummary(unified([{ ...unifiedRun, records: { total: 25, suricata: 13, zeek: 11 } }]))).toBeNull();
  });
});

describe("IdsEnginesPanel", () => {
  it("shows an unavailable Zeek honestly, no verified 9.0.2 version and no admin action for analysts", async () => {
    const f = stubFetch({
      "GET /api/v1/windows/ids/engines": () => json(200, health({ state: "unavailable", reason: "zeek_wsl_not_installed" })),
      "GET /api/v1/windows/ids/unified": () => json(200, unified([])),
    });
    renderWithSession(<IdsEnginesPanel labels={T} source={tr.sensors.sourceHealth} never="—" />, "analyst", f as unknown as typeof fetch);
    expect(await screen.findByTestId("engine-zeek-state")).toHaveTextContent(T.states.unavailable);
    expect(screen.getByTestId("engine-zeek-reason")).toHaveTextContent(T.reasons.zeek_wsl_not_installed);
    expect(screen.getByTestId("engine-zeek-verified")).toHaveTextContent(T.notVerified);
    expect(screen.getByTestId("unified-empty")).toBeInTheDocument();
    expect(screen.queryByTestId("engines-analyze")).toBeNull();
  });

  it("separates 24 records from signals and incidents and lets an admin run the lab fixture", async () => {
    let posted = 0;
    const f = stubFetch({
      "GET /api/v1/windows/ids/engines": () => json(200, health({ state: "ready", reason: null })),
      "GET /api/v1/windows/ids/unified": () => json(200, unified([unifiedRun])),
      "POST /api/v1/windows/ids/engines/analyze": () => {
        posted += 1;
        return json(200, { run_id: RUN, duplicate: true, added_events: 0, origin: "lab_simulation", liveCounted: false });
      },
    });
    renderWithSession(<IdsEnginesPanel labels={T} source={tr.sensors.sourceHealth} never="—" />, "admin", f as unknown as typeof fetch);
    expect(await screen.findByTestId("unified-records")).toHaveTextContent("24");
    expect(screen.getByTestId("unified-shared")).toHaveTextContent("6");
    expect(screen.getByTestId("unified-signals")).toHaveTextContent("3");
    expect(screen.getByTestId("unified-incidents")).toHaveTextContent("1");
    expect(screen.getByTestId("unified-origin")).toHaveTextContent("lab_simulation");
    fireEvent.click(screen.getByTestId("engines-analyze"));
    await waitFor(() => expect(screen.getByTestId("engines-notice")).toHaveTextContent(T.duplicate));
    expect(posted).toBe(1);
  });
});
