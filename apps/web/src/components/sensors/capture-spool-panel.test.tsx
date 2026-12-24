import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { tr } from "@/i18n/dictionaries/tr";
import { parseSpoolStatus } from "@/lib/capture-spool";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { CaptureSpoolPanel } from "./capture-spool-panel";

vi.mock("next/navigation", () => ({ usePathname: () => "/sensors" }));

const S = tr.sensors;
const SHA = "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c";
const limits = { memory_mib: 512, timeout_s: 120, mechanism: "x" };
const engines = (zeek: string, reason: string | null) => ({
  engines: {
    suricata: { engine: "suricata", state: "ready", reason: null, expected_version: "8.0.8", platform: "windows-native", live: "blocked", limits },
    zeek: { engine: "zeek", state: zeek, reason, expected_version: "9.0.2", platform: "wsl2-linux", live: "blocked", limits },
  },
  sensors: [], checked_at: "2026-12-10T08:00:00Z", auto_install: false, auto_start: false,
});
const ledger = {
  sealed: 0, analysed: 0, partial: 0, duplicates: 0, failed: 0, attempt_failures: 0, quarantined: 0, deleted: 0,
  pending: 0, last_chunk: null,
};
const spool = (over: Record<string, unknown> = {}) => ({
  raw_pcap_consent: { granted: false, active: 0 },
  producer: { state: "not_started", stop_reason: null },
  ledger,
  policy_limits: { max_minutes: 60, max_quota_mib: 2048, max_retention_hours: 72, snaplen: [128, 1600], chunk_seconds: 60, chunk_max_mib: 16, disk_floor_gib: 2 },
  privacy: { raw_pcap_persistent: false, ledger_has_packet_bytes: false, delete_after_analysis: true, metadata_capture_default: "memory_only_no_raw_pcap" },
  live_capture: "requires_separate_consent",
  live_publish: "blocked_until_live_acceptance",
  ...over,
});

describe("capture-spool contract", () => {
  it("rejects persistent raw PCAP, packet bytes in the ledger, live publishing and bad counters", () => {
    expect(parseSpoolStatus(spool())?.producerState).toBe("not_started");
    expect(parseSpoolStatus(spool({ privacy: { ...spool().privacy, raw_pcap_persistent: true } }))).toBeNull();
    expect(parseSpoolStatus(spool({ privacy: { ...spool().privacy, ledger_has_packet_bytes: true } }))).toBeNull();
    expect(parseSpoolStatus(spool({ live_publish: "enabled" }))).toBeNull();
    expect(parseSpoolStatus(spool({ ledger: { ...ledger, pending: -1 } }))).toBeNull();
    expect(parseSpoolStatus(spool({ ledger: { ...ledger, last_chunk: { seq: 1, sha256: "x", status: "analysed", at: "2026-12-10T08:00:00Z" } } }))).toBeNull();
  });
});

describe("CaptureSpoolPanel", () => {
  it("shows no consent, a producer that never started, real engine states and no controls", async () => {
    const f = stubFetch({
      "GET /api/v1/windows/ids/spool": () => json(200, spool()),
      "GET /api/v1/windows/ids/engines": () => json(200, engines("blocked", "docker_desktop_running")),
    });
    renderWithSession(<CaptureSpoolPanel labels={S} never="—" locale="tr" />, "admin", f as unknown as typeof fetch);
    expect(await screen.findByTestId("spool-consent")).toHaveTextContent(S.spool.consentNone);
    expect(screen.getByTestId("spool-producer")).toHaveTextContent(S.spool.producerStates.not_started);
    expect(screen.getByTestId("spool-zeek")).toHaveTextContent(S.engines.states.blocked);
    expect(screen.getByTestId("spool-last-chunk")).toHaveTextContent(S.spool.noChunk);
    expect(screen.getByTestId("spool-source")).toHaveTextContent(S.spool.source);
    expect(screen.getByTestId("capture-spool").querySelector("button")).toBeNull();
  });

  it("reports the last chunk, partial results, failures and the queue from the ledger", async () => {
    const last = { seq: 3, sha256: SHA, status: "partial", run_id: "r", error_code: null, at: "2026-12-10T08:00:00Z",
      engines: { suricata: { status: "succeeded" }, zeek: { status: "failed" } } };
    const f = stubFetch({
      "GET /api/v1/windows/ids/spool": () => json(200, spool({ ledger: { ...ledger, sealed: 4, partial: 1, failed: 1, pending: 1, deleted: 2, last_chunk: last } })),
      "GET /api/v1/windows/ids/engines": () => json(200, engines("ready", null)),
    });
    renderWithSession(<CaptureSpoolPanel labels={S} never="—" locale="tr" />, "analyst", f as unknown as typeof fetch);
    expect(await screen.findByTestId("spool-last-chunk")).toHaveTextContent(S.spool.chunkStatus.partial);
    expect(screen.getByTestId("spool-last-chunk")).toHaveTextContent(SHA.slice(0, 16));
    expect(screen.getByTestId("spool-pending")).toHaveTextContent("1");
    expect(screen.getByTestId("spool-failed")).toHaveTextContent("1");
    expect(screen.getByTestId("spool-deleted")).toHaveTextContent("2");
  });

  it("shows an error instead of guessing when the status payload is unsafe", async () => {
    const f = stubFetch({
      "GET /api/v1/windows/ids/spool": () => json(200, spool({ privacy: { raw_pcap_persistent: true } })),
      "GET /api/v1/windows/ids/engines": () => json(200, engines("ready", null)),
    });
    renderWithSession(<CaptureSpoolPanel labels={S} never="—" locale="tr" />, "analyst", f as unknown as typeof fetch);
    expect(await screen.findByText(S.spool.loadError)).toBeInTheDocument();
  });
});
