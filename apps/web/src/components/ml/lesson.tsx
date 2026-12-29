"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Fold } from "@/components/ui/fold";
import { Button, Notice } from "@/components/ui/primitives";
import { analysisTexts } from "@/i18n/ai-analysis";
import type { Locale } from "@/i18n/config";
import { liveDetectorName } from "@/i18n/detector-names";
import { lessonTexts, type LessonText } from "@/i18n/lesson";
import { trialTexts } from "@/i18n/model-trials";
import { apiFailureCode } from "@/lib/api";
import { codeText } from "@/lib/code-text";
import { format } from "@/lib/format";
import { axisSeconds, LESSON, lessonPoll, parseLessonStep, rulesInLastMinute, type Check, type Lesson as State, type LessonAddress, type LessonModel, type LessonRun } from "@/lib/lesson";
import { clock } from "@/lib/model-trials";
import { ModelRows, type Row } from "./model-rows";
import { amount } from "./reasons";

const follow = () => window.dispatchEvent(new Event("hashchange"));   // also when the address already ends with it
const Recorded = ({ t }: { t: LessonText }) => <a className="cc-link" href="#recorded" onClick={follow}>{t.tryIt}</a>;
const nameOf = (m: LessonModel, locale: Locale) => trialTexts[locale].models[m.family][0];

/** Whole seconds since the last answer, counted here, so that the time left moves between two answers. */
function useSince(readAt: number | null) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const every = setInterval(() => setNow(Date.now()), 1_000); return () => clearInterval(every); }, []);
  return readAt === null ? 0 : Math.max(0, Math.floor((now - readAt) / 1000));
}

function Band({ data, run, readAt, t, locale, onStop }: { data: State; run: LessonRun; readAt: number | null; t: LessonText; locale: Locale; onStop: () => Promise<boolean> }) {
  const since = useSince(readAt), [busy, setBusy] = useState(false), [failed, setFailed] = useState(false);
  const stop = async () => { setBusy(true); setFailed(false); setFailed(!(await onStop())); setBusy(false); };
  return <div className="ls-band" data-testid="lesson-band">
    <dl>{([
      ["source", t.source, codeText(t.sources, run.origin, t.otherSource)], ["left", t.left, clock(Math.max(0, data.secondsLeft! - since))], ["measured", t.measuredCount, run.counts.windows.toLocaleString(locale)],
      ["delay", t.delay, run.timing.delayMs.p50 === null ? "—" : format(analysisTexts[locale].seconds, { n: (run.timing.delayMs.p50 / 1000).toLocaleString(locale, { maximumFractionDigits: 1 }) })],
      ["updated", t.updated, run.lastWindow ? new Date(run.lastWindow).toLocaleTimeString(locale) : "—"],
    ] as const).map(([k, name, value]) => <div key={k} data-fact={k}><dt>{name}</dt><dd data-testid={`lesson-${k}`}>{value}</dd></div>)}</dl>
    <Button onClick={() => void stop()} disabled={busy} data-testid="lesson-stop">{t.stop}</Button>
    {failed && <p role="alert" className="text-danger">{t.stopFailed}</p>}
  </div>;
}

/** What the last minute amounts to, in one or two sentences. Each is said only when the numbers on the page carry it. */
export function lastMinute(a: LessonAddress, run: LessonRun, models: readonly LessonModel[], t: LessonText, locale: Locale): string[] {
  const current = a.lines.filter(l => l.phase === "current"), over = current.filter(l => l.points.at(-1)!.over).map(l => models.find(m => m.id === l.id)).filter(m => m !== undefined);
  const spoken = rulesInLastMinute(run, a), names = [...new Set((spoken ?? []).map(r => liveDetectorName(r.detector, locale) ?? trialTexts[locale].otherWay))].join(", ");
  const list = (asks: LessonModel["asks"]) => over.filter(m => m.asks === asks).map(m => nameOf(m, locale));
  const said = (["distance", "likeness"] as const).flatMap(k => (list(k).length ? [format(t.saw[k], { names: new Intl.ListFormat(locale).format(list(k)) })] : []));
  const rules = spoken === null ? t.rulesUnknown : !names ? t.rulesQuiet : format(over.length ? t.rulesSpoke : t.rulesOnly, { names });
  if (!a.lines.length) return [t.noModel, rules];
  return [...(over.length ? said : [current.length ? t.noneOver : t.noScore]), rules];
}

