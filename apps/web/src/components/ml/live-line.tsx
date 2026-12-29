"use client";

import { useState } from "react";

import { Fold } from "@/components/ui/fold";
import { analysisTexts } from "@/i18n/ai-analysis";
import type { Locale } from "@/i18n/config";
import { trialTexts } from "@/i18n/model-trials";
import { shadowText } from "@/i18n/shadow";
import { format } from "@/lib/format";
import type { TrialFamily } from "@/lib/model-trials";
import type { Shadow, ShadowLine } from "@/lib/shadow";
import { Reasons } from "./reasons";
import { TrialChart } from "./trial-chart";

const SHOWN = 4;   // marked parts listed beside the chart; the chart has all of them

/** The name of a model for people. An unknown one is just "Model", never its id. */
export function modelName(families: { id: string | null; family?: string | null }[], id: string, locale: Locale) {
  const family = families.find(e => e.id === id)?.family, known = trialTexts[locale].models;
  return family && Object.hasOwn(known, family) ? known[family as TrialFamily][0] : shadowText(locale).model;
}

/** The live score of one model over time: what it said about the last minute, what was different, and the rules beside it.
 * Everything here comes from the server's own line; without a line nothing is drawn. */
export function LiveLine({ data, locale }: { data: Shadow; locale: Locale }) {
  const a = analysisTexts[locale], t = trialTexts[locale], s = shadowText(locale), run = data.run;
  const [chosen, setChosen] = useState<string | null>(null);
  const lines = (run?.series ?? []).filter(l => l.points.length > 0);
  if (!run || !lines.length) return null;
  const key = (l: ShadowLine) => `${l.device}·${l.id}`;
  const line = lines.find(l => key(l) === chosen) ?? lines[0]!;
  const name = (l: ShadowLine) => modelName(run.evaluators, l.id, locale);
  const devices = new Set(lines.map(l => l.device)).size;
  const last = line.points.at(-1)!, from = Date.parse(line.from), seconds = Math.max(10, (Date.parse(line.to) - from) / 1000);
  const state = last.score === null ? "none" : last.over ? "over" : "under";
  const time = (at: number) => new Date(from + at * 1000).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  const exact = (at: number) => new Date(from + at * 1000).toLocaleTimeString(locale);
  const n = (v: number, digits = 2) => v.toLocaleString(locale, { maximumFractionDigits: digits });
  const offset = (iso: string) => Math.min(seconds, Math.max(0, (Date.parse(iso) - from) / 1000));
  const window = run.latest.find(w => w.device === line.device && w.results.some(r => r.id === line.id));
  const told = window?.results.find(r => r.id === line.id)?.contributions ?? [];
  const now = state === "over", parts = (now ? line.unusual.slice(0, -1) : [...line.unusual]).reverse();   // the present part is told above
  const ended = data.state === "finished";
  const rules = run.rulePeriods ?? null, delay = run.timing.latencyMs.p50;
  const chart = {
    series: line.points, seconds, threshold: line.threshold ?? 0,
    unusual: line.unusual.map(u => ({ from: offset(u.from), to: offset(u.to) })),
    rules: { periods: (rules ?? []).filter(p => Date.parse(p.to) >= from && Date.parse(p.from) <= Date.parse(line.to)).map(p => ({ detector: p.detector, from: offset(p.from), to: offset(p.to) })) },
  };
  return <section className="mt-answer ai-live" data-testid="live-line" data-state={state} data-model={line.id}>
    {lines.length > 1 && <div className="cc-seg ai-choose" role="group" aria-label={a.choose}>{lines.map(l => <button key={key(l)} type="button" aria-pressed={l === line} onClick={() => setChosen(key(l))}>
      {devices > 1 ? format(a.option, { model: name(l), n: String(l.device) }) : name(l)}</button>)}</div>}
    <p className="ak-big" data-testid="live-headline">{a.headline[state]}</p>
    <p className="ak-note">{ended ? a.ended : a.notes[state]}{state === "none" && !ended && last.reason && ` ${s.reasons[last.reason] ?? s.other}`}</p>
    <dl className="ai-facts" data-testid="live-facts">{([
      [a.facts.model, name(line)], [a.facts.state, s.states[data.state]],
      [a.facts.score, last.score === null ? "—" : line.threshold === null ? n(last.score, 3) : format(a.scoreOf, { score: n(last.score, 3), limit: n(line.threshold, 3) })],
      [a.facts.range, `${time(0)}–${time(seconds)}`], [a.facts.last, window?.evaluatedAt ? new Date(window.evaluatedAt).toLocaleTimeString(locale) : exact(last.at + 10)],
      [a.facts.windows, format(a.ofAll, { n: n(line.scored, 0), all: n(line.windows, 0) })], [a.facts.delay, delay === null ? "—" : delay < 1000 ? format(a.ms, { n: n(delay, 0) }) : format(a.seconds, { n: n(delay / 1000, 1) })],
    ] as [string, string][]).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    {now && <section className="ai-told" data-testid="live-reasons"><h3 className="lns-h2">{a.lastMinute}</h3><Reasons items={told} locale={locale} /><p className="ak-fine">{a.effectNote}</p></section>}
    {line.threshold !== null && <TrialChart result={chart} laidFrom={null} t={t} locale={locale} time={time} exact={exact} />}
    <p className="ak-fine">{a.scoreNote}</p>
    <div className="mt-two">
      {parts.length > 0 && <section data-testid="live-parts"><h3 className="lns-h2">{now ? a.earlier : a.marks}</h3><ul className="mt-parts">{parts.slice(0, SHOWN).map(p => <li key={p.from}>
        <b>{time(offset(p.from))}–{time(offset(p.to))}</b><Reasons items={p.contributions} locale={locale} /></li>)}</ul>
        {parts.length > SHOWN && <p className="ak-fine">{format(a.more, { n: String(parts.length - SHOWN) })}</p>}</section>}
      <section data-testid="live-rules"><h3 className="lns-h2">{a.rules}</h3>{line.besideRules === null ? <p>{a.rulesUnknown}</p>
        : <dl className="mt-tally">{(["both", "onlyModel", "onlyRules"] as const).map(k => <div key={k}><dt>{t.together[k]}</dt><dd>{line.besideRules![k]}</dd></div>)}</dl>}
        <p className="ak-fine">{a.rulesNote}</p></section>
    </div>
    <Fold title={a.technical} testId="live-technical"><dl className="cc-runtime-grid">{([
      ...(run.resources?.cpuSeconds != null ? [[a.cpu, format(a.seconds, { n: n(run.resources.cpuSeconds, 1) })]] : []),
      ...(run.resources?.peakMemoryMiB != null ? [[a.memory, format(a.ofLimit, { n: n(run.resources.peakMemoryMiB, 0), all: n(run.resources.memoryLimitMiB, 0) })]] : []),
      ...(run.timing.evaluationMs.p50 !== null ? [[a.evaluation, format(a.ms, { n: n(run.timing.evaluationMs.p50, 1) })]] : []),
      [a.queue, format(a.ofAll, { n: n(run.queue.depth, 0), all: n(run.queue.capacity, 0) })],
    ] as [string, string][]).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></Fold>
  </section>;
}
