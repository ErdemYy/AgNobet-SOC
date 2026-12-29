import { all, count, has, num, one, orNull, text } from "./model-trials";
import { calmer } from "./resource-state";
import { sharedPoll } from "./shared-poll";
import { isRec } from "./validate";

/** MASTER-15: the lesson demonstration (`GET /api/v1/ml/lesson`, contract `agnobet-lesson-v1`). Only the administrator at the
 * computer may ask, and only the sign-in that opened it gets numbers. The browser keeps the last answer and nothing else. */
export const LESSON = "/api/v1/ml/lesson";
export const PHASES = ["waiting", "warming", "current", "missing", "late", "failed"] as const;
export type Phase = (typeof PHASES)[number];
const STATES = ["closed", "starting", "running", "elsewhere"] as const;

export type LessonModel = { id: string; family: "isolation_forest" | "lightgbm" | "autoencoder"; installed: boolean; reason: string | null; learned: string; home: string; asks: "distance" | "likeness"; threshold: string; notAfter: string | null };
export type LessonPoint = { at: number; score: number | null; reason: string | null; over: boolean };
export type LessonLine = { id: string; threshold: number | null; scored: number; windows: number; phase: Phase; points: LessonPoint[] };
export type Change = { name: string; value: number; usual: number };
export type LessonAddress = { n: number; version: number; packets: number; lines: LessonLine[]; traffic: { at: number; packets: number; rate: number | null }[]; now: Record<string, number | null>; usual: Record<string, number | null>; changed: Change[] | null; compared: Compared };
/** Counts of what happened at the same time. `rules` is null when the alerts could not be read; `judged` counts alerts with a score beside them. */
export type Compared = {
  models: { id: string; scored: number; over: number; alone: number; besideRules: number | null }[]; together: number; allOver: number; noneOver: number;
  rules: { detector: string; alerts: number; models: { id: string; judged: number; over: number }[] }[] | null;
};
export const CHECK_STATES = ["ok", "waiting", "failed", "unknown"] as const;
export type Check = { id: string; model: string | null; state: (typeof CHECK_STATES)[number]; value: number | null; limit: number | null };
type Spread = { p50: number | null; p95: number | null };
export type LessonRule = { detector: string; from: string; to: string };
export type LessonRun = {
  origin: string; from: string; now: string; lastWindow: string | null; refused: Record<string, string>; rules: LessonRule[] | null; addresses: LessonAddress[];
  counts: { windows: number; addressWindows: number; packets: number; observations: number; observationsLost: number; windowsSkipped: number; windowsQuiet: number; packetsLostByDriver: number | null };
  queue: { depth: number; high: number; capacity: number }; timing: { delayMs: Spread; evaluationMs: Spread };
  resources: { cpuSeconds: number | null; peakMemoryMiB: number | null; memoryLimitMiB: number } | null; checks: Check[];
};
export type LessonLast = { minutes: number; windows: number; enough: number; observationsLost: number; endedBy: string; fault: string | null; models: { id: string; scored: number; enough: boolean; refused: string | null }[]; checks: Check[] };
export type Lesson = {
  state: (typeof STATES)[number]; mayStart: string | null; until: string | null; secondsLeft: number | null; endedBy: string | null; minutes: number[];
  models: LessonModel[]; last: LessonLast | null; run: LessonRun | null;
};

const spread = (v: unknown) => has(v, ["p50", "p95"], x => orNull(x, num));
const date = (v: unknown) => typeof v === "string" && Number.isFinite(Date.parse(v));
const model = (v: unknown) => isRec(v) && text(v.id) && one(v.family, ["isolation_forest", "lightgbm", "autoencoder"]) && typeof v.installed === "boolean" && orNull(v.reason, text)
  && has(v, ["learned", "home", "threshold"], text) && one(v.asks, ["distance", "likeness"]) && orNull(v.notAfter, date);
const point = (v: unknown) => isRec(v) && num(v.at) && orNull(v.score, num) && orNull(v.reason, text) && typeof v.over === "boolean" && (v.score === null) === (v.reason !== null);
const line = (v: unknown) => isRec(v) && text(v.id) && orNull(v.threshold, num) && has(v, ["scored", "windows"], count) && one(v.phase, PHASES) && all(v.points, point);
const numbers = (v: unknown) => isRec(v) && Object.values(v).every(x => orNull(x, num));
const compared = (v: unknown) => isRec(v) && has(v, ["together", "allOver", "noneOver"], count) && all(v.models, m => isRec(m) && text(m.id) && has(m, ["scored", "over", "alone"], count) && orNull(m.besideRules, count))
  && orNull(v.rules, r => all(r, x => isRec(x) && text(x.detector) && count(x.alerts) && all(x.models, m => isRec(m) && text(m.id) && has(m, ["judged", "over"], count))));