/** A table that scrolls by itself on a small screen, so that the page does not. */
const Table = ({ label, head, children, testId }: { label: string; head: string[]; children: ReactNode; testId: string }) =>
  <div className="ts-table ls-table" tabIndex={0} role="region" aria-label={label} data-testid={testId}><table className="lns-table"><thead><tr>{head.map((h, i) => <th key={h} scope="col" className={i ? "num" : undefined}>{h}</th>)}</tr></thead><tbody>{children}</tbody></table></div>;

/** Every measured value that the page may show, beside this demonstration's own usual. */
function Measured({ a, t, locale }: { a: LessonAddress; t: LessonText; locale: Locale }) {
  const names = analysisTexts[locale], said = (k: string, v: number | null | undefined) => v == null ? "—" : amount(k, v, locale), marked = new Set(a.changed?.map(c => c.name));
  return <><p>{a.changed === null ? t.changedWait : a.changed.length ? t.changedSome : t.changedNone}</p>
    <Table label={t.measured} head={t.measuredCols} testId="lesson-measured">{Object.entries(a.now).map(([k, v]) => <tr key={k} data-input={k} data-over={marked.has(k) || undefined}>
      <th scope="row">{codeText(names.inputNames, k, names.otherInput)}{marked.has(k) && <small>{t.differs}</small>}</th><td className="num">{said(k, v)}</td><td className="num">{said(k, a.usual[k])}</td></tr>)}</Table></>;
}

function Compare({ a, models, t, locale }: { a: LessonAddress; models: readonly LessonModel[]; t: LessonText; locale: Locale }) {
  const c = a.compared, n = (v: number) => v.toLocaleString(locale), name = (id: string) => { const m = models.find(x => x.id === id); return m ? nameOf(m, locale) : trialTexts[locale].model; };
  if (!c.models.length) return null;
  return <div data-testid="lesson-compare"><Fold title={t.compare} testId="lesson-compare-fold" open={c.together > 0}><div className="ls-compare">
    <div className="mt-two"><section><h4>{t.compareModels}</h4>
      <Table label={t.compareModels} head={t.modelCols} testId="compare-models">{c.models.map(m => <tr key={m.id} data-model={m.id}><th scope="row">{name(m.id)}</th><td className="num">{n(m.scored)}</td><td className="num">{n(m.over)}</td><td className="num">{n(m.alone)}</td><td className="num">{m.besideRules === null ? "—" : n(m.besideRules)}</td></tr>)}</Table>
      <p data-testid="compare-together">{c.together ? format(t.together, { all: n(c.together), none: n(c.noneOver), over: n(c.allOver), mixed: n(c.together - c.allOver - c.noneOver) }) : t.togetherNone}</p></section>
    <section><h4>{t.compareRules}</h4>
      {c.rules === null ? <p>{t.rulesUnknown}</p> : <><Table label={t.compareRules} head={[...t.ruleCols, ...c.models.map(m => name(m.id))]} testId="compare-rules">{c.rules.map(r => <tr key={r.detector} data-rule={r.detector}><th scope="row">{liveDetectorName(r.detector, locale) ?? trialTexts[locale].otherWay}</th><td className="num">{n(r.alerts)}</td>
        {r.models.map(m => <td key={m.id} className="num">{!r.alerts ? "—" : !m.judged ? t.notJudged : `${n(m.over)} / ${n(m.judged)}`}</td>)}</tr>)}</Table><p className="ak-fine">{t.ruleReading}</p></>}</section></div>
    <p className="ak-fine">{t.compareNote}</p></div></Fold></div>;
}

/** The short check a person goes through on a real network. What was not measured is never shown as good. */
function Checks({ checks, models, open, t, locale }: { checks: readonly Check[]; models: readonly LessonModel[]; open?: boolean; t: LessonText; locale: Locale }) {
  const n = (v: number, digits = 0) => v.toLocaleString(locale, { maximumFractionDigits: digits }), names = analysisTexts[locale];
  const label = (c: Check) => { const m = models.find(x => x.id === c.model); return format(codeText(t.checks, c.id, t.otherCheck), { model: m ? nameOf(m, locale) : trialTexts[locale].model }); };
  const value = ({ id, state, value: v, limit }: Check) => {
    if (id === "source") return state === "ok" ? t.yes : t.no;
    if (v === null) return "—";
    if (id === "scores" && limit !== null) return `${n(v)} / ${n(limit)}`;
    const said = (x: number) => id === "delay" ? format(names.seconds, { n: n(x / 1000, 1) }) : id === "memory" ? `${n(x)} MB` : id === "cpu" ? format(t.cores, { n: n(x, 3) }) : n(x);
    return limit === null ? said(v) : format(t.ofLimit, { value: said(v), limit: said(limit) });
  };
  return <Fold title={t.check} aside={format(t.checkDone, { n: n(checks.filter(c => c.state === "ok").length), all: n(checks.length) })} testId="lesson-check" {...(open ? { open } : {})}>
    <Table label={t.check} head={t.checkCols} testId="check-table">{checks.map(c => <tr key={`${c.id}${c.model ?? ""}`} data-check={c.model ?? c.id} data-state={c.state}><th scope="row">{label(c)}</th><td className="num">{value(c)}</td><td className="num ls-check">{t.checkStates[c.state]}</td></tr>)}</Table>
    <p className="ak-fine">{t.checkNote}</p></Fold>;
}

