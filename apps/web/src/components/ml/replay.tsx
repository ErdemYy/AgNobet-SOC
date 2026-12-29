"use client";

import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Fold } from "@/components/ui/fold";
import { Button, Notice } from "@/components/ui/primitives";
import { liveDetectorName } from "@/i18n/detector-names";
import type { Locale } from "@/i18n/config";
import { replayTexts, type ReplayText } from "@/i18n/model-replay";
import { trialTexts } from "@/i18n/model-trials";
import { apiFailureCode } from "@/lib/api";
import { codeText } from "@/lib/code-text";
import { format } from "@/lib/format";
import { ACTIVE, alive, moments, parseSteered, REPLAY, replayPoll, seriesOf, SPEEDS, type Behaviour, type Moment, type Replay as Playback, type Shown } from "@/lib/model-replay";
import { clock, WINDOW, type TrialRecording } from "@/lib/model-trials";
import { useTabletDevice } from "@/lib/tablet-device";
import { aboutRecording, Choice, ModelTrial, recordingName, useTrials } from "./model-trial";
import { ModelRows, type Row } from "./model-rows";
import { isClear, Reasons } from "./reasons";
import { TrialChart } from "./trial-chart";

const SETTLE_MS = 350;   // several key presses on the timeline are one jump
const MOMENTS = 8;

/** One sentence for each behaviour whose strongest clearly different measurement can carry it; nothing else is told. */
export function sentences(behaviours: readonly Behaviour[] | undefined, t: ReplayText): string[] {
  return (behaviours ?? []).filter(b => b.clear).flatMap(b => {
    const input = b.inputs.find(i => isClear(i) && Object.hasOwn(t.says, i.name));
    return input ? [t.says[input.name]![input.value! > input.usual! ? 0 : 1]] : [];
  });
}

function Said({ behaviours, t }: { behaviours: readonly Behaviour[] | undefined; t: ReplayText }) {
  const said = sentences(behaviours, t);
  return said.length ? <>{said.map(s => <p key={s}>{s}</p>)}</> : <p className="ak-note">{t.unclear}</p>;
}

/** Where the playback is, what stood out so far, and the way forward. What lies ahead is empty because it is not known. */
function Timeline({ r, events, t, onJump, still }: { r: Playback; events: Moment[]; t: ReplayText; onJump: (at: number) => void; still: boolean }) {
  const [wish, setWish] = useState<number | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined), hint = useId();
  useEffect(() => () => clearTimeout(timer.current), []);
  const left = (s: number) => `${Math.min(100, s / r.seconds * 100)}%`;
  const target = wish !== null && wish > r.at ? wish : r.to;
  const go = (at: number) => { clearTimeout(timer.current); setWish(null); if (at > r.at) onJump(at); };
  function key(e: KeyboardEvent) {
    const step = e.key === "ArrowRight" || e.key === "ArrowUp" ? WINDOW : e.key === "PageUp" ? 60 : e.key === "End" ? r.seconds : 0;
    if (!step) return;
    e.preventDefault();
    if (still) return;
    const at = Math.min(r.seconds, Math.ceil(Math.max(r.at, target ?? 0)) + step);
    setWish(at);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => go(at), SETTLE_MS);
  }
  function press(e: PointerEvent<HTMLDivElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    if (still || !box.width || e.button !== 0) return;
    go(Math.min(r.seconds, Math.max(0, Math.round((e.clientX - box.left) / box.width * r.seconds))));
  }
  const words = format(t.position, { at: clock(r.at), all: clock(r.seconds) });
  return <div className="pb-timeline">
    <div className="pb-track" role="slider" tabIndex={0} aria-label={t.timeline} aria-valuemin={0} aria-valuemax={r.seconds} aria-valuenow={Math.floor(r.at)} aria-valuetext={words}
      aria-disabled={still || undefined} aria-describedby={still ? undefined : hint} onKeyDown={key} onPointerUp={press} data-testid="replay-timeline">
      <span className="pb-rail"><i className="pb-played" style={{ width: left(r.at) }} />{target !== null && <i className="pb-ahead" style={{ left: left(r.at), width: left(target - r.at) }} />}</span>
      {events.map(e => <i key={`${e.who}${e.from}${e.detectors[0] ?? ""}`} className="pb-mark" data-who={e.who} style={{ left: left(e.from), width: left(e.to - e.from) }} />)}
      <b className="pb-head" style={{ left: left(r.at) }} />
    </div>
    <p className="pb-clock"><span data-testid="replay-position" data-at={r.at}>{words}</span>{target !== null && <span>{format(t.jumping, { at: clock(target) })}</span>}</p>
    {!still && <p className="ak-fine" id={hint}>{t.jump}</p>}
  </div>;
}

