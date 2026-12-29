import { describe, expect, it } from "vitest";

import {
  axisTicks, buildTree, formatBits, formatBytes, inRange, isTimeRange, mergeTimeline, niceMax, rangeStart, rankThreats,
  resolveSource, seriesPath, sinceFilter, endpointName, endpointParts, linkLevel } from "./command-center";
import type { LiveSnapshot } from "./live-network";

const NOW = Date.parse("2026-12-20T12:00:00Z");

describe("time ranges", () => {
  it("accepts only the four ranges", () => {
    expect(["1h", "24h", "7d", "all"].every(isTimeRange)).toBe(true);
    expect(isTimeRange("30d")).toBe(false);
    expect(isTimeRange(null)).toBe(false);
  });
  it("computes range starts and the UTC since filter", () => {
    expect(rangeStart("1h", NOW)).toBe(NOW - 3_600_000);
    expect(rangeStart("all", NOW)).toBeNull();
    expect(sinceFilter("24h", NOW)).toBe("2026-12-19T12:00");
    expect(sinceFilter("all", NOW)).toBe("");
  });
  it("excludes missing, unparseable and out-of-range timestamps instead of guessing", () => {
    expect(inRange("2026-12-20T11:30:00Z", "1h", NOW)).toBe(true);
    expect(inRange("2026-12-20T10:30:00Z", "1h", NOW)).toBe(false);
    expect(inRange(null, "1h", NOW)).toBe(false);
    expect(inRange("not-a-date", "24h", NOW)).toBe(false);
    expect(inRange(null, "all", NOW)).toBe(true);
  });
});

describe("rankThreats", () => {
  const s = (id: string, severity: string, confidence: number, detected_at: string) =>
    ({ id, severity, confidence, detected_at }) as Parameters<typeof rankThreats>[0][number];
  it("orders by severity, then confidence, then recency", () => {
    const ranked = rankThreats([
      s("a", "medium", 0.9, "2026-12-20T11:00:00Z"),
      s("b", "critical", 0.5, "2026-12-20T09:00:00Z"),
      s("c", "high", 0.7, "2026-12-20T10:00:00Z"),
      s("d", "high", 0.7, "2026-12-20T11:00:00Z"),
      s("e", "high", 0.9, "2026-12-20T08:00:00Z"),
    ]);
    expect(ranked.map(x => x.id)).toEqual(["b", "e", "d", "c", "a"]);
  });
  it("does not mutate its input", () => {
    const input = [s("a", "low", 1, "2026-12-20T00:00:00Z"), s("b", "critical", 1, "2026-12-20T00:00:00Z")];
    rankThreats(input);
    expect(input[0]!.id).toBe("a");
  });
});

describe("resolveSource", () => {
  const snap = (mode: LiveSnapshot["mode"]) => ({ mode }) as LiveSnapshot;
  it("uses the snapshot mode when there is a snapshot", () => {
    expect(resolveSource(snap("real_live"), null)).toBe("real_live");
    expect(resolveSource(snap("isolated_lab"), null)).toBe("isolated_lab");
    expect(resolveSource(snap("idle"), null)).toBe("idle");
  });
  it("separates a deployment without live API from an unreadable one", () => {
    expect(resolveSource(null, "absent")).toBe("historical");
    expect(resolveSource(null, "error")).toBe("unknown");
    expect(resolveSource(null, null)).toBe("unknown");
  });
});