const check = (v: unknown) => isRec(v) && text(v.id) && orNull(v.model, text) && one(v.state, CHECK_STATES) && orNull(v.value, num) && orNull(v.limit, num) && !(v.state === "ok" && v.id !== "source" && v.value === null);
const address = (v: unknown) => isRec(v) && has(v, ["n", "version", "packets"], count) && all(v.lines, line) && all(v.traffic, t => isRec(t) && num(t.at) && count(t.packets) && orNull(t.rate, num))
  && numbers(v.now) && numbers(v.usual) && compared(v.compared) && orNull(v.changed, c => all(c, x => isRec(x) && text(x.name) && num(x.value) && num(x.usual)));
const run = (v: unknown) => isRec(v) && text(v.origin) && date(v.from) && date(v.now) && orNull(v.lastWindow, date) && isRec(v.refused) && Object.values(v.refused).every(text)
  && orNull(v.rules, r => all(r, p => isRec(p) && text(p.detector) && date(p.from) && date(p.to))) && all(v.addresses, address)
  && has(v.counts, ["windows", "addressWindows", "packets", "observations", "observationsLost", "windowsSkipped", "windowsQuiet"], count) && orNull((v.counts as Record<string, unknown>).packetsLostByDriver, count)
  && has(v.queue, ["depth", "high", "capacity"], count) && isRec(v.timing) && spread(v.timing.delayMs) && spread(v.timing.evaluationMs)
  && orNull(v.resources, r => isRec(r) && orNull(r.cpuSeconds, num) && orNull(r.peakMemoryMiB, num) && num(r.memoryLimitMiB)) && all(v.checks, check);
const last = (v: unknown) => isRec(v) && num(v.minutes) && has(v, ["windows", "enough", "observationsLost"], count) && text(v.endedBy) && orNull(v.fault, text)
  && all(v.models, m => isRec(m) && text(m.id) && count(m.scored) && typeof m.enough === "boolean" && orNull(m.refused, text)) && all(v.checks, check);

/** null for anything that is not exactly this contract. A run comes only with the state that has one. */
export function parseLesson(v: unknown): Lesson | null {
  if (!isRec(v) || v.schema !== "agnobet-lesson-v1" || v.effects !== "none" || !one(v.state, STATES) || !all(v.models, model) || !all(v.minutes, count)
    || !orNull(v.mayStart, text) || !orNull(v.until, date) || !orNull(v.secondsLeft, count) || !orNull(v.endedBy, text) || !orNull(v.last, last) || !orNull(v.run, run)) return null;
  const open = v.state === "starting" || v.state === "running";
  return open === (v.run !== null) && open === (v.until !== null) && open === (v.secondsLeft !== null) ? v as unknown as Lesson : null;
}
export const parseLessonStep = (v: unknown): { state: string } | null => (isRec(v) && text(v.state) ? { state: v.state as string } : null);

export const LESSON_POLL_MS = 2_000, LESSON_IDLE_MS = 5_000;
export const lessonPoll = sharedPoll<Lesson>((request, signal) => request(LESSON, { parse: parseLesson, signal }), d => calmer(d?.run ? LESSON_POLL_MS : LESSON_IDLE_MS));

const MINUTE = 60, WINDOW = 10;
/** Alerts of the rules in the minute that the newest scores speak of. null: they could not be read. */
export function rulesInLastMinute(r: LessonRun, a: LessonAddress): LessonRule[] | null {
  const newest = a.traffic.at(-1);
  if (!r.rules || !newest) return r.rules ? [] : null;
  const end = Date.parse(r.from) + (newest.at + WINDOW) * 1000, start = end - MINUTE * 1000;
  return r.rules.filter(p => Date.parse(p.to) >= start && Date.parse(p.from) <= end);
}
/** The length of the time axis: it grows in steps, so the picture does not move with every measurement. */
export const axisSeconds = (elapsed: number) => [300, 600, 900, 1800].find(s => s >= elapsed) ?? Math.ceil(elapsed / 600) * 600;