function Events({ events, t, locale }: { events: Moment[]; t: ReplayText; locale: Locale }) {
  const [all, setAll] = useState(false);
  const other = trialTexts[locale].otherWay, shown = all ? events : events.slice(-MOMENTS);   // the newest are what one is watching
  const name = (d: string) => liveDetectorName(d, locale) ?? other;
  return <section data-testid="replay-moments"><h3 className="lns-h2">{t.moments}</h3>
    {!events.length && <p>{t.noMoments}</p>}
    <ol className="mt-parts pb-moments">{shown.map(e => <li key={`${e.who}${e.from}${e.detectors[0] ?? ""}`} data-who={e.who}>
      <div><b>{format(t.span, { from: clock(e.from), to: clock(e.to) })}</b><span className="pb-who">{t.who[e.who]}</span></div>
      <div>{e.period && <Said behaviours={e.period.behaviours} t={t} />}{e.detectors.length > 0 && <p>{format(t.rule, { names: e.detectors.map(name).join(", ") })}</p>}</div></li>)}</ol>
    {events.length > shown.length && <button type="button" className="cc-link pb-more" onClick={() => setAll(true)}>{format(t.more, { n: String(events.length - shown.length) })}</button>}
    {events.some(e => e.period) && <p className="ak-fine">{t.unusual}</p>}</section>;
}