describe("buildTree", () => {
  const pairs = [
    { source: "L1", destination: "P1", connections: 3, packets: 300 },
    { source: "L1", destination: "L2", connections: 1, packets: 50 },
    { source: "P3", destination: "L1", connections: 2, packets: 20 },
    { source: "P1", destination: "P9", connections: 1, packets: 900 },
  ];
  const devices = [
    { tag: "L1", role: "local" as const, addressClass: "private", packets: 370 },
    { tag: "L2", role: "local" as const, addressClass: "private", packets: 50 },
    { tag: "P1", role: "peer" as const, addressClass: "public", packets: 1200 },
    { tag: "P3", role: "peer" as const, addressClass: "multicast", packets: 20 },
  ];
  it("puts the busiest local endpoint at the hub and its neighbours below, busiest first", () => {
    const tree = buildTree(pairs, devices, [], 8)!;
    expect(tree.hub).toMatchObject({ id: "L1", kind: "self", packets: 370, connections: 6 });
    expect(tree.leaves.map(l => [l.id, l.kind])).toEqual([["P1", "internet"], ["L2", "self"], ["P3", "multicast"]]);
    // P9 never talks to the hub: it is counted as omitted, not drawn.
    expect(tree.omitted).toBe(1);
  });
  it("falls back to the busiest endpoint without device roles and keeps an endpoint without a class unknown", () => {
    const tree = buildTree(pairs, [{ tag: "P9", role: "peer", packets: 900 }], [], 8)!;
    expect(tree.hub.id).toBe("P1");
    expect(tree.leaves.find(l => l.id === "P9")?.kind).toBe("unknown");
  });
  it("marks only edges that touch an endpoint with a live alert as suspicious", () => {
    const tree = buildTree(pairs, devices, ["P1", null], 8)!;
    expect(tree.edges.filter(e => e.suspicious).map(e => e.target)).toEqual(["P1"]);
    expect(tree.leaves[0]).toMatchObject({ id: "P1", alerts: 1 });
    // An alert of the hub marks the hub; which of its links it belongs to is not known.
    const own = buildTree(pairs, devices, ["L1"], 8)!;
    expect(own.hub.alerts).toBe(1);
    expect(own.edges.some(e => e.suspicious)).toBe(false);
  });
  it("reads masked labels and role-only labels, and never names a device type", () => {
    expect(endpointName("IPv4 local · 1a2b3c4d", "tr")).toBe("1a2b3c4d (bu bilgisayar)");
    expect(endpointName("IPv4 peer · 1a2b3c4d", "en")).toBe("1a2b3c4d");
    expect([endpointName("IPv6 local", "en"), endpointName("IPv4 peer", "tr")]).toEqual(["this computer", "Karşı uç IPv4"]);
    for (const real of ["192.0.2.7", "2001:db8::1", "IPv4 local x", ""]) expect(endpointName(real, "tr")).toBe(real);
    expect(endpointParts("IPv4 peer · 1a2b3c4d")).toEqual({ code: "1a2b3c4d", role: "peer", family: "IPv4" });
    expect(endpointParts("IPv6 local")).toEqual({ code: null, role: "local", family: "IPv6" });
    const tree = buildTree([{ source: "IPv4 local", destination: "IPv4 peer", connections: 2, packets: 9 }], [], [], 8)!;
    expect([tree.hub.kind, tree.leaves[0]!.kind]).toEqual(["self", "unknown"]);
    const lan = buildTree(pairs, [{ tag: "P1", role: "peer", addressClass: "private", packets: 1 }], [], 8)!;
    expect(lan.hub.kind).toBe("private");
  });
  it("gives a link four weights by its packet share", () => {
    expect([1, 5, 20, 50, 100].map(p => linkLevel(p, 100))).toEqual([1, 2, 3, 4, 4]);
    expect(linkLevel(0, 0)).toBe(1);
  });
  it("limits the leaves and counts the rest", () => {
    const tree = buildTree(pairs, devices, [], 1)!;
    expect(tree.leaves.map(l => l.id)).toEqual(["P1"]);
    expect(tree.omitted).toBe(3);
  });
  it("returns null without pairs (no invented topology) and is deterministic", () => {
    expect(buildTree([], devices, [], 8)).toBeNull();
    expect(buildTree([{ source: "A", destination: "A", connections: 1, packets: 1 }], [], [], 8)).toBeNull();
    expect(buildTree(pairs, devices, [], 8)).toEqual(buildTree(pairs, devices, [], 8));
  });
});

describe("mergeTimeline", () => {
  const changes = [
    { incident_id: "i1", title_en: "Port scan", title_tr: "Port taraması", action: "created", actor_type: "system", occurred_at: "2026-12-20T11:50:00Z" },
    { incident_id: "i2", title_en: "Old", title_tr: "Eski", action: "created", actor_type: "user", occurred_at: "2026-12-10T11:50:00Z" },
  ];
  const live = [
    { at: "2026-12-20T11:55:00Z", kind: "alert" as const, detector: "port_scan", severity: "high", incidentId: "i1" },
    { at: "2026-12-20T11:40:00Z", kind: "session_started" as const },
  ];
  it("merges, filters by range and sorts newest first", () => {
    const out = mergeTimeline(changes, live, "1h", NOW, "tr");
    expect(out.map(e => e.at)).toEqual(["2026-12-20T11:55:00Z", "2026-12-20T11:50:00Z", "2026-12-20T11:40:00Z"]);
    expect(out[1]).toMatchObject({ kind: "incident", title: "Port taraması" });
  });
  it("adds detection signals with their source and keeps them in range", () => {
    const signals = [
      { id: "s1", title_en: "Scan", title_tr: "Tarama", severity: "high", src_ip: "10.0.0.5", detected_at: "2026-12-20T11:58:00Z" },
      { id: "s2", title_en: "Old", title_tr: "Eski", severity: "low", src_ip: "10.0.0.6", detected_at: "2026-12-01T00:00:00Z" },
    ] as unknown as Parameters<typeof mergeTimeline>[6];
    const out = mergeTimeline(changes, live, "1h", NOW, "tr", 12, signals);
    expect(out[0]).toEqual({ kind: "signal", at: "2026-12-20T11:58:00Z", signalId: "s1", title: "Tarama", severity: "high", source: "10.0.0.5" });
    expect(out.some(e => e.kind === "signal" && e.signalId === "s2")).toBe(false);
  });
  it("includes older items for the full range and honours the limit", () => {
    expect(mergeTimeline(changes, live, "all", NOW, "en")).toHaveLength(4);
    expect(mergeTimeline(changes, live, "all", NOW, "en", 2)).toHaveLength(2);
  });
});

describe("formatting and chart helpers", () => {
  it("formats bytes and bits", () => {
    expect(formatBytes(999, "en")).toBe("999 B");
    expect(formatBytes(1500, "en")).toBe("1.5 kB");
    expect(formatBits(125_000, "en")).toBe("1 Mb/s");
  });
  it("builds a series path and nice axis maxima", () => {
    expect(seriesPath([1], 100, 10)).toBe("");
    expect(seriesPath([0, 10], 100, 10, 10)).toBe("M0.0,10.0L100.0,0.0");
    expect(seriesPath([0, 0], 100, 10)).toBe("M0.0,10.0L100.0,10.0");
    expect([niceMax(0), niceMax(3), niceMax(17), niceMax(420)]).toEqual([1, 5, 20, 500]);
    expect(axisTicks(500)).toEqual([0, 125, 250, 375, 500]);
    expect(axisTicks(10, 2)).toEqual([0, 5, 10]);
  });
});
