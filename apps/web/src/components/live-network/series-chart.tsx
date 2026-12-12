"use client";

import { useId, useMemo, useState, type KeyboardEvent, type PointerEvent } from "react";
import type { SeriesPoint } from "@/lib/live-network";

/**
 * One measure over the last N seconds (single series, single axis). Only completed seconds received from the API
 * are drawn; missing seconds inside the window are real zeros only if the API reported them, otherwise gaps are
 * left as they are (no interpolation, no invented points). Hover/focus shows a crosshair and the exact value; a
 * table view exposes the same numbers.
 */
export function SeriesChart({ points, value, color, label, format, empty, labels, windowSeconds = 120, testId }: {
  points: SeriesPoint[]; value: (p: SeriesPoint) => number; color: string; label: string; format: (n: number) => string;
  empty: string; windowSeconds?: number; testId: string;
  labels: { now: string; tableView: string; chartView: string; time: string; value: string; ago: (s: number) => string; desc: (l: string, n: number) => string };
}) {
  const id = useId();
  const [hover, setHover] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const W = 640, H = 180, L = 52, R = 12, T = 12, B = 26;
  const last = points.length ? points[points.length - 1]!.t : 0;
  const view = useMemo(() => points.filter(p => p.t > last - windowSeconds), [points, last, windowSeconds]);
  const max = Math.max(1, ...view.map(value));
  const nice = niceMax(max);
  const x = (t: number) => L + ((t - (last - windowSeconds + 1)) / Math.max(1, windowSeconds - 1)) * (W - L - R);
  const y = (v: number) => T + (1 - v / nice) * (H - T - B);
  // Break the line where seconds are missing instead of joining across a gap.
  const segments: SeriesPoint[][] = [];
  for (const p of view) {
    const seg = segments[segments.length - 1];
    if (seg && p.t - seg[seg.length - 1]!.t === 1) seg.push(p);
    else segments.push([p]);
  }
  const path = (seg: SeriesPoint[]) => seg.map((p, i) => `${i ? "L" : "M"}${x(p.t).toFixed(1)},${y(value(p)).toFixed(1)}`).join("");
  const area = (seg: SeriesPoint[]) => `${path(seg)}L${x(seg[seg.length - 1]!.t).toFixed(1)},${y(0)}L${x(seg[0]!.t).toFixed(1)},${y(0)}Z`;
  const active = hover === null ? null : view[hover] ?? null;

  function pick(e: PointerEvent<SVGSVGElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    let best = -1, dist = Infinity;
    view.forEach((p, i) => { const d = Math.abs(x(p.t) - px); if (d < dist) { dist = d; best = i; } });
    setHover(best >= 0 ? best : null);
  }
  function key(e: KeyboardEvent<SVGSVGElement>) {
    if (!view.length) return;
    if (e.key === "ArrowLeft") { setHover(h => Math.max(0, (h ?? view.length) - 1)); e.preventDefault(); }
    if (e.key === "ArrowRight") { setHover(h => Math.min(view.length - 1, (h ?? -1) + 1)); e.preventDefault(); }
    if (e.key === "Escape") setHover(null);
  }

  return <div className="lns-chart" data-testid={testId} data-points={view.length}>
    <div className="lns-chart-head">
      <p className="lns-chart-value" aria-live="off">{view.length ? format(value(view[view.length - 1]!)) : "—"}</p>
      {view.length > 0 && <button type="button" className="lns-link" onClick={() => setTable(t => !t)} aria-controls={id}>
        {table ? labels.chartView : labels.tableView}</button>}
    </div>
    {!view.length ? <p className="lns-empty" data-testid={`${testId}-empty`}>{empty}</p> : table ?
      <div id={id} className="lns-table-wrap" tabIndex={0}><table className="lns-table">
        <caption className="sr-only">{labels.desc(label, windowSeconds)}</caption>
        <thead><tr><th scope="col">{labels.time}</th><th scope="col">{labels.value}</th></tr></thead>
        <tbody>{[...view].reverse().slice(0, 30).map(p => <tr key={p.t}><td>{labels.ago(last - p.t)}</td><td className="num">{format(value(p))}</td></tr>)}</tbody>
      </table></div> :
      <svg id={id} viewBox={`0 0 ${W} ${H}`} className="lns-svg" role="img" tabIndex={0}
        aria-label={`${labels.desc(label, windowSeconds)}: ${format(value(view[view.length - 1]!))}`}
        onPointerMove={pick} onPointerLeave={() => setHover(null)} onKeyDown={key} onBlur={() => setHover(null)}>
        {[0, 0.5, 1].map(f => <g key={f}>
          <line x1={L} x2={W - R} y1={y(nice * f)} y2={y(nice * f)} className="lns-grid" />
          <text x={L - 8} y={y(nice * f) + 4} textAnchor="end" className="lns-axis">{format(nice * f)}</text>
        </g>)}
        <text x={L} y={H - 6} className="lns-axis">{labels.ago(windowSeconds)}</text>
        <text x={W - R} y={H - 6} textAnchor="end" className="lns-axis">{labels.now}</text>
        {segments.map((seg, i) => <g key={i}>
          <path d={area(seg)} fill={color} opacity={0.12} />
          {seg.length > 1 ? <path d={path(seg)} fill="none" stroke={color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
            : <circle cx={x(seg[0]!.t)} cy={y(value(seg[0]!))} r={4} fill={color} />}
        </g>)}
        {active && <g pointerEvents="none">
          <line x1={x(active.t)} x2={x(active.t)} y1={T} y2={H - B} className="lns-crosshair" />
          <circle cx={x(active.t)} cy={y(value(active))} r={5} fill={color} stroke="var(--lns-surface)" strokeWidth={2} />
          <g transform={`translate(${Math.min(x(active.t) + 10, W - R - 150)},${T + 4})`}>
            <rect width={150} height={40} rx={6} className="lns-tip" />
            <text x={10} y={17} className="lns-tip-label">{labels.ago(last - active.t)}</text>
            <text x={10} y={33} className="lns-tip-value">{format(value(active))}</text>
          </g>
        </g>}
      </svg>}
  </div>;
}

function niceMax(v: number) {
  const exp = 10 ** Math.floor(Math.log10(v));
  const f = v / exp;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * exp;
}
