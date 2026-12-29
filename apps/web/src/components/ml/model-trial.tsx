"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { classify, useApi } from "@/components/command-center/use-api";
import { Fold } from "@/components/ui/fold";
import { Button, Notice } from "@/components/ui/primitives";
import { liveDetectorName } from "@/i18n/detector-names";
import type { Locale } from "@/i18n/config";
import { trialTexts, type TrialText } from "@/i18n/model-trials";
import { apiFailureCode, isUnauthorized } from "@/lib/api";
import { codeText } from "@/lib/code-text";
import { format } from "@/lib/format";
import { clock, parseStarted, parseStopping, parseTrials, TRIALS, type Trial, type TrialModel, type TrialPeriod, type TrialRecording, type TrialResult, type Trials } from "@/lib/model-trials";
import { useTabletDevice } from "@/lib/tablet-device";
import { Reasons } from "./reasons";
import { TrialChart } from "./trial-chart";

export const TRIAL_POLL_MS = 700;
const LOST_IN_A_ROW = 5;   // so many answers may be lost while a trial runs before the page says that it cannot read
const pause = () => new Promise(r => setTimeout(r, TRIAL_POLL_MS));
const malware = (name: string) => name.split("_").map(w => w === "and" ? w : w[0]!.toUpperCase() + w.slice(1)).join(" ");
export const recordingName = (t: TrialText, id: string) => (Object.hasOwn(t.recordings, id) ? t.recordings[id]![0] : t.otherRecording);

/** One reader of the trials for the page. Reading starts nothing. */
export function useTrials() {
  const { request } = useSession();
  const [revision, setRevision] = useState(0);
  const following = useRef(false);
  const result = useApi<Trials>(useCallback(async (signal: AbortSignal) => {
    const ask = () => request(TRIALS, { parse: parseTrials, signal });
    let answer = await ask();
    for (let left = LOST_IN_A_ROW; left > 0 && following.current && !answer.ok && classify(answer.failure) === "error" && !isUnauthorized(answer.failure); left--) {
      await pause();
      if (signal.aborted) break;
      answer = await ask();
    }
    return answer;
  }, [request]), revision);
  const data = result.status === "ready" ? result.data : null;
  const follow = Boolean(data?.trial?.state === "running" || data?.busy);
  useEffect(() => { following.current = follow; }, [follow]);
  // The next question waits for the answer to the last one; asking again would throw a slow answer away.
  const answered = result.status === "ready" && !result.refreshing;
  useEffect(() => {
    if (!follow || !answered) return;
    const timer = setTimeout(() => setRevision(v => v + 1), TRIAL_POLL_MS);
    return () => clearTimeout(timer);
  }, [follow, answered]);
  return { data, status: result.status, reload: useCallback(() => setRevision(v => v + 1), []) };
}
export type TrialSource = ReturnType<typeof useTrials>;

export function Choice({ legend, name, items, value, onChange, disabled }: {
  legend: string; name: string; items: { id: string; title: string; note: string; aside?: string }[]; value: string; onChange: (id: string) => void; disabled: boolean;
}) {
  return <fieldset className="mt-choice" disabled={disabled}><legend>{legend}</legend>{items.map(i => <label key={i.id} data-testid={`${name}-${i.id}`}>
    <input type="radio" name={name} value={i.id} checked={value === i.id} onChange={() => onChange(i.id)} />
    <span><b>{i.title}</b><small>{i.note}</small></span>{i.aside && <em>{i.aside}</em>}</label>)}</fieldset>;
}

/** What is in the recording, and whether the model has seen that malware before. */
export function aboutRecording(recording: TrialRecording, model: TrialModel | undefined, t: TrialText, found?: number) {
  if (recording.malware === null) return found === 0 ? t.cleanNone : t.clean;
  const known = model?.learned === "labelled" ? ` ${model.trainedOn.includes(recording.malware) ? t.seen : t.unseen}` : "";
  return `${format(t.mixed, { name: malware(recording.malware), at: clock(recording.laidFrom ?? 0) })}${known}`;
}

function Part({ p, t, locale }: { p: TrialPeriod; t: TrialText; locale: Locale }) {
  return <li><b>{format(t.from, { from: clock(p.from), to: clock(p.to) })}</b><Reasons items={p.contributions} locale={locale} /></li>;
}

