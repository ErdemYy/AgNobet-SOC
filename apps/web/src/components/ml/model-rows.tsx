"use client";

import { useId, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";

import { liveDetectorName } from "@/i18n/detector-names";
import type { Locale } from "@/i18n/config";
import { rowTexts } from "@/i18n/lesson";
import { trialTexts } from "@/i18n/model-trials";
import { codeText } from "@/lib/code-text";
import { format } from "@/lib/format";
import { axisTop, clock, scoreRuns, WINDOW, type TrialPoint } from "@/lib/model-trials";
import { smoothPath } from "@/lib/smooth-path";

const W = 1000, H = 100, CUT = 5;

/** One line of the picture: a model with its own scale and threshold, or a plain measurement without a threshold. */
export interface Row {
  id: string; name: string; about?: string; state: string; tone?: "over" | "quiet"; /** Small facts below the score, such as how much was measured. */ facts?: string; points: TrialPoint[]; threshold: number | null;
  /** What stands in place of the number and the line, for a model that does not run. */ instead?: ReactNode;
}

/** Several lines under one time axis. The scales are never shared: a number of one model says nothing about another's. A line
 * is not drawn across a missing measurement, and what has not been measured yet is empty. */
export function ModelRows({ rows, rules, seconds, laidFrom = null, locale, time = clock, exact = time, label }: {
  rows: Row[]; rules: { detector: string; from: number; to: number }[] | null; seconds: number; laidFrom?: number | null; locale: Locale; label: string;
  time?: (s: number) => string; exact?: (s: number) => string;
}) {
  const t = rowTexts[locale], trial = trialTexts[locale], id = useId();
  const [table, setTable] = useState(false), [at, setAt] = useState<number | null>(null);
  const x = (s: number) => (s / seconds * W).toFixed(1), left = (s: number) => `${s / seconds * 100}%`;
  const n = (v: number) => v.toLocaleString(locale, { maximumSignificantDigits: 4 });
  const drawn = rows.filter(r => !r.instead);
  const times = [...new Set(drawn.flatMap(r => r.points.map(p => p.at)))].sort((a, b) => a - b), end = times.at(-1);
  const active = at === null ? undefined : times.find(s => s <= at && at < s + WINDOW);
  const why = (p: TrialPoint) => codeText({ ...trial.missingReasons, ...t.reasons }, p.reason, trial.otherMissing);
  const said = (r: Row, s: number) => { const p = r.points.find(q => q.at === s); return !p ? t.nothing : p.score === null ? trial.noScore : n(p.score); };
  const every = [60, 120, 300, 600, 900, 1800].find(s => seconds / s <= 6) ?? 3600;
  const marks = Array.from({ length: Math.floor(seconds / every) + 1 }, (_, i) => i * every);
  const readout = active === undefined ? null : `${exact(active)} · ${drawn.map(r => `${r.name} ${said(r, active)}`).join(" · ")}`;

  function pick(e: PointerEvent<HTMLDivElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    if (box.width) setAt(Math.min(seconds - 1, Math.max(0, (e.clientX - box.left) / box.width * seconds)));
  }
  function key(e: KeyboardEvent) {
    if (e.key === "Escape") return setAt(null);
    const i = active === undefined ? times.length : times.indexOf(active);
    const to = e.key === "ArrowLeft" ? i - 1 : e.key === "ArrowRight" ? i + 1 : e.key === "Home" ? 0 : e.key === "End" ? times.length - 1 : null;
    if (to === null || !times.length) return;
    e.preventDefault();
    setAt(times[Math.min(times.length - 1, Math.max(0, to))]!);
  }
  const cursor = active !== undefined && <line className="ts-cursor" x1={x(active)} x2={x(active)} y1="0" y2={H} vectorEffect="non-scaling-stroke" />;

  return <div className="mr" data-testid="model-rows">
    <div className="ts-head"><h3 className="lns-h2">{label}</h3>
      {times.length > 0 && <button type="button" className="ts-toggle" onClick={() => setTable(v => !v)} aria-pressed={table} aria-controls={id} data-testid="rows-table">{table ? trial.chartView : trial.table}</button>}</div>
    <p className="mr-read" data-testid="rows-read" data-empty={readout === null || undefined}>{readout ?? t.hint}</p>
    <div id={id}>{table
      ? <div className="ts-table mr-table" tabIndex={0} role="region" aria-label={label}><table className="lns-table">
        <thead><tr><th scope="col">{t.time}</th>{drawn.map(r => <th key={r.id} scope="col" className="num">{r.name}{r.threshold !== null && <small> {trial.threshold.toLocaleLowerCase(locale)} {n(r.threshold)}</small>}</th>)}</tr></thead>
        <tbody>{[...times].reverse().map(s => <tr key={s}><td>{exact(s)}</td>{drawn.map(r => { const p = r.points.find(q => q.at === s); return <td key={r.id} className="num" data-over={p?.over || undefined}>
          {!p ? "—" : p.score === null ? <span className="mr-why">{why(p)}</span> : <>{n(p.score)}{p.over && <span className="sr-only"> {trial.over}</span>}</>}</td>; })}</tr>)}</tbody></table></div>
      : <div className="mr-rows">{rows.map(r => {
        const highest = Math.max(r.threshold ?? 0, ...r.points.map(p => p.score ?? 0)), cut = r.threshold !== null && r.threshold > 0 && highest > CUT * r.threshold;
        const max = axisTop(cut ? CUT * r.threshold! : highest), y = (v: number) => (H * (1 - Math.min(v, max) / max)).toFixed(1);
        const last = r.points.at(-1);
        const line = (run: typeof r.points) => run.length === 1 ? `M${x(run[0]!.at)},${y(run[0]!.score ?? 0)}h0` : smoothPath(run.map(p => [+x(p.at), +y(p.score ?? 0)] as const));
        return <section key={r.id} className="mr-row" data-testid={`row-${r.id}`} data-tone={r.tone} data-points={r.points.length} data-scored={r.points.filter(p => p.score !== null).length} aria-label={r.name}>
          <div className="mr-name"><h4>{r.name}</h4><p className="mr-state" data-testid={`row-state-${r.id}`}>{r.state}</p>
            {!r.instead && <p className="mr-score"><b data-testid={`row-score-${r.id}`} data-score={last?.score ?? ""}>{last?.score == null ? "—" : n(last.score)}</b>{r.threshold !== null && <span>{trial.threshold} {n(r.threshold)}</span>}</p>}
            {r.threshold !== null && !r.instead && <div className="mr-scale" aria-hidden><i style={{ width: `${last?.score == null ? 0 : Math.min(100, last.score / max * 100)}%` }} /><b style={{ left: `${r.threshold / max * 100}%` }} /></div>}
            {r.facts && !r.instead && <p className="mr-facts">{r.facts}</p>}
            {r.about && <p className="mr-about">{r.about}</p>}</div>
          {r.instead ? <div className="mr-instead">{r.instead}</div>
            : <div className="mr-area ts-area" role="img" aria-label={`${r.name}: ${r.state}${last?.score == null ? "" : `, ${n(last.score)}`}${r.threshold === null ? "" : `, ${trial.threshold} ${n(r.threshold)}`}`}
              onPointerDown={pick} onPointerMove={pick} onPointerLeave={e => { if (e.pointerType !== "touch") setAt(null); }}>
              <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden>
                {r.points.filter(p => p.score === null).map(p => <rect key={p.at} className="mt-gap" x={x(p.at)} y="0" width={x(WINDOW)} height={H} />)}
                <line className="ts-gridline" x1="0" x2={W} y1={H} y2={H} vectorEffect="non-scaling-stroke" /><line className="ts-gridline" x1="0" x2={W} y1="0" y2="0" vectorEffect="non-scaling-stroke" />
                {r.threshold !== null && <line className="mt-limit" x1="0" x2={W} y1={y(r.threshold)} y2={y(r.threshold)} vectorEffect="non-scaling-stroke" />}
                {laidFrom !== null && <line className="ts-start" x1={x(laidFrom)} x2={x(laidFrom)} y1="0" y2={H} vectorEffect="non-scaling-stroke" />}
                {scoreRuns(r.points).map(run => <g key={run[0]!.at}>{run.length > 1 && <path className="ts-fill" d={`${line(run)}L${x(run.at(-1)!.at)},${H}L${x(run[0]!.at)},${H}Z`} />}
                  <path className="ts-line" data-single={run.length === 1 || undefined} vectorEffect="non-scaling-stroke" d={line(run)} /></g>)}
                {cursor}</svg>
              <span className="mr-max" aria-hidden>{n(max)}{cut && "+"}</span></div>}
        </section>; })}
        <div className="mr-row mr-lane"><span className="mr-name">{trial.laneRules}</span>
          {rules === null ? <span className="mr-instead">{t.rulesUnknown}</span> : <div className="mt-lane" data-lane="rules" data-testid="rows-rules" data-count={rules.length} role="img" aria-label={`${trial.laneRules}: ${rules.map(p => `${liveDetectorName(p.detector, locale) ?? trial.otherWay} ${time(p.from)}`).join(", ") || trial.ruleNone}`}>
            {rules.map(p => <i key={`${p.detector}${p.from}`} title={format(trial.ruleMark, { name: liveDetectorName(p.detector, locale) ?? trial.otherWay, at: time(p.from) })} style={{ left: left(p.from), width: left(Math.max(0, Math.min(p.to, seconds) - p.from)) }} />)}</div>}</div>
        <div className="mr-row mr-axis"><span className="mr-name" aria-hidden />
          <div className="mr-x" role="slider" tabIndex={0} aria-label={t.pick} aria-valuemin={0} aria-valuemax={end ?? 0} aria-valuenow={active ?? end ?? 0} aria-valuetext={readout ?? t.noneYet} onKeyDown={key} onBlur={() => setAt(null)} onPointerDown={pick} data-testid="rows-axis">
            {marks.map(s => <span key={s} data-last={s === seconds || undefined} style={{ left: left(s) }}>{time(s)}</span>)}</div></div>
      </div>}</div>
    <p className="ak-fine">{drawn.some(r => r.threshold !== null) ? t.reading : t.readingPlain}{laidFrom !== null && ` ${t.laid}`}</p>
  </div>;
}
