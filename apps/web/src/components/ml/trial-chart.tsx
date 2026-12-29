"use client";

import { useId, useState, type KeyboardEvent, type PointerEvent } from "react";

import { liveDetectorName } from "@/i18n/detector-names";
import type { TrialText } from "@/i18n/model-trials";
import { codeText } from "@/lib/code-text";
import { axisTicks } from "@/lib/command-center";
import { format } from "@/lib/format";
import { axisTop, clock, scoreRuns, WINDOW as STEP, type TrialPoint, type TrialResult } from "@/lib/model-trials";

const W = 1000, H = 200, CUT = 5;

/** The score of one model over one recording, its threshold, and two lanes on the same time axis: what the model marked and
 * when a rule alerted. A window without a score is shaded and never drawn as zero; the table has every number. */
export type ChartInput = Pick<TrialResult, "series" | "seconds" | "threshold"> & { unusual: { from: number; to: number }[]; rules: { periods: { detector: string; from: number; to: number }[] } };
export function TrialChart({ result, laidFrom, t, locale, time = clock, exact: at_ = time, upTo }: {
  result: ChartInput; laidFrom: number | null; t: TrialText; locale: string; time?: (seconds: number) => string; exact?: (seconds: number) => string;
  /** While a recording is played: how far it has been analysed. What lies behind it is not missing, only not known yet. */ upTo?: number;
}) {
  const id = useId();
  const [table, setTable] = useState(false);
  const [at, setAt] = useState<number | null>(null);
  const { series, seconds, threshold } = result;
  const highest = Math.max(threshold, ...series.map(p => p.score ?? 0));
  const cut = threshold > 0 && highest > CUT * threshold;
  const max = axisTop(cut ? CUT * threshold : highest);
  const x = (s: number) => (s / seconds * W).toFixed(1), y = (v: number) => (H * (1 - Math.min(v, max) / max)).toFixed(1);
  const left = (s: number) => `${s / seconds * 100}%`;
  const n = (v: number) => v.toLocaleString(locale, { maximumSignificantDigits: 3 });
  const exact = (v: number) => v.toLocaleString(locale, { maximumSignificantDigits: 6 });   // where a score is read beside the threshold
  const gaps = series.filter(p => p.score === null), quiet = Math.max(0, Math.round((upTo ?? seconds) / STEP) - series.length);
  const active = at === null ? undefined : series.find(p => p.at <= at && at < p.at + STEP);
  const state = (p: TrialPoint) => p.score === null ? codeText(t.missingReasons, p.reason, t.otherMissing) : p.over ? t.over : t.under;
  const every = [300, 600, 900, 1800, 3600, 7200].find(s => seconds / s <= 10) ?? 14400;   // at most ten steps, however long a live line is
  const minutes = Array.from({ length: Math.floor(seconds / every) + 1 }, (_, i) => i * every);
  const lateOver = series.some(p => p.score !== null && p.at > seconds * 0.85 && p.score >= threshold);   // the line passes where the label stands

  function pick(e: PointerEvent<HTMLDivElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    if (box.width) setAt(Math.min(seconds - 1, Math.max(0, (e.clientX - box.left) / box.width * seconds)));
  }
  function key(e: KeyboardEvent) {
    if (e.key === "Escape") return setAt(null);
    const step = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;
    if (!step) return;
    e.preventDefault();
    const i = active ? series.indexOf(active) + step : step > 0 ? 0 : series.length - 1;
    setAt(series[Math.min(series.length - 1, Math.max(0, i))]!.at);
  }

  return <div className="ts mt-chart" data-testid="trial-chart" data-points={series.length} data-missing={gaps.length}>
    <div className="ts-head"><h3 className="lns-h2">{t.chart}</h3>
      <button type="button" className="ts-toggle" onClick={() => setTable(v => !v)} aria-controls={id} aria-pressed={table}>{table ? t.chartView : t.table}</button></div>
    {table ? <div id={id} className="ts-table" tabIndex={0} role="region" aria-label={t.chart}><table className="lns-table">
        <thead><tr><th scope="col">{t.time}</th><th scope="col" className="num">{t.score}</th><th scope="col" className="num">{t.threshold}</th><th scope="col">{t.state}</th></tr></thead>
        <tbody>{series.map(p => <tr key={p.at} data-over={p.over || undefined}><td>{at_(p.at)}</td><td className="num">{p.score === null ? "—" : exact(p.score)}</td><td className="num">{exact(threshold)}</td><td>{state(p)}</td></tr>)}</tbody>
      </table></div>
    : <div id={id} className="ts-plot mt-plot">
        <div className="ts-y" aria-hidden>{axisTicks(max).reverse().map(v => <span key={v}>{n(v)}</span>)}</div>
        <div className="ts-area" role="img" tabIndex={0} aria-label={`${t.chart}: ${format(result.unusual.length ? t.some : t.none, { n: String(result.unusual.length) })}. ${t.threshold} ${n(threshold)}`}
          onPointerDown={pick} onPointerMove={pick} onPointerLeave={e => { if (e.pointerType !== "touch") setAt(null); }} onKeyDown={key} onBlur={() => setAt(null)}>
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden>
            {gaps.map(p => <rect key={p.at} className="mt-gap" x={x(p.at)} y="0" width={x(STEP)} height={H} />)}
            {axisTicks(H).map(v => <line key={v} className="ts-gridline" x1="0" x2={W} y1={v} y2={v} vectorEffect="non-scaling-stroke" />)}
            <line className="mt-limit" x1="0" x2={W} y1={y(threshold)} y2={y(threshold)} vectorEffect="non-scaling-stroke" />
            {scoreRuns(series).map(run => <path key={run[0]!.at} className="ts-line" data-single={run.length === 1 || undefined} vectorEffect="non-scaling-stroke"
              d={run.length === 1 ? `M${x(run[0]!.at)},${y(run[0]!.score)}h0` : run.map((p, i) => `${i ? "L" : "M"}${x(p.at)},${y(p.score)}`).join("")} />)}
            {laidFrom !== null && <line className="ts-start" x1={x(laidFrom)} x2={x(laidFrom)} y1="0" y2={H} vectorEffect="non-scaling-stroke" />}
            {active && <line className="ts-cursor" x1={x(active.at)} x2={x(active.at)} y1="0" y2={H} vectorEffect="non-scaling-stroke" />}
          </svg>
          <span className="mt-limit-label" data-below={lateOver || undefined} style={{ top: `${100 - threshold / max * 100}%` }}>{t.threshold} {n(threshold)}</span>
          {laidFrom !== null && <span className="ts-start-label mt-laid" style={{ right: `${100 - laidFrom / seconds * 100}%` }}>{t.laid}</span>}
          {active && active.score !== null && <span className="ts-dot" style={{ left: left(active.at), top: `${100 - Math.min(active.score, max) / max * 100}%` }} aria-hidden />}
          {active && <span className="ts-tip" role="status" style={active.at > seconds / 2 ? { right: `${100 - active.at / seconds * 100}%` } : { left: left(active.at) }}>
            <b>{active.score === null ? t.noScore : `${t.score} ${exact(active.score)}`}</b><span>{at_(active.at)} · {state(active)}</span></span>}
        </div>
        <span className="mt-lane-name" aria-hidden>{t.laneModel}</span>
        <div className="mt-lane" data-lane="model" role="img" aria-label={`${t.laneModel}: ${result.unusual.map(p => `${time(p.from)}–${time(p.to)}`).join(", ") || t.none}`}>
          {result.unusual.map(p => <i key={p.from} title={format(t.modelMark, { from: time(p.from), to: time(p.to) })} style={{ left: left(p.from), width: left(p.to - p.from) }} />)}</div>
        <span className="mt-lane-name" aria-hidden>{t.laneRules}</span>
        <div className="mt-lane" data-lane="rules" role="img" aria-label={`${t.laneRules}: ${result.rules.periods.map(p => `${liveDetectorName(p.detector, locale) ?? ""} ${time(p.from)}`).join(", ") || t.ruleNone}`}>
          {result.rules.periods.map(p => <i key={`${p.detector}${p.from}`} title={format(t.ruleMark, { name: liveDetectorName(p.detector, locale) ?? "", at: time(p.from) })} style={{ left: left(p.from), width: left(p.to - p.from) }} />)}</div>
        <div className="ts-x" aria-hidden>{minutes.map((s, i) => <span key={s} data-minor={i % 3 !== 0 || undefined} data-last={s === seconds || undefined} style={{ left: left(s) }}>{time(s)}</span>)}</div>
      </div>}
    {!table && gaps.length > 0 && <p className="ts-note">{format(t.gaps, { n: String(gaps.length) })}</p>}
    {!table && quiet > 0 && <p className="ts-note" data-testid="trial-quiet">{format(t.quiet, { n: String(quiet) })}</p>}
    {!table && cut && <p className="ts-note" data-testid="trial-cut">{format(t.cut, { n: String(CUT) })}</p>}
  </div>;
}