export function TrialAnswer({ result, model, recording, t, locale }: { result: TrialResult; model: TrialModel; recording: TrialRecording; t: TrialText; locale: Locale }) {
  const found = result.unusual.length, c = result.comparison, { timing, rules } = result;
  const n = (v: number, digits = 0) => v.toLocaleString(locale, { maximumFractionDigits: digits });
  const each = [timing.scoreMs.p50, timing.scoreMs.p95].map(v => v === null ? "—" : n(v, 2)).join(" / ");
  const about = aboutRecording(recording, model, t, found);
  return <section className="mt-answer" data-testid="trial-result" data-model={result.model} data-recording={result.recording} data-found={found}>
    <p className="ak-big" role="status">{format(found ? t.some : t.none, { n: String(found) })}</p>
    <p className="ak-note">{format(t.about, { model: t.models[model.family][0], recording: recordingName(t, recording.id), minutes: n(result.seconds / 60) })}</p>
    <p className="ak-note" data-testid="trial-about">{about}</p>
    <TrialChart result={result} laidFrom={recording.laidFrom} t={t} locale={locale} />
    <div className="mt-two">
      {found > 0 && <section data-testid="trial-parts"><h3 className="lns-h2">{t.found}</h3><ul className="mt-parts">{result.unusual.map(p => <Part key={p.from} p={p} t={t} locale={locale} />)}</ul>
        <p className="ak-fine">{t.notAttack}</p></section>}
      <section data-testid="trial-rules"><h3 className="lns-h2">{t.ruleTitle}</h3>
        {rules.periods.length ? <ul className="mt-parts">{rules.periods.map(p => <li key={`${p.detector}${p.from}`}><b>{clock(p.from)}</b><div>{liveDetectorName(p.detector, locale) ?? t.otherWay}</div></li>)}</ul> : <p>{t.ruleNone}</p>}
        <dl className="mt-tally">{(["both", "onlyModel", "onlyRules"] as const).map(k => <div key={k}><dt>{t.together[k]}</dt><dd data-testid={`trial-${k}`}>{c[k]}</dd></div>)}</dl>
        <p className="ak-fine">{t.rulesNote}</p></section>
    </div>
    <Fold title={t.detail} testId="trial-detail"><dl className="cc-runtime-grid">{([
      [t.facts.packets, n(result.packets)], [t.facts.scored, `${n(result.scored)} / ${n(result.windows)}`], [t.facts.marked, n(result.marked)],
      [t.facts.first, timing.firstScoreAfterSeconds === null ? "—" : clock(timing.firstScoreAfterSeconds)], [t.facts.total, format(t.seconds, { n: n(timing.totalMs / 1000, 1) })],
      [t.facts.each, `${each} ms`], ...(timing.peakMemoryMiB ? [[t.facts.memory, `${n(timing.peakMemoryMiB)} MB`]] : []), [t.kept, n(rules.keptBack)],
    ] as [string, string][]).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      {Object.keys(result.notScored).length > 0 && <><h4 className="mt-4 text-sm font-semibold">{t.missing}</h4><ul className="space-y-1 text-sm">{Object.entries(result.notScored).map(([k, v]) =>
        <li key={k} data-code={k}>{codeText(t.missingReasons, k, t.otherMissing)} · {n(v)}</li>)}</ul></>}</Fold>
  </section>;
}

function Running({ trial, model, t, onStop, stopping }: { trial: Trial; model: TrialModel | undefined; t: TrialText; onStop: () => void; stopping: boolean }) {
  const share = Math.round(trial.progress * 100);
  return <section className="mt-running" data-testid="trial-running"><p role="status">{format(t.running, { model: model ? t.models[model.family][0] : "", recording: recordingName(t, trial.recording) })}</p>
    <div role="progressbar" aria-label={t.progress} aria-valuemin={0} aria-valuemax={100} aria-valuenow={share}><i style={{ transform: `scaleX(${trial.progress})` }} /></div>
    <Button variant="secondary" onClick={onStop} disabled={stopping} data-testid="trial-stop">{stopping ? t.stopping : t.stop}</Button><p className="ak-fine">{t.runningNote}</p></section>;
}

/** MASTER-13: a trained model on a stored recording, beside the eight rules. */
export function ModelTrial({ source, locale }: { source: TrialSource; locale: Locale }) {
  const { request } = useSession();
  const t = trialTexts[locale], tablet = useTabletDevice();
  const { data, status, reload } = source;
  const [chosen, setChosen] = useState<{ model?: string; recording?: string }>({});
  const [error, setError] = useState<string | null>(null);
  const [asking, setAsking] = useState<"start" | "stop" | null>(null);
  if (!data) return status === "loading" ? <p className="ak-note" role="status">{t.loading}</p>
    : <div className="space-y-3"><Notice tone="warning" testId="trial-unreadable">{status === "absent" ? t.absent : t.unreadable}</Notice>{status !== "absent" && <Button variant="secondary" onClick={reload}>{t.reload}</Button>}</div>;
  const trial = data.trial, running = trial?.state === "running";
  const model = chosen.model ?? trial?.model ?? data.models[0]?.id ?? "", recording = chosen.recording ?? trial?.recording ?? data.recordings[0]?.id ?? "";
  const ready = data.models.find(m => m.id === model)?.ready && data.recordings.find(r => r.id === recording)?.ready;
  const send = async (what: "start" | "stop") => {
    setAsking(what); setError(null);
    const r = what === "start" ? await request(`${TRIALS}/run`, { method: "POST", parse: parseStarted, body: { model, recording } })
      : await request(`${TRIALS}/cancel`, { method: "POST", parse: parseStopping, body: {} });
    if (!r.ok) setError(apiFailureCode(r.failure));
    setAsking(null); reload();
  };
  const by = trial && data.models.find(m => m.id === trial.model), on = trial && data.recordings.find(r => r.id === trial.recording);
  return <div className="mt-trial" data-testid="model-trial" data-state={trial?.state ?? "none"}>
    <p className="ak-note">{t.lead}</p>
    <div className="mt-choices">
      <Choice legend={t.recording} name="trial-recording" value={recording} onChange={v => setChosen(c => ({ ...c, recording: v }))} disabled={running || tablet}
        items={data.recordings.map(r => ({ id: r.id, title: recordingName(t, r.id), note: Object.hasOwn(t.recordings, r.id) ? t.recordings[r.id]![1] : "" }))} />
      <Choice legend={t.model} name="trial-model" value={model} onChange={v => setChosen(c => ({ ...c, model: v }))} disabled={running || tablet}
        items={data.models.map(m => ({ id: m.id, title: t.models[m.family][0], note: t.models[m.family][1], aside: m.role === "reference" ? t.reference : t.notAccepted }))} />
    </div>
    {!ready && <Notice tone="warning" live={false} testId="trial-prepare">{t.prepare} <code>{data.prepare}</code></Notice>}
    {tablet ? <p className="ak-note">{t.tablet}</p> : !running && <div className="mt-go">
      <Button variant="primary" onClick={() => void send("start")} disabled={!ready || data.busy || asking !== null} data-testid="trial-start">{trial?.state === "completed" && trial.model === model && trial.recording === recording ? t.again : t.start}</Button>
      {data.busy && <p className="ak-fine" role="status">{t.busy}</p>}</div>}
    {error && <Notice tone="danger" testId="trial-error" code={error}>{codeText(t.errors, error, t.otherError)}</Notice>}
    {running && <Running trial={trial} model={by ?? undefined} t={t} stopping={asking === "stop"} onStop={() => void send("stop")} />}
    {trial?.state === "failed" && <Notice tone="danger" testId="trial-failed" code={trial.reason ?? undefined}>{codeText(t.errors, trial.reason, t.otherError)}</Notice>}
    {trial?.state === "cancelled" && <Notice testId="trial-cancelled">{t.cancelled}</Notice>}
    {trial?.state === "completed" && trial.result && by && on && <TrialAnswer result={trial.result} model={by} recording={on} t={t} locale={locale} />}
  </div>;
}

/** What the experiment said about each model: numbers, conditions that were not met, digests. */
export function TrialExperiment({ source, locale }: { source: TrialSource; locale: Locale }) {
  const t = trialTexts[locale], e = t.experiment, models = source.data?.models;
  if (!models?.length) return null;
  const n = (v: number) => v.toLocaleString(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const first = models[0]!.experiment;
  return <section className="lns-panel space-y-3" data-testid="trial-experiment"><div className="lns-panel-head"><h2 className="lns-h2">{e.title}</h2><span className="ak-badge">{e.badge}</span></div>
    <p className="ak-note">{e.lead}</p>
    <div className="mt-table" tabIndex={0} role="region" aria-label={e.caption}><table className="lns-table"><caption className="sr-only">{e.caption}</caption><thead><tr>{[e.model, e.result].map(h => <th key={h} scope="col">{h}</th>)}
      {[e.falseEvents, e.extraFalse, e.controls, e.caught, e.missed, e.neither, e.apart].map(h => <th key={h} scope="col" className="num">{h}</th>)}</tr></thead>
      <tbody>{models.map(m => { const x = m.experiment, why = m.failed.map(g => codeText(e.failed, g, e.otherFailed)).filter(Boolean).join(" "); return <tr key={m.id} data-testid={`experiment-${m.id}`}>
        <th scope="row">{t.models[m.family][0]}</th><td>{m.role === "reference" ? t.reference : `${t.notAccepted}. ${why}`}</td><td className="num">{n(x.episodesPerHour)}</td><td className="num">{n(x.onlyModelPerHour)}</td>
        <td className="num">{x.controlsMarked}/{x.controls}</td>{[x.onlyModel, x.onlyRules, x.neither, x.apart].map((v, i) => <td key={i} className="num">{v}</td>)}</tr>; })}</tbody></table></div>
    <p className="ak-fine">{format(e.rules, { n: n(first.ruleAlertsPerHour), hours: first.cleanHours.toLocaleString(locale, { maximumFractionDigits: 1 }) })} {e.apartNote}</p>
    <p className="ak-fine">{e.live}</p>
    <Fold title={t.files}><ul className="mt-files">{[...models.map(m => [t.models[m.family][0], m.sha256]), ...source.data!.recordings.map(r => [recordingName(t, r.id), r.sha256])].map(([k, v]) =>
      <li key={v}><span>{k}</span><code>{v}</code></li>)}</ul></Fold></section>;
}