function Analysis({ data, r, name, recording, t, locale }: { data: Shown; r: Playback; name: string; recording: TrialRecording; t: ReplayText; locale: Locale }) {
  const { held } = data, trial = trialTexts[locale], m = r.models[name]!;
  const n = (v: number, digits = 0) => v.toLocaleString(locale, { maximumFractionDigits: digits });
  const series = useMemo(() => seriesOf(held.windows, name), [held.windows, name]);
  const periods = held.periods[name] ?? [], spoken = r.rules?.periods ?? [], events = moments(periods, spoken);
  const now = r.now?.models[name], over = now?.over ?? false, state = !m.scored ? "wait" : now?.score == null ? "none" : over ? "over" : "under";
  const said = sentences(now?.behaviours, t), end = r.now ? r.now.at + WINDOW : 0;
  const ms = (s: { p50: number | null; p95: number | null }) => format(t.ms, { n: [s.p50, s.p95].map(v => v === null ? "—" : n(v, 1)).join(" / ") });
  const exact = (v: number) => v.toLocaleString(locale, { maximumSignificantDigits: 4 });
  const done = r.state === "completed", last = events.at(-1), missing = Object.entries(r.quality.unusable);
  if (m.error) return <Notice tone="warning" live={false} testId="replay-model-failed" code={m.error}>{t.modelFailed}: {codeText({ ...trial.errors, ...t.errors }, m.error, t.otherError)} {alive(r) && t.othersGoOn}</Notice>;
  return <>
    <section className="pb-now" data-testid="replay-now" data-state={state} data-score={now?.score ?? ""} data-window={r.now?.at ?? ""}>
      <p className="ak-big" data-testid="replay-headline">{done ? format(periods.length ? trial.some : trial.none, { n: String(periods.length) }) : t.headline[state]}</p>
      {done ? null : over ? <div className="pb-said" data-testid="replay-said"><h3 className="sr-only">{t.why}</h3><Said behaviours={now?.behaviours} t={t} />{said.length > 0 && <p className="ak-note">{t.unusual}</p>}</div>
        : <p className="ak-note">{t.notes[state]}{state === "none" && now?.reason && ` ${codeText(trial.missingReasons, now.reason, trial.otherMissing)}`}</p>}
    </section>
    <dl className="ai-facts" data-testid="replay-facts">{([
      ["score", now?.score == null ? "—" : exact(now.score)], ["limit", m.threshold === null ? "—" : exact(m.threshold)],
      ["analysed", clock(end)], ["usable", `${n(r.quality.usable)} / ${n(r.quality.windows)}`], ["speed", r.timing.windowMs.p50 === null ? "—" : format(t.ms, { n: n(r.timing.windowMs.p50, 1) })],
    ] as [keyof ReplayText["facts"], string][]).map(([k, v]) => <div key={k} data-fact={k}><dt>{t.facts[k]}</dt><dd>{v}</dd></div>)}</dl>
    {m.threshold !== null && <TrialChart result={{ series, seconds: r.seconds, threshold: m.threshold, unusual: periods, rules: { periods: spoken } }} laidFrom={recording.laidFrom} t={trial} locale={locale} upTo={end} />}
    <p className="ak-fine">{t.scoreNote}</p>
    <div className="mt-two">
      <Events events={events} t={t} locale={locale} />
      <section data-testid="replay-beside"><h3 className="lns-h2">{t.beside}</h3>
        <dl className="mt-tally">{(["both", "onlyModel", "onlyRules"] as const).map(k => <div key={k}><dt>{t.tally[k]}</dt><dd data-testid={`replay-${k}`}>{m.comparison?.[k] ?? 0}</dd></div>)}</dl>
        <p className="ak-fine">{format(t.soFar, { at: clock(end) })} {t.besideNote}</p></section>
    </div>
    <p className="sr-only" role="status">{last && end - last.from < 120 && r.state !== "computing" ? format(t.announce, { at: clock(last.from), who: t.who[last.who] }) : ""}</p>
    <Fold title={t.detail} testId="replay-detail">
      {now?.contributions && <><h4 className="text-sm font-semibold">{t.inputs}</h4><Reasons items={now.contributions} locale={locale} /></>}
      <dl className="cc-runtime-grid">{([
        [t.tech.each, ms(r.timing.windowMs)], [t.tech.score, ms(m.scoreMs)], ...(r.timing.peakMemoryMiB ? [[t.tech.memory, format(t.mb, { n: n(r.timing.peakMemoryMiB) })]] : []),
        [t.tech.packets, n(r.quality.packets)], [t.tech.scored, `${n(m.scored)} / ${n(r.quality.windows)}`], [t.tech.marked, n(m.marked)], [t.tech.kept, n(r.rules?.keptBack ?? 0)],
      ] as [string, string][]).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      {missing.length > 0 && <><h4 className="mt-4 text-sm font-semibold">{t.missing}</h4><ul className="space-y-1 text-sm">{missing.map(([k, v]) => <li key={k} data-code={k}>{codeText(trial.missingReasons, k, trial.otherMissing)} · {n(v)}</li>)}</ul></>}</Fold>
  </>;
}

const TOGETHER = "together", THREE = ["isolation-forest", "lightgbm", "autoencoder"];

/** MASTER-15: the three models over the same moments of the recording, each on its own scale. */
function Together({ data, r, recording, t, locale }: { data: Shown; r: Playback; recording: TrialRecording; t: ReplayText; locale: Locale }) {
  const trial = trialTexts[locale], { held } = data;
  const rows = THREE.flatMap((id): Row[] => {
    const m = r.models[id], known = data.models.find(x => x.id === id), now = r.now?.models[id];
    if (!m || !known) return [];
    const base = { id, name: trial.models[known.family][0], about: trial.models[known.family][1], points: seriesOf(held.windows, id), threshold: m.threshold };
    if (m.error) return [{ ...base, state: t.modelFailed, tone: "quiet", instead: <p data-code={m.error}>{codeText({ ...trial.errors, ...t.errors }, m.error, t.otherError)}</p> }];
    return [{ ...base, state: now?.score == null ? trial.noScore : now.over ? trial.over : trial.under, ...(now?.score == null ? { tone: "quiet" as const } : now.over ? { tone: "over" as const } : {}) }];
  });
  return <><p className="ak-note">{t.togetherNote}</p>
    <ModelRows rows={rows} rules={r.rules?.periods ?? []} seconds={r.seconds} laidFrom={recording.laidFrom} locale={locale} label={trial.chart} /></>;
}

/** MASTER-14D: a stored recording in its own time. Every model and the rules calculate each moment as it comes; which model is
 * shown changes nothing of that. */
export function Replay({ locale }: { locale: Locale }) {
  const { request } = useSession();
  const t = replayTexts[locale], trial = trialTexts[locale], tablet = useTabletDevice();
  const { data, failed } = replayPoll.usePoll(request);
  const [picked, setPicked] = useState<string>(), [model, setModel] = useState<string>(), [picking, setPicking] = useState(false);
  const [asking, setAsking] = useState<string | null>(null), [error, setError] = useState<string | null>(null);
  if (!data) return failed ? <div className="space-y-3"><Notice tone="warning" testId="replay-unreadable">{t.unreadable}</Notice><Button onClick={replayPoll.refresh}>{t.reload}</Button></div> : <p className="ak-note" role="status">{t.loading}</p>;
  const r = data.replay, on = r && data.recordings.find(x => x.id === r.recording), active = alive(r);
  const chosen = picked ?? r?.recording ?? data.recordings[0]?.id ?? "", sample = data.recordings.find(x => x.id === chosen);
  const ready = Boolean(sample?.ready && data.models.some(m => m.ready));
  const send = async (what: string, path: "start" | "control", body: object) => {
    setAsking(what); setError(null);
    const answer = await request(`${REPLAY}/${path}`, { method: "POST", parse: parseSteered, body });
    if (!answer.ok) setError(apiFailureCode(answer.failure)); else if (path === "start") { setPicked(undefined); setPicking(false); }
    setAsking(null); replayPoll.refresh();
  };
  const steer = (what: "play" | "pause" | "stop" | "speed" | "to", value?: number) => void send(what, "control", value === undefined ? { do: what } : { do: what, value });
  const start = (recording: string) => void send("start", "start", { recording, speed: r?.speed ?? 1 });
  const known = r ? data.models.filter(m => Object.hasOwn(r.models, m.id)) : [];
  const shown = known.find(m => m.id === model) ?? known.find(m => !r!.models[m.id]!.error) ?? known[0];
  const together = model === TOGETHER;
  const events = r && shown && !together ? moments(data.held.periods[shown.id] ?? [], r.rules?.periods ?? []) : [];
  const choice = <Choice legend={t.pick} name="replay-recording" value={chosen} onChange={setPicked} disabled={tablet || asking === "start"}
    items={data.recordings.map(x => ({ id: x.id, title: recordingName(trial, x.id), note: Object.hasOwn(trial.recordings, x.id) ? trial.recordings[x.id]![1] : "" }))} />;
  return <div className="pb" data-testid="replay" data-state={r?.state ?? "none"} data-id={r?.id}>
    <p className="ak-note">{t.lead}</p>
    {failed && <Notice tone="warning" testId="replay-lost">{t.lost}</Notice>}
    {(!r || picking) && <div className="pb-pick">{choice}</div>}
    {!ready && sample && <Notice tone="warning" live={false} testId="replay-prepare">{trial.prepare} <code>{data.prepare}</code></Notice>}
    {tablet && <p className="ak-note">{t.tablet}</p>}
    {!tablet && (!r || picking) && <div className="mt-go"><Button variant="primary" onClick={() => start(chosen)} disabled={!ready || data.busy || asking !== null} data-testid="replay-start">{t.play}</Button>
      {data.busy && <p className="ak-fine" role="status">{t.busy}</p>}</div>}
    {error && <Notice tone="danger" testId="replay-error" code={error}>{codeText({ ...trial.errors, ...t.errors }, error, t.otherError)}</Notice>}
    {r && on && <section className="pb-player" aria-label={t.player}>
      <div className="pb-title"><h2 className="lns-h2" data-testid="replay-recording">{recordingName(trial, on.id)}</h2><span role="status" data-testid="replay-state">{t.states[r.state]}</span>
        {!tablet && !picking && <button type="button" className="cc-link" onClick={() => setPicking(true)} data-testid="replay-other">{t.other}</button>}</div>
      <p className="ak-fine" data-testid="replay-about">{aboutRecording(on, shown, trial)}</p>
      {!tablet && <div className="pb-controls">
        {active && <Button variant="primary" onClick={() => steer(r.state === "paused" ? "play" : "pause")} disabled={asking !== null || r.state === "opening"} data-testid="replay-toggle">{r.state === "paused" ? t.play : t.pause}</Button>}
        {active && <Button onClick={() => steer("stop")} disabled={asking === "stop"} data-testid="replay-stop">{t.stop}</Button>}
        <Button variant={active ? "secondary" : "primary"} onClick={() => start(on.id)} disabled={asking === "start" || data.busy || !on.ready} data-testid="replay-restart">{t.restart}</Button>
        {active && <div className="cc-seg" role="group" aria-label={t.speed}>{SPEEDS.map(s => <button key={s} type="button" aria-pressed={r.speed === s} disabled={r.state === "opening"} onClick={() => steer("speed", s)} data-testid={`replay-speed-${s}`}>{format(t.times, { n: String(s) })}</button>)}</div>}
      </div>}
      <Timeline r={r} events={events} t={t} still={!active || tablet || r.state === "opening"} onJump={at => steer("to", at)} />
      {r.state === "failed" && <Notice tone="danger" testId="replay-failed" code={r.reason ?? undefined}>{codeText({ ...trial.errors, ...t.errors }, r.reason, t.otherError)}</Notice>}
      {(r.state === "stopped" || r.state === "completed") && <p className="ak-note" data-testid="replay-ended">{r.state === "stopped" ? t.stoppedNote : t.doneNote}</p>}
      {known.length > 0 && <div className="pb-models"><span className="ak-fine" id="replay-model">{t.model}</span><div className="cc-seg ai-choose" role="group" aria-labelledby="replay-model">{known.map(m =>
        <button key={m.id} type="button" aria-pressed={!together && m.id === shown?.id} onClick={() => setModel(m.id)} data-testid={`replay-model-${m.id}`}>{trial.models[m.family][0]}</button>)}
        <button type="button" aria-pressed={together} onClick={() => setModel(TOGETHER)} data-testid="replay-model-together">{t.together}</button></div></div>}
      {together && <div className="pb-analysis" data-testid="replay-together" aria-busy={ACTIVE.includes(r.state) || undefined}><Together data={data} r={r} recording={on} t={t} locale={locale} /></div>}
      {!together && shown && <div className="pb-analysis" data-testid="replay-analysis" data-model={shown.id} aria-busy={ACTIVE.includes(r.state) || undefined}><Analysis key={`${r.id}${shown.id}`} data={data} r={r} name={shown.id} recording={on} t={t} locale={locale} /></div>}
    </section>}
  </div>;
}

/** The one-shot trial of MASTER-13 stays, one step behind the playback. */
export function AtOnce({ locale }: { locale: Locale }) {
  const trials = useTrials(), t = replayTexts[locale];
  return <Fold title={t.once} testId="replay-once"><p className="ak-fine">{t.onceNote}</p><ModelTrial source={trials} locale={locale} /></Fold>;
}