function Running({ data, run, late, t, locale }: { data: State; run: LessonRun; late: string | null; t: LessonText; locale: Locale }) {
  const [chosen, setChosen] = useState<number | null>(null);
  const a = run.addresses.find(x => x.n === chosen) ?? run.addresses[0], names = analysisTexts[locale];
  const n = (v: number, digits = 0) => v.toLocaleString(locale, { maximumFractionDigits: digits }), from = Date.parse(run.from);
  const time = (s: number) => new Date(from + s * 1000).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" }), exact = (s: number) => new Date(from + s * 1000).toLocaleTimeString(locale);
  const seconds = axisSeconds((Date.parse(run.now) - from) / 1000), offset = (iso: string) => Math.min(seconds, Math.max(0, (Date.parse(iso) - from) / 1000));
  const rows = data.models.map((m): Row => {
    const line = a?.lines.find(l => l.id === m.id), off = m.reason ?? run.refused[m.id] ?? null, base = { id: m.id, name: nameOf(m, locale), points: line?.points ?? [], threshold: line?.threshold ?? null, ...(line ? { facts: format(t.rowFacts, { n: n(line.scored), all: n(line.windows) }) } : {}) };
    if (off !== null) return { ...base, state: t.unavailable, tone: "quiet", instead: <p data-code={off}>{codeText(t.why, off, t.otherWhy)} <Recorded t={t} /></p> };
    const phase = late ? "late" : line?.phase ?? "waiting", over = line?.points.at(-1)?.over;
    return { ...base, state: phase !== "current" ? t.phases[phase] : over ? t.over : t.under, ...(phase !== "current" ? { tone: "quiet" as const } : over ? { tone: "over" as const } : {}), about: codeText(t.home, m.home, "") };
  });
  const traffic: Row = { id: "traffic", name: t.traffic, state: t.trafficState, tone: "quiet", threshold: null, points: (a?.traffic ?? []).map(p => ({ at: p.at, score: p.rate, reason: p.rate === null ? "unknown" : null, over: false })) };
  if (rows.every(r => r.instead)) rows.unshift(traffic); else rows.push(traffic);   // what is measured comes before what cannot be shown
  const { counts, timing, queue, resources } = run;
  const pair = (s: { p50: number | null; p95: number | null }, unit: "ms" | "seconds") => format(names[unit], { n: [s.p50, s.p95].map(v => v === null ? "—" : unit === "ms" ? n(v, 1) : n(v / 1000, 1)).join(" / ") });
  return <>
    {late ? null : !a ? <p className="ak-note" role="status" data-testid="lesson-warming">{t.starting}</p> : <section className="ls-now" data-testid="lesson-now"><h3 className="lns-h2">{t.now}</h3>{lastMinute(a, run, data.models, t, locale).map(s => <p key={s}>{s}</p>)}</section>}
    {run.addresses.length > 1 && <div className="cc-seg ai-choose" role="group" aria-label={t.address}>{run.addresses.map(x => <button key={x.n} type="button" aria-pressed={x === a} onClick={() => setChosen(x.n)}>{format(t.addressOf, { n: String(x.n), v: String(x.version) })}</button>)}</div>}
    <ModelRows rows={rows} rules={run.rules && run.rules.map(r => ({ detector: r.detector, from: offset(r.from), to: offset(r.to) }))} seconds={seconds} locale={locale} time={time} exact={exact} label={t.chart} />
    <div className="mt-two">
      <section data-testid="lesson-rules"><h3 className="lns-h2">{t.rules}</h3>
        {run.rules === null ? <p>{t.rulesUnknown}</p> : !run.rules.length ? <p>{t.rulesNone}</p>
          : <ul className="mt-parts">{[...run.rules].reverse().slice(0, 8).map(r => <li key={`${r.detector}${r.from}`}><b>{new Date(r.from).toLocaleTimeString(locale)}</b><span>{liveDetectorName(r.detector, locale) ?? trialTexts[locale].otherWay}</span></li>)}</ul>}
        <p className="ak-fine">{t.rulesNote}</p></section>
      <section data-testid="lesson-changed"><h3 className="lns-h2">{t.measured}</h3>
        {a ? <Measured a={a} t={t} locale={locale} /> : <p>{t.changedWait}</p>}
        <p className="ak-fine">{t.changedNote}</p></section>
    </div>
    {a && <Compare a={a} models={data.models} t={t} locale={locale} />}
    {data.models.some(m => m.reason === null) && <Checks checks={run.checks} models={data.models} t={t} locale={locale} />}
    <Fold title={t.detail} testId="lesson-detail"><dl className="cc-runtime-grid">{([
      ["windows", n(counts.windows)], ["packets", n(counts.packets)], ["delay", pair(timing.delayMs, "seconds")], ["each", pair(timing.evaluationMs, "ms")], ["skipped", n(counts.windowsSkipped)], ["quiet", n(counts.windowsQuiet)],
      ["lost", n(counts.observationsLost)], ["driver", counts.packetsLostByDriver === null ? t.unknown : n(counts.packetsLostByDriver)], ["queue", `${n(queue.depth)} / ${n(queue.high)}`],
      ...(resources?.peakMemoryMiB != null ? [["memory", `${n(resources.peakMemoryMiB)} MB`]] : []), ...(resources?.cpuSeconds != null ? [["cpu", format(names.seconds, { n: n(resources.cpuSeconds, 1) })]] : []),
    ] as [keyof LessonText["facts"], string][]).map(([k, v]) => <div key={k} data-fact={k}><dt>{t.facts[k]}</dt><dd>{v}</dd></div>)}</dl>
      <About data={data} t={t} locale={locale} /><p className="ak-fine">{t.driverNote} {t.limits}</p></Fold>
  </>;
}

