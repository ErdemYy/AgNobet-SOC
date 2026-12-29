import { describe, expect, it } from "vitest";

import { DEVICE_KINDS, type DeviceRow } from "@/lib/inventory";
import type { Look } from "./device-look";
import { fitted, FORM, groupsOf, layoutOf, moved, ZOOM, zoomed, type GroupId, type Shape } from "./map-layout";

const kinds = [...DEVICE_KINDS, "unknown"] as const;
const look = (i: number, over: Partial<Look> = {}): Look => ({ row: { id: `dev-${String(i).padStart(4, "0")}`, roles: i ? [] : ["gateway"], state: "observed_recently" } as unknown as DeviceRow, record: null, name: "", kind: kinds[i * i % kinds.length]!, basis: null, confidence: null, fresh: false, alerts: 0, ...over });

describe("the places on the network map", () => {
  it.each((["wide", "narrow"] as Shape[]).flatMap(shape => [1, 2, 7, 23, 60, 140, 257].flatMap(n => ["all", "none", "one"].map(open => [shape, n, open] as const))))("%s window, %i devices, %s open: no two marks or names meet", (shape, n, how) => {
    const { gates, groups } = groupsOf(Array.from({ length: n }, (_, i) => look(i)), "kind");
    const open = new Set<GroupId>(how === "all" ? groups.map(g => g.id) : how === "one" ? groups.slice(0, 1).map(g => g.id) : []);
    const { spots } = layoutOf(groups, open, gates, Array.from({ length: 12 }, (_, i) => `ep-${i}`), shape);
    const all = [{ x: 0, y: 0 }, ...spots.values()];
    const met = all.flatMap((a, i) => all.slice(i + 1).filter(b => Math.abs(a.x - b.x) < FORM[shape].label && Math.abs(a.y - b.y) < 72).map(b => [a, b]));
    expect(met).toEqual([]);
    // Every device has a place of its own or stands in a closed group.
    expect(spots.size).toBe(1 + 12 + gates.length + groups.reduce((s, g) => s + (open.has(g.id) ? g.of.length : 1), 0));
  });

  it("shows everything at once, beside the open details", () => {
    const f = fitted([{ x: 0, y: 0 }, { x: 900, y: 300 }, { x: -700, y: -500 }], { w: 1200, h: 600, covered: 400 });
    for (const p of [{ x: 900, y: 300 }, { x: -700, y: -500 }]) {
      expect(f.x + p.x * f.k).toBeGreaterThan(0); expect(f.x + p.x * f.k).toBeLessThan(800);
      expect(f.y + p.y * f.k).toBeGreaterThan(0); expect(f.y + p.y * f.k).toBeLessThan(600);
    }
  });

  it("zooms around the pointer, within limits, and never loses this computer", () => {
    const from = { k: 1, x: 500, y: 300 }, near = zoomed(from, 2, 700, 300);
    expect((700 - near.x) / near.k).toBeCloseTo((700 - from.x) / from.k);
    expect(zoomed(from, 99, 0, 0).k).toBe(ZOOM.max);
    expect(zoomed(from, 0.001, 0, 0).k).toBe(ZOOM.min);
    expect(moved(from, 99999, 0, { w: 1000, h: 600, covered: 0 }, 300).x).toBe(1220);
  });
});
