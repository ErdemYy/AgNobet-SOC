import type { ApiResult, RequestFn } from "./api";
import { all, count, driver, has, model, num, one, orNull, recording, text, type RulePeriod, type TrialDriver, type TrialModel, type TrialPoint, type TrialRecording } from "./model-trials";

import { contribution, type Contribution } from "./shadow";
import { sharedPoll } from "./shared-poll";
import { isRec } from "./validate";

/** MASTER-14D: a stored recording played in its own time (`GET /api/v1/ml/replay`, contract `agnobet-replay-v1`). Everything
 * shown is calculated by the server's process at that moment of the recording; the browser only puts the parts together. */
export const REPLAY = "/api/v1/ml/replay";
export const SPEEDS = [1, 2, 5, 10] as const;
export type Speed = (typeof SPEEDS)[number];
const STATES = ["opening", "playing", "paused", "computing", "completed", "failed", "stopped"] as const;
export type ReplayState = (typeof STATES)[number];
export const BEHAVIOURS = ["volume", "direction", "targets", "connections", "answers", "protocol"] as const;

/** One kind of behaviour that raised the score, with the measured inputs that stand for it, strongest first. */
export type Behaviour = { id: (typeof BEHAVIOURS)[number]; share: number; clear: boolean; inputs: Contribution[] };
export type ReplayPeriod = { n: number; from: number; to: number; windows: number; peak: number; drivers: TrialDriver[]; contributions: Contribution[]; behaviours: Behaviour[] };
type Point = Omit<TrialPoint, "at">;
export type ReplayNow = Point & { ms: number; contributions?: Contribution[]; behaviours?: Behaviour[] };
export type ReplayWindow = { at: number; packets: number; unusable: string | null; models: Record<string, Point> };
type Spread = { p50: number | null; p95: number | null };
export type Beside = Record<"modelPeriods" | "rulePeriods" | "both" | "onlyModel" | "onlyRules", number>;
export type ReplayModel = { threshold: number | null; error: string | null; scored: number; marked: number; periods: number; changed: ReplayPeriod[]; comparison: Beside | null; scoreMs: Spread };
export type ReplayRules = { checked: number; periods: RulePeriod[]; signals: number; alerts: number; keptBack: number; errors: number };
export type Replay = {
  id: string; recording: string; state: ReplayState; reason: string | null; seconds: number; at: number; speed: Speed; to: number | null; from: number; next: number;
  windows: ReplayWindow[]; models: Record<string, ReplayModel>; now: { at: number; models: Record<string, ReplayNow> } | null; rules: ReplayRules | null;
  quality: { windows: number; usable: number; unusable: Record<string, number>; packets: number };
  timing: { windowMs: Spread; elapsed: number; peakMemoryMiB: number | null };
};
export type Replays = { models: TrialModel[]; recordings: TrialRecording[]; busy: boolean; prepare: string; replay: Replay | null };

const each = (v: unknown, ok: (v: unknown) => boolean) => isRec(v) && Object.values(v).every(ok);
const point = (v: unknown) => isRec(v) && orNull(v.score, num) && orNull(v.reason, text) && typeof v.over === "boolean" && (v.score === null) === (v.reason !== null);
const behaviour = (v: unknown) => isRec(v) && one(v.id, BEHAVIOURS) && num(v.share) && typeof v.clear === "boolean" && all(v.inputs, contribution);
const period = (v: unknown) => isRec(v) && has(v, ["n", "from", "to", "windows"], count) && num(v.peak) && all(v.drivers, driver) && all(v.contributions, contribution) && all(v.behaviours, behaviour);
const now = (v: unknown) => point(v) && isRec(v) && num(v.ms) && (v.contributions === undefined || all(v.contributions, contribution)) && (v.behaviours === undefined || all(v.behaviours, behaviour));
const spread = (v: unknown) => has(v, ["p50", "p95"], x => orNull(x, num));
const beside = (v: unknown) => has(v, ["modelPeriods", "rulePeriods", "both", "onlyModel", "onlyRules"], count);
const line = (v: unknown) => isRec(v) && orNull(v.threshold, num) && orNull(v.error, text) && has(v, ["scored", "marked", "periods"], count) && all(v.changed, period) && orNull(v.comparison, beside) && spread(v.scoreMs);
const rules = (v: unknown) => isRec(v) && has(v, ["checked", "signals", "alerts", "keptBack", "errors"], count)
  && all(v.periods, p => isRec(p) && text(p.detector) && has(p, ["since", "from", "to", "signals", "alerts"], count));
