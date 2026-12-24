import type { SeriesPoint } from "./live-network";

export interface TrafficWindow {
  /** First and last second of the axis. The axis always spans the full window, however short the session is. */
  start: number; end: number;
  points: SeriesPoint[];
  /** Seconds in `points` that the server observed without a packet: a measured zero, not a missing reading. */
  zeros: number;
  /** Runs of consecutive seconds. A line is drawn inside a run only, never across a gap. */
  segments: SeriesPoint[][];
  /** The second in which the session began, when that lies inside the window. */
  sessionStart: number | null;
  /**
   * Seconds between two records for which the API sent none and did not say why. Always 0 with `through`. Seconds after
   * the last record are not counted: they may not have arrived yet.
   */
  missing: number;
  /** Wall-clock time of the last second; null when the server sends no times. */
  endAt: Date | null;
}

/**
 * Fixed time axis for the per-second series. `t` is a monotonic bucket number, so only differences are used. The API
 * leaves out seconds without packets. `through` is the last second that the server has completed: up to it an absent
 * second is a measured zero, and it is the right edge. Older servers do not send it; then `now` (the snapshot's own
 * time) moves the edge past the last record, and an absent second stays unexplained.
 */
export function trafficWindow(series: readonly SeriesPoint[], seconds: number, now?: string, through?: number | null): TrafficWindow | null {
  const first = series[0], last = series.at(-1);
  if (!first || !last) return null;
  const known = typeof through === "number" && through >= last.t;
  const age = now && last.measuredAt ? (Date.parse(now) - Date.parse(last.measuredAt)) / 1000 : 0;
  const ahead = known ? through - last.t : Number.isFinite(age) ? Math.max(0, Math.floor(age) - 1) : 0;   // the current second is still filling
  const end = last.t + ahead, start = end - Math.max(2, seconds) + 1;
  const recorded = series.filter(p => p.t >= start);
  const began = first.offset === undefined ? null : first.t - first.offset;
  const points = known ? withZeros(recorded, Math.max(start, began ?? first.t), end, last) : recorded;
  const segments: SeriesPoint[][] = [];
  for (const p of points) {
    const run = segments.at(-1);
    if (run && p.t === run.at(-1)!.t + 1) run.push(p);
    else segments.push([p]);
  }
  const head = points[0], tail = points.at(-1);
  return { start, end, points, segments, zeros: points.length - recorded.length, sessionStart: began !== null && began > start ? began : null,
    missing: head && tail ? tail.t - head.t + 1 - points.length : 0,
    endAt: last.measuredAt ? new Date(Date.parse(last.measuredAt) + ahead * 1000) : null };
}

function withZeros(rows: SeriesPoint[], from: number, to: number, last: SeriesPoint): SeriesPoint[] {
  const have = new Map(rows.map(p => [p.t, p]));
  const at = last.measuredAt ? Date.parse(last.measuredAt) : NaN;
  return Array.from({ length: Math.max(0, to - from + 1) }, (_, i) => {
    const s = from + i;
    return have.get(s) ?? { t: s, packets: 0, bytes: 0,
      ...(last.offset === undefined ? {} : { offset: last.offset + s - last.t }),
      ...(Number.isFinite(at) ? { measuredAt: new Date(at + (s - last.t) * 1000).toISOString() } : {}) };
  });
}
