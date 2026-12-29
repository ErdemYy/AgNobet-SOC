import { describe, expect, it } from "vitest";

import type { SeriesPoint } from "./live-network";
import { bucketLabel } from "./live-network";
import { trafficWindow } from "./traffic-window";

const T0 = Date.parse("2026-12-22T11:03:00Z");
const at = (offset: number): SeriesPoint => ({ t: 5000 + offset, offset, measuredAt: new Date(T0 + offset * 1000 + 20).toISOString(), packets: offset + 1, bytes: 100 });
const run = (...offsets: number[]) => offsets.map(at);
const iso = (offset: number) => new Date(T0 + offset * 1000).toISOString();

describe("fixed traffic window", () => {
  it("keeps the 120 s axis when the session is only five seconds old", () => {
    const w = trafficWindow(run(0, 1, 2, 3, 4), 120, iso(5.4))!;
    expect(w.end - w.start).toBe(119);
    expect(w.end).toBe(5004);
    expect(w.sessionStart).toBe(5000);
    expect(w.missing).toBe(0);
  });
  it("breaks at missing seconds and counts them without inventing a value", () => {
    const w = trafficWindow(run(0, 1, 4, 6), 120, iso(7.2))!;
    expect(w.segments.map(s => s.map(p => p.offset))).toEqual([[0, 1], [4], [6]]);
    expect(w.missing).toBe(3);
    expect(w.points).toHaveLength(4);
  });
  it("moves the right edge past the last record of a quiet network", () => {
    const w = trafficWindow(run(0, 1), 120, iso(42))!;
    expect(w.end).toBe(5000 + 40);
    expect(w.missing).toBe(0);   // seconds that may not have arrived yet are not reported as lost
    expect(trafficWindow(run(0, 1), 120, iso(400))!.points).toEqual([]);   // everything is older than the window
  });
  it("fills observed quiet seconds with a measured zero up to the last completed second", () => {
    const w = trafficWindow(run(0, 1, 4), 120, iso(42), 5000 + 8)!;
    expect(w.end).toBe(5008);
    expect(w.points.map(p => p.packets)).toEqual([1, 2, 0, 0, 5, 0, 0, 0, 0]);
    expect(w).toMatchObject({ zeros: 6, missing: 0, sessionStart: 5000 });
    expect(w.segments).toHaveLength(1);
    expect(w.points[2]).toMatchObject({ offset: 2, measuredAt: iso(2.02) });
    expect(w.end - w.start).toBe(119);                                        // the axis stays 120 s
  });
  it("does not call a second lost that the server has not completed yet", () => {
    // LIVE-03: every second had a record, yet the late last one was shown as a gap.
    const w = trafficWindow(run(...Array.from({ length: 60 }, (_, i) => i)), 120, iso(62.4), 5059)!;
    expect(w).toMatchObject({ end: 5059, missing: 0, zeros: 0 });
    expect(trafficWindow(run(0, 1, 2), 120, iso(5), null)!.missing).toBe(0);
  });
  it("shows a long quiet spell as zeros, not as an empty window", () => {
    const w = trafficWindow(run(0, 1), 120, iso(400), 5399)!;
    expect(w.points).toHaveLength(120);
    expect(w.points.every(p => p.packets === 0)).toBe(true);
  });
  it("drops older seconds and the session start once the window is full", () => {
    const w = trafficWindow(Array.from({ length: 200 }, (_, i) => at(i)), 120, iso(200.5))!;
    expect(w.points[0]!.offset).toBe(80);
    expect(w.sessionStart).toBeNull();
    expect(w.missing).toBe(0);
  });
  it("ends at the last record without a server time, times or data", () => {
    expect(trafficWindow([{ t: 9, packets: 1, bytes: 1 }], 120, iso(5))).toMatchObject({ end: 9, endAt: null, sessionStart: null });
    expect(trafficWindow(run(0, 1), 120)!.end).toBe(5001);
    expect(trafficWindow([], 120, iso(1))).toBeNull();
  });
  it("shows one instant in the viewer's zone and in UTC", () => {
    const w = trafficWindow(run(0, 1), 120, iso(2.5))!;
    const end = { t: w.end, measuredAt: w.endAt!.toISOString(), packets: 0, bytes: 0 };
    expect(bucketLabel(end, "tr", "Europe/Istanbul")).toBe("14:03:01");
    expect(bucketLabel(end, "tr", "UTC")).toBe("11:03:01");
  });
});