const replay = (v: unknown) => isRec(v) && text(v.id) && text(v.recording) && one(v.state, STATES) && orNull(v.reason, text) && (v.state === "failed") === (v.reason !== null)
  && has(v, ["seconds", "from", "next"], count) && num(v.at) && SPEEDS.includes(v.speed as Speed) && orNull(v.to, num)
  && all(v.windows, w => isRec(w) && has(w, ["at", "packets"], count) && orNull(w.unusable, text) && each(w.models, point)) && each(v.models, line)
  && orNull(v.now, n => isRec(n) && count(n.at) && each(n.models, now)) && orNull(v.rules, rules)
  && isRec(v.quality) && has(v.quality, ["windows", "usable", "packets"], count) && each(v.quality.unusable, count)
  && isRec(v.timing) && spread(v.timing.windowMs) && num(v.timing.elapsed) && orNull(v.timing.peakMemoryMiB, num);

/** null for anything that is not exactly this contract: the page then says that it could not be read. */
export function parseReplays(v: unknown): Replays | null {
  if (!isRec(v) || v.schema !== "agnobet-replay-v1" || !all(v.models, model) || !all(v.recordings, recording) || typeof v.busy !== "boolean" || !text(v.prepare) || !orNull(v.replay, replay)) return null;
  return v as unknown as Replays;
}
export const parseSteered = (v: unknown): { state: ReplayState } | null => (isRec(v) && one(v.state, STATES) ? { state: v.state as ReplayState } : null);

/** What the browser holds of one playback: every ten seconds and every marked period so far. */
export type Held = { windows: ReplayWindow[]; periods: Record<string, ReplayPeriod[]> };
const NOTHING: Held = { windows: [], periods: {} };
/** Adds the new part. null: the part does not continue what is held, so all of it has to be read again. */
export function join(held: Held & { id: string } | null, r: Replay): Held & { id: string } | null {
  const old = r.from === 0 ? NOTHING : held?.id === r.id ? held : null;
  if (!old || old.windows.length !== r.from) return null;
  const periods: Held["periods"] = {};
  for (const [name, m] of Object.entries(r.models)) {
    const list = [...(old.periods[name] ?? [])];
    for (const p of m.changed) list[p.n] = p;
    periods[name] = list;
    if (list.length !== m.periods || list.includes(undefined as never)) return null;
  }
  return { id: r.id, windows: r.windows.length ? [...old.windows, ...r.windows] : old.windows, periods };
}

export type Shown = Replays & { held: Held };
export const ACTIVE: readonly ReplayState[] = ["opening", "playing", "computing"];
/** Still has a process: it can be steered. */
export const alive = (r: Replay | null | undefined) => Boolean(r && (r.state === "paused" || ACTIVE.includes(r.state)));
export const FAST = 600, SLOW = 5_000, IDLE = 30_000;

let held: (Held & { id: string }) | null = null;
async function read(request: RequestFn, signal: AbortSignal): Promise<ApiResult<Shown>> {
  for (let again = false; ; again = true) {
    const known = again ? null : held;
    const r = await request(known ? `${REPLAY}?replay=${known.id}&after=${known.windows.length}` : REPLAY, { parse: parseReplays, signal });
    if (!r.ok) return r;
    if (!r.data.replay) { if (!signal.aborted) held = null; return { ...r, data: { ...r.data, held: NOTHING } }; }
    const next = join(known, r.data.replay);
    if (next || again) {
      if (!signal.aborted) held = next;   // a dropped answer does not count as read
      return { ...r, data: { ...r.data, held: next ?? NOTHING } };
    }
  }
}
export const replayPoll = sharedPoll<Shown>(read, d => !d ? SLOW : d.replay && ACTIVE.includes(d.replay.state) ? FAST : d.busy || alive(d.replay) ? SLOW : IDLE);

/** The line of one model, as the chart takes it. */
export const seriesOf = (windows: readonly ReplayWindow[], name: string): TrialPoint[] =>
  windows.flatMap(w => (Object.hasOwn(w.models, name) ? [{ at: w.at, ...w.models[name]! }] : []));

const JOIN = 60;   // as the server's comparison (`ai_periods.py`): marks at most this far apart are one event
type Span = { from: number; to: number };
const meets = (a: Span, b: Span) => a.from <= b.to + JOIN && b.from <= a.to + JOIN;
export type Moment = Span & { who: "both" | "onlyModel" | "onlyRules"; period: ReplayPeriod | null; detectors: string[] };
/** One list of what stood out: a period of the model with the rules that spoke at it is one event, never two. */
export function moments(periods: readonly ReplayPeriod[], spoken: readonly RulePeriod[]): Moment[] {
  const own = periods.map((p): Moment => {
    const detectors = [...new Set(spoken.filter(r => meets(p, r)).map(r => r.detector))];
    return { from: p.from, to: p.to, who: detectors.length ? "both" : "onlyModel", period: p, detectors };
  });
  const alone = spoken.filter(r => !periods.some(p => meets(p, r))).map((r): Moment => ({ from: r.from, to: r.to, who: "onlyRules", period: null, detectors: [r.detector] }));
  return [...own, ...alone].sort((a, b) => a.from - b.from || a.to - b.to);
}