function About({ data, t, locale }: { data: State; t: LessonText; locale: Locale }) {
  return <><ul className="mt-parts ls-about">{data.models.map(m => <li key={m.id}><b>{nameOf(m, locale)}</b><span>{codeText(t.home, m.home, "")} {t.asks[m.asks]}</span></li>)}</ul><p className="ak-fine">{t.threshold}</p></>;
}

function Last({ data, t, locale }: { data: State; t: LessonText; locale: Locale }) {
  const { last, endedBy } = data;
  if (!endedBy) return null;
  const n = (v: number) => v.toLocaleString(locale);
  return <section className="ls-last" data-testid="lesson-last" data-code={endedBy}><h3 className="lns-h2">{t.lastTitle}</h3>
    <p role="status">{codeText(t.ended, endedBy, t.otherEnd)}{last && ` ${format(t.lastSum, { minutes: n(last.minutes), windows: n(last.windows) })}`}</p>
    {last && (last.models.length ? <><ul className="mt-parts">{last.models.map(m => { const known = data.models.find(x => x.id === m.id); return <li key={m.id} data-model={m.id} data-enough={m.enough}><b>{known ? nameOf(known, locale) : trialTexts[locale].model}</b>
      <span>{m.refused ? codeText(t.why, m.refused, t.otherWhy) : `${format(t.lastModel, { n: n(m.scored) })} · ${m.enough ? t.enough : t.notEnough}`}</span></li>; })}</ul>
      <p className="ak-fine">{format(t.least, { n: n(last.enough) })}</p>
      <Checks checks={last.checks} models={data.models} open t={t} locale={locale} /></> : <p>{t.lastNone}</p>)}</section>;
}

