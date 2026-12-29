import type { DeviceKind } from "@/lib/device-memory";
import { DEVICE_STATES, DEVICE_KINDS, type DeviceState } from "@/lib/inventory";
import type { Look } from "./device-look";

/**
 * Where everything stands on the network map. This computer is the middle (0, 0); the internet is above it; devices stand
 * around it in sectors, one per group. A place says which group a device is in and nothing about cables or distance.
 * Marks keep so much room between them that no two labels meet, however many devices there are (map-layout.test.ts).
 */
export type Shape = "wide" | "narrow";
/** `first`, `next`: radius of the first ring and the step to every further one. `gap`: room for one mark. `sx`, `sy`: a wide
 *  window gets a wide ellipse, a phone a tall one. `label`: the widest name. */
export const FORM = {
  wide: { first: 200, next: 130, gap: 128, sx: 1.3, sy: 1, label: 132 },
  narrow: { first: 146, next: 98, gap: 97, sx: 1, sy: 1.55, label: 84 },
} as const;
const TURN = Math.PI / 180;
/** The top stays free for the gateway and the internet. */
const FROM = -46 * TURN, SPAN = 252 * TURN;
const angleOf = (r: number, gap: number) => 2 * Math.asin(gap / 2 / r);

export type GroupBy = "kind" | "state";
export type GroupId = DeviceKind | "unknown" | DeviceState;
export interface Group { id: GroupId; of: Look[] }
export interface Spot { x: number; y: number }
export interface Sector { id: GroupId; from: number; to: number; r: number }
export interface Layout { spots: Map<string, Spot>; sectors: Sector[]; rings: number[] }

const isGate = (l: Look) => l.row.roles.includes("gateway");
/** Sorted by identity, so that a device keeps its place when its numbers change. The gateway stands apart. */
export function groupsOf(items: Look[], by: GroupBy): { gates: Look[]; groups: Group[] } {
  const sorted = [...items].sort((a, b) => a.row.id.localeCompare(b.row.id)), rest = sorted.filter(l => !isGate(l));
  const ids: readonly GroupId[] = by === "kind" ? [...DEVICE_KINDS, "unknown"] : DEVICE_STATES;
  return { gates: sorted.filter(isGate), groups: ids.map(id => ({ id, of: rest.filter(l => (by === "kind" ? l.kind : l.row.state) === id) })).filter(g => g.of.length > 0) };
}

export const at = (r: number, a: number, shape: Shape): Spot => ({ x: Math.cos(a) * r * FORM[shape].sx, y: Math.sin(a) * r * FORM[shape].sy });

/** The share of the half circle that every group gets on `last + 1` rings, or null when somebody would not fit. */
function share(sizes: number[], radii: number[], gap: number): number[] | null {
  const least = angleOf(radii.at(-1)!, gap) * 1.001;
  if (least * sizes.length > SPAN) return null;
  const fixed = new Set<number>();
  let angles: number[] = [];
  for (;;) {
    const room = SPAN - least * fixed.size, all = sizes.reduce((s, n, i) => (fixed.has(i) ? s : s + n), 0);
    angles = sizes.map((n, i) => (fixed.has(i) ? least : room * n / all));
    const small = angles.findIndex((a, i) => !fixed.has(i) && a < least);
    if (small < 0) break;
    fixed.add(small);
  }
  return angles.every((a, i) => radii.reduce((s, r) => s + Math.floor(a / angleOf(r, gap)), 0) >= sizes[i]!) ? angles : null;
}

/** `open`: groups whose devices are drawn one by one. A closed group is one mark. */
export function layoutOf(groups: Group[], open: ReadonlySet<GroupId>, gates: Look[], internet: string[], shape: Shape = "wide"): Layout {
  const { first, next, gap, sy } = FORM[shape];
  const spots = new Map<string, Spot>(), sectors: Sector[] = [];
  const seats = groups.map(g => (open.has(g.id) ? g.of.map(l => l.row.id) : [`group-${g.id}`]));
  let radii: number[] = [first], angles = seats.length ? share(seats.map(s => s.length), radii, gap) : [];
  while (!angles) { radii = [...radii, first + next * radii.length]; angles = share(seats.map(s => s.length), radii, gap); }
  let start = FROM;
  seats.forEach((ids, i) => {
    const wide = angles[i]!;
    let left = ids, r: number = first;
    for (const ring of radii) {
      const here = left.slice(0, Math.floor(wide / angleOf(ring, gap)));
      if (!here.length) continue;
      here.forEach((id, n) => spots.set(id, at(ring, start + wide * (n + .5) / here.length, shape)));
      left = left.slice(here.length); r = ring;
      if (!left.length) break;
    }
    sectors.push({ id: groups[i]!.id, from: start, to: start + wide, r });
    start += wide;
  });
  gates.forEach((l, i) => spots.set(l.row.id, at(first + next * i, -134 * TURN, shape)));
  const top = first * sy + 70;
  spots.set("internet", { x: 0, y: -top });
  // The largest addresses in rows above the internet mark; the middle of a row stands higher, like the edge of a globe.
  const row = shape === "wide" ? 4 : 3, step = shape === "wide" ? 150 : 92;
  internet.forEach((id, i) => { const n = i % row, of = Math.min(row, internet.length - i + n), off = n - (of - 1) / 2; spots.set(id, { x: off * step, y: -top - 104 * (Math.floor(i / row) + 1) + off * off * 9 }); });
  return { spots, sectors, rings: radii };
}
export const ENDPOINTS_MAX = 12;

/** Where the drawing stands: `k` enlarges it, `x` and `y` are the place of this computer in the window. */
export interface Frame { k: number; x: number; y: number }
export interface Box { w: number; h: number; /** Covered on the right by the detail panel. */ covered: number }
export const ZOOM = { min: .22, max: 2.4, fit: 1.12 } as const;
const PAD = { x: 74, top: 46, bottom: 66 };

/** Shows all of these places at once, as large as they fit. */
export function fitted(spots: Iterable<Spot>, box: Box, most: number = ZOOM.fit): Frame {
  const all = [...spots];
  const x0 = Math.min(...all.map(s => s.x)) - PAD.x, x1 = Math.max(...all.map(s => s.x)) + PAD.x, y0 = Math.min(...all.map(s => s.y)) - PAD.top, y1 = Math.max(...all.map(s => s.y)) + PAD.bottom;
  const w = Math.max(120, box.w - box.covered), k = Math.min(most, Math.max(ZOOM.min, Math.min(w / (x1 - x0), box.h / (y1 - y0))));
  return { k, x: w / 2 - (x0 + x1) / 2 * k, y: box.h / 2 - (y0 + y1) / 2 * k };
}
/** Zooms so that the point under the fingers or the pointer stays where it is. */
export function zoomed(f: Frame, by: number, px: number, py: number): Frame {
  const k = Math.min(ZOOM.max, Math.max(ZOOM.min, f.k * by)), part = k / f.k;
  return { k, x: px - (px - f.x) * part, y: py - (py - f.y) * part };
}
/** This computer never leaves the window altogether: the way back stays in sight. */
export const moved = (f: Frame, dx: number, dy: number, box: Box, reach: number): Frame => {
  const edge = reach * f.k;
  return { k: f.k, x: Math.min(box.w + edge - 80, Math.max(80 - edge, f.x + dx)), y: Math.min(box.h + edge - 80, Math.max(80 - edge, f.y + dy)) };
};
