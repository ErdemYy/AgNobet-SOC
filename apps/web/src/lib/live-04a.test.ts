import { describe, expect, it } from "vitest";

import { liveNetworkLabels } from "@/i18n/live-network";
import { commandLabels } from "@/i18n/command-center";
import { plainError } from "./error-messages";
import { SNAPSHOT_IDLE } from "./live-feed.fixtures";
import { atLeast, connectionsCapped, endpointsCapped, parseSnapshot, type LiveSnapshot } from "./live-network";

const with_ = (o: Partial<LiveSnapshot>) => ({ ...SNAPSHOT_IDLE, ...o });

describe("endpoint and connection totals", () => {
  it("knows a total only while nothing had to leave the table", () => {
    const d = SNAPSHOT_IDLE.devices;
    expect(endpointsCapped({ ...d, count: 256, evicted: 0 })).toBe(false);
    expect(endpointsCapped({ ...d, count: 256, evicted: 1 })).toBe(true);
    expect(atLeast(256, true, "tr")).toBe("256+");
    expect(atLeast(1256, false, "tr")).toBe("1.256");
  });
  it("marks connections only when the flow table is full now", () => {
    const c = SNAPSHOT_IDLE.connections, limits = { maxFlows: 256 };
    expect(connectionsCapped(with_({ connections: { ...c, active: 256, evicted: 9 }, limits }))).toBe(true);
    expect(connectionsCapped(with_({ connections: { ...c, active: 90, evicted: 9 }, limits }))).toBe(false);
    expect(connectionsCapped(with_({ connections: { ...c, active: 256, evicted: 0 }, limits }))).toBe(false);
  });
  it("never names an address a device", () => {
    for (const locale of ["tr", "en"] as const) {
      const text = JSON.stringify([liveNetworkLabels[locale].titles, liveNetworkLabels[locale].kpi, commandLabels[locale].cc.kpi]);
      expect(text).not.toMatch(/cihaz|devices? on|Network devices|Observed devices/i);
    }
  });
});

describe("contract additions", () => {
  const way = { outbound: { packets: 1, bytes: 2 }, inbound: { packets: 0, bytes: 0 }, internal: { packets: 0, bytes: 0 } };
  const parse = (extra: object) => parseSnapshot(with_({ traffic: { ...SNAPSHOT_IDLE.traffic, ...extra } }));
  it("accepts a server with and without them, and rejects malformed ones", () => {
    expect(parse({})).not.toBeNull();
    expect(parse({ seriesThrough: null, direction: null })).not.toBeNull();
    expect(parse({ seriesThrough: 12, direction: way })).not.toBeNull();
    expect(parse({ seriesThrough: "12" })).toBeNull();
    expect(parse({ direction: { ...way, inbound: { packets: -1, bytes: 0 } } })).toBeNull();
    expect(parse({ direction: { outbound: way.outbound } })).toBeNull();
  });
});

describe("error texts", () => {
  it("never shows a code", () => {
    for (const locale of ["tr", "en"] as const) for (const code of ["pcap_header", "network_error", "toString", ""])
      expect(plainError(locale, code)).not.toMatch(/_|toString/);
    expect(plainError("tr", "x_y", { x_y: "Metin." })).toBe("Metin.");
  });
  it("states what an alert means in both languages, without promising that there are no false ones", () => {
    expect(liveNetworkLabels.tr.alertsMean).toBe("Alarmlar şüpheli davranışları bildirir. Yanlış pozitifler olabilir ve analist incelemesi gerekebilir.");
    expect(liveNetworkLabels.en.alertsMean).toContain("False positives are possible");
    expect(JSON.stringify([liveNetworkLabels.tr.empty, liveNetworkLabels.en.empty])).not.toMatch(/saldırı yoksa|real attack/);
  });
});