function Closed({ data, t, locale, onStart }: { data: State; t: LessonText; locale: Locale; onStart: (minutes: number) => Promise<string | null> }) {
  const [minutes, setMinutes] = useState(data.minutes[0] ?? 15), [agreed, setAgreed] = useState(false), [busy, setBusy] = useState(false), [error, setError] = useState<string | null>(null);
  const usable = data.models.some(m => m.reason === null), ends = data.models.find(m => m.reason === null && m.notAfter)?.notAfter, may = data.mayStart === "yes";
  const start = async () => { setBusy(true); setError(null); setError(await onStart(minutes)); setBusy(false); };
  return <>
    <p className="ak-note">{t.what}</p>
    <Last data={data} t={t} locale={locale} />
    <section data-testid="lesson-models"><h3 className="lns-h2">{t.models}</h3><ul className="mt-parts ls-models">{data.models.map(m => <li key={m.id} data-model={m.id} data-reason={m.reason ?? ""}>
      <div><b>{nameOf(m, locale)}</b><span className="ls-state">{m.reason ? t.unavailable : t.ready}</span></div>
      <p>{m.reason ? <>{codeText(t.why, m.reason, t.otherWhy)} <Recorded t={t} /></> : `${codeText(t.home, m.home, "")} ${t.asks[m.asks]}`}</p></li>)}</ul>
      {ends && <p className="ak-fine" data-testid="lesson-until">{format(t.until, { date: new Date(ends).toLocaleString(locale, { dateStyle: "long", timeStyle: "short" }) })}</p>}</section>
    <section className="ls-open" data-testid="lesson-open">
      <fieldset><legend>{t.duration}</legend><div className="cc-seg">{data.minutes.map(m => <button key={m} type="button" aria-pressed={m === minutes} disabled={busy} onClick={() => setMinutes(m)}>{format(t.minutes, { n: String(m) })}</button>)}</div></fieldset>
      {!usable && <p data-testid="lesson-traffic-only">{t.trafficOnly}</p>}
      <label><input type="checkbox" checked={agreed} disabled={busy} onChange={e => setAgreed(e.target.checked)} data-testid="lesson-agree" /><span>{t.agree}</span></label>
      {!may && <p data-testid="lesson-may" data-code={data.mayStart ?? ""}>{codeText(t.may, data.mayStart, t.otherMay)} {data.mayStart === "other_analysis_open" ? <a className="cc-link" href="#shadow" onClick={follow}>{t.toOther}</a>
        : data.mayStart !== "model_expired" && <Link className="cc-link" href="/live">{t.toMonitoring}</Link>}</p>}
      <Button variant="primary" onClick={() => void start()} disabled={busy || !agreed || !may} data-testid="lesson-start">{usable ? t.open : t.openTraffic}</Button>
      {error && <Notice tone="danger" testId="lesson-error" code={error}>{codeText({ ...t.may, ...t.errors }, error, t.otherError)}</Notice>}
      <p className="ak-fine">{t.notStarted}</p>
    </section>
    <Fold title={t.detail} testId="lesson-detail"><About data={data} t={t} locale={locale} /><p className="ak-fine">{t.limits}</p></Fold>
  </>;
}

/** MASTER-15: the live traffic of this computer beside what the permitted general models say about it, for a short time that an
 * administrator at the computer opens. The rules stay the only source of alerts, and nothing here opens itself again. */
export function Lesson({ locale }: { locale: Locale }) {
  const { request } = useSession(), t = lessonTexts[locale];
  const { data, failed, stale, readAt } = lessonPoll.usePoll(request);
  const send = async (path: "start" | "stop", body: object) => {
    const answer = await request(`${LESSON}/${path}`, { method: "POST", parse: parseLessonStep, body });
    lessonPoll.refresh();
    return answer.ok ? null : apiFailureCode(answer.failure);
  };
  const lost = data && (failed || stale) ? new Date(readAt!).toLocaleTimeString(locale) : null, run = data?.run ?? null;
  return <div className="ls" data-testid="lesson" data-state={data?.state ?? (failed ? "unreadable" : "loading")}>
    <div className="ls-top" data-open={run !== null || undefined}><h2 data-testid="lesson-header">{t.header}</h2>
      {data && run && <Band data={data} run={run} readAt={readAt} t={t} locale={locale} onStop={async () => (await send("stop", {})) === null} />}</div>
    {lost && <Notice tone="warning" testId="lesson-lost">{format(t.lost, { time: lost })}</Notice>}
    {!data ? failed ? <div className="space-y-3"><Notice tone="warning" testId="lesson-unreadable">{t.unreadable}</Notice><Button onClick={lessonPoll.refresh}>{t.reload}</Button></div> : <p className="ak-note" role="status">{t.loading}</p>
      : run ? <Running data={data} run={run} late={lost} t={t} locale={locale} />
        : data.state === "elsewhere" ? <p className="ak-note" data-testid="lesson-elsewhere">{t.elsewhere}</p>
          : <Closed data={data} t={t} locale={locale} onStart={minutes => send("start", { minutes, acknowledged: true })} />}
  </div>;
}
