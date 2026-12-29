"use client";

import { useId, useMemo, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import type { Locale } from "@/i18n/config";
import { axisTicks, niceMax } from "@/lib/command-center";
import { bucketLabel, type SeriesPoint } from "@/lib/live-network";
import { smoothPath } from "@/lib/smooth-path";
import { trafficWindow } from "@/lib/traffic-window";

const L = {
  tr: { table: "Tablo", chart: "Grafik", time: "Yerel saat", value: "Değer", none: "Kayıt yok", began: "Oturum başı", s: "sn", ago: (n: number) => `−${n} sn`,
    now: "son", second: "son saniye", desc: (name: string, n: number) => `${name}, son ${n} saniye`, gap: (n: number) => `${n} saniyenin ölçümü sunucudan gelmedi; o saniyelerin trafiği bilinmiyor.`, quiet: (n: number) => `Son ${n} saniyede paket görülmedi` },
  en: { table: "Table", chart: "Chart", time: "Local time", value: "Value", none: "No record", began: "Session start", s: "s", ago: (n: number) => `−${n} s`,
    now: "latest", second: "latest second", desc: (name: string, n: number) => `${name}, last ${n} seconds`, gap: (n: number) => `${n} second${n === 1 ? "" : "s"} without a reading from the server; the traffic then is unknown.`, quiet: (n: number) => `No packet seen in the last ${n} seconds` },
};
const W = 1000, H = 200, STEP = 30;

/**
 * Measures of one unit per second over a fixed window (single axis), shared by the Command Center and the live pages so
 * that the same data always looks the same. `lines` draws several of them (in and out); alone, `value` draws one. A second without a packet is drawn as zero only when the server says
 * that it observed it; one that it did not explain stays a gap. Pointer, touch and arrow
 * keys read one second at a time; the table shows the same numbers.
 */
export interface SeriesLine { id: string; label: string; mark?: string; tone: "primary" | "blue"; value: (p: SeriesPoint) => number }

export function SeriesChart({ locale, points, now, through, value, lines: given, format, label, empty, windowSeconds = 120, testId, valueTestId, tone = "primary", head, cursor: shared, onCursor }: {
  locale: Locale; points: SeriesPoint[]; now?: string | undefined; through?: number | null | undefined; value: (p: SeriesPoint) => number;
  lines?: readonly SeriesLine[]; format: (n: number) => string;
  label: string; empty: string; windowSeconds?: number; testId: string; valueTestId?: string; tone?: "primary" | "blue"; head?: ReactNode;
  /** Charts of the same window share the second that is being read: pass one state to all of them. */
  cursor?: number | null; onCursor?: (second: number | null) => void;
}) {
  const t = L[locale];
  const id = useId();
  const [own, setOwn] = useState<number | null>(null);
  const at = onCursor ? shared ?? null : own;
  const setAt = (second: number | null) => { setOwn(second); onCursor?.(second); };
  const [table, setTable] = useState(false);
  const view = useMemo(() => trafficWindow(points, windowSeconds, now, through), [points, windowSeconds, now, through]);
  const shown = view?.points ?? [];
  const last = shown.at(-1);
  const lines = given ?? [{ id: "value", label, tone, value }];
  const max = niceMax(Math.max(0, ...shown.flatMap(p => lines.map(l => l.value(p)))));
  const span = view ? view.end - view.start : 1;
  const fx = (s: number) => view ? (s - view.start) / span : 0;
  const x = (s: number) => (fx(s) * W).toFixed(1);
  // Many short seconds are read as a shape: the line is smooth, but passes through every measured second.
  const line = (run: SeriesPoint[], of: SeriesLine["value"]) => {
    const at = run.map(p => [fx(p.t) * W, H * (1 - of(p) / max)] as const);
    return run.length === 1 ? `${smoothPath(at)}h0` : smoothPath(at);   // a round cap draws the dot
  };
  const read = (p: SeriesPoint) => given ? given.map(l => `${l.label} ${format(l.value(p))}`).join(", ") : format(value(p));
  const cursor = at !== null && view && at >= view.start && at <= view.end ? at : null;
  const active = cursor === null ? undefined : shown.find(p => p.t === cursor);
  const when = (p: SeriesPoint) => p.measuredAt || !view ? bucketLabel(p, locale) : t.ago(view.end - p.t);
  const ticks = Array.from({ length: Math.floor(windowSeconds / STEP) }, (_, i) => windowSeconds - i * STEP);

  function pick(e: PointerEvent<HTMLDivElement>) {
    if (!view) return;
    const box = e.currentTarget.getBoundingClientRect();
    if (box.width) setAt(view.start + Math.round(Math.min(1, Math.max(0, (e.clientX - box.left) / box.width)) * span));
  }
  function key(e: KeyboardEvent) {
    if (e.key === "Escape") return setAt(null);
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const i = shown.findIndex(p => p.t === cursor);
    const next = e.key === "ArrowLeft" ? (i < 0 ? shown.length - 1 : Math.max(0, i - 1)) : (i < 0 ? 0 : Math.min(shown.length - 1, i + 1));
    setAt(shown[next]!.t);
  }

  return <div className="ts" data-testid={testId} data-points={shown.length} data-zeros={view?.zeros} data-missing={view?.missing} data-tone={tone}>
    <div className="ts-head">
      {head}
      <p className="ts-now">{given ? given.map(l => <span key={l.id} className="ts-key" data-tone={l.tone}><i aria-hidden />{l.mark && <span aria-hidden>{l.mark}</span>}{l.label} <b data-testid={`${testId}-${l.id}`}>{last ? format(l.value(last)) : "—"}</b></span>)
        : <b data-testid={valueTestId}>{last ? format(value(last)) : "—"}</b>}
        {last && view && <span>{view.end - last.t > 1 ? when(last) : t.second}</span>}</p>
      {shown.length > 0 && <button type="button" className="ts-toggle" onClick={() => setTable(v => !v)} aria-controls={id} aria-pressed={table}>
        {table ? t.chart : t.table}</button>}
    </div>
    {!view || !shown.length ? <p className="ts-empty" data-testid={`${testId}-empty`}>{view ? t.quiet(windowSeconds) : empty}</p>
      : table ? <div id={id} className="ts-table" tabIndex={0} role="region" aria-label={t.desc(label, windowSeconds)}><table className="lns-table">
          <thead><tr><th scope="col">{t.time}</th>{lines.map(l => <th key={l.id} scope="col" className="num">{l.label}</th>)}</tr></thead>
          <tbody>{[...shown].reverse().map(p => <tr key={p.t}><td><time dateTime={p.measuredAt}>{when(p)}</time></td>{lines.map(l => <td key={l.id} className="num">{format(l.value(p))}</td>)}</tr>)}</tbody>
        </table></div>
      : <div id={id} className="ts-plot">
          <div className="ts-y" aria-hidden>{axisTicks(max).reverse().map(v => <span key={v}>{format(v)}</span>)}</div>
          <div className="ts-area" role="img" tabIndex={0} aria-label={`${t.desc(label, windowSeconds)}: ${last ? read(last) : t.none}`}
            onPointerDown={pick} onPointerMove={pick} onPointerLeave={e => { if (e.pointerType !== "touch") setAt(null); }} onKeyDown={key} onBlur={() => setAt(null)}>
            <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden>
              {view.sessionStart !== null && <rect className="ts-before" x="0" y="0" width={x(view.sessionStart)} height={H} />}
              {axisTicks(H).map(v => <line key={v} className="ts-gridline" x1="0" x2={W} y1={v} y2={v} vectorEffect="non-scaling-stroke" />)}
              {lines.map(l => <g key={l.id} data-line={l.tone}>{view.segments.map(run => <g key={run[0]!.t}>
                <path className="ts-fill" d={`${line(run, l.value)}L${x(run.at(-1)!.t)},${H}L${x(run[0]!.t)},${H}Z`} />
                <path className="ts-line" data-single={run.length === 1 || undefined} d={line(run, l.value)} vectorEffect="non-scaling-stroke" /></g>)}</g>)}
              {view.sessionStart !== null && <line className="ts-start" x1={x(view.sessionStart)} x2={x(view.sessionStart)} y1="0" y2={H} vectorEffect="non-scaling-stroke" />}
              {cursor !== null && <line className="ts-cursor" x1={x(cursor)} x2={x(cursor)} y1="0" y2={H} vectorEffect="non-scaling-stroke" />}
            </svg>
            {view.sessionStart !== null && fx(view.sessionStart) > 0.2 && <span className="ts-start-label" style={{ right: `${(1 - fx(view.sessionStart)) * 100}%` }}>{t.began}</span>}
            {active && lines.map(l => <span key={l.id} className="ts-dot" data-line={l.tone} style={{ left: `${fx(active.t) * 100}%`, top: `${100 - l.value(active) / max * 100}%` }} aria-hidden />)}
            {cursor !== null && <span className="ts-tip" role={own !== null ? "status" : undefined} style={fx(cursor) > 0.5 ? { right: `${(1 - fx(cursor)) * 100}%` } : { left: `${fx(cursor) * 100}%` }}>
              {active && given ? given.map(l => <b key={l.id} className="ts-tip-value" data-line={l.tone}>{l.label} {format(l.value(active))}</b>) : <b className="ts-tip-value">{active ? format(value(active)) : t.none}</b>}<span>{active ? when(active) : t.ago(view.end - cursor)}</span></span>}
          </div>
          <div className="ts-x" aria-hidden>{ticks.map((n, i) => <span key={n} data-minor={i % 2 === 1 || undefined} style={{ left: `${(i * STEP) / windowSeconds * 100}%` }}>{t.ago(n)}</span>)}
            <span className="ts-x-end">{view.endAt ? bucketLabel({ t: view.end, measuredAt: view.endAt.toISOString(), packets: 0, bytes: 0 }, locale) : t.now}</span></div>
        </div>}
    {view && shown.length > 0 && !table && view.missing > 0 && <p className="ts-note">{t.gap(view.missing)}</p>}
  </div>;
}
