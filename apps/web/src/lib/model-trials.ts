import { contribution, type Contribution } from "./shadow";
import { isRec } from "./validate";

/** MASTER-13: a model on a stored recording (`GET /api/v1/ml/trials`, contract `agnobet-model-trials-v1`). */
export const TRIALS = "/api/v1/ml/trials";
export const TRIAL_FAMILIES = ["isolation_forest", "autoencoder", "lightgbm", "robust"] as const;
export type TrialFamily = (typeof TRIAL_FAMILIES)[number];
const STATES = ["running", "completed", "failed", "cancelled"] as const;
/** The conditions of the experiment a model did not meet; the numbers are in `docs/v2/MASTER_13_DENEY_PLANI.md`. */
const GATES = ["K2", "K3", "K4", "K5", "K5b", "K6", "K7"] as const;
export type TrialExperiment = {
  cleanHours: number; episodesPerHour: number; onlyModelPerHour: number; ruleAlertsPerHour: number;
  halfHoursMarked: number; halfHours: number; controlsMarked: number; controls: number;
  both: number; onlyModel: number; onlyRules: number; neither: number; apart: number;
};
export type TrialModel = { id: string; family: TrialFamily; role: "candidate" | "reference"; failed: string[]; learned: "own_normal" | "labelled"; trainedOn: string[]; ready: boolean; sha256: string; experiment: TrialExperiment };
export type TrialRecording = { id: string; malware: string | null; laidFrom: number | null; seconds: number; packets: number; ready: boolean; sha256: string };
export type TrialPoint = { at: number; score: number | null; reason: string | null; over: boolean };
export type TrialDriver = { name: string; value: number; usual: number; distance: number };
export type TrialPeriod = { from: number; to: number; windows: number; peak: number; drivers: TrialDriver[]; contributions: Contribution[] };
/** `from` and `to` are when the rule spoke; its evidence begins at `since`. */
export type RulePeriod = { detector: string; since: number; from: number; to: number; signals: number; alerts: number };
export type TrialResult = {
  model: string; recording: string; seconds: number; packets: number; windows: number; scored: number; marked: number;
  notScored: Record<string, number>; threshold: number; series: TrialPoint[]; unusual: TrialPeriod[];
  rules: { checked: number; periods: RulePeriod[]; signals: number; alerts: number; keptBack: number; errors: number };
  comparison: { modelPeriods: number; rulePeriods: number; both: number; onlyModel: number; onlyRules: number };
  timing: { firstScoreAfterSeconds: number | null; scoreMs: { p50: number | null; p95: number | null }; totalMs: number; peakMemoryMiB: number | null };
};
export type Trial = { id: string; model: string; recording: string; state: (typeof STATES)[number]; reason: string | null; progress: number; seconds: number; result: TrialResult | null };
export type Trials = { models: TrialModel[]; recordings: TrialRecording[]; busy: boolean; trial: Trial | null; prepare: string; limits: { memoryMiB: number; seconds: number } };

export const num = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
export const count = (v: unknown): v is number => num(v) && Number.isInteger(v) && v >= 0;
export const text = (v: unknown): v is string => typeof v === "string";
export const orNull = (v: unknown, ok: (v: unknown) => boolean) => v === null || ok(v);
export const has = (v: unknown, keys: readonly string[], ok: (v: unknown) => boolean) => isRec(v) && keys.every(k => ok(v[k]));
export const all = (v: unknown, ok: (v: unknown) => boolean) => Array.isArray(v) && v.every(ok);
export const one = (v: unknown, of: readonly string[]) => text(v) && of.includes(v);
const span = (v: unknown) => has(v, ["from", "to"], count);

export const model = (v: unknown) => isRec(v) && text(v.id) && one(v.family, TRIAL_FAMILIES) && one(v.role, ["candidate", "reference"])
  && all(v.failed, g => one(g, GATES)) && one(v.learned, ["own_normal", "labelled"]) && all(v.trainedOn, text) && typeof v.ready === "boolean" && text(v.sha256)
  && has(v.experiment, ["cleanHours", "episodesPerHour", "onlyModelPerHour", "ruleAlertsPerHour"], num)
  && has(v.experiment, ["halfHoursMarked", "halfHours", "controlsMarked", "controls", "both", "onlyModel", "onlyRules", "neither", "apart"], count);
export const recording = (v: unknown) => isRec(v) && text(v.id) && orNull(v.malware, text) && orNull(v.laidFrom, count) && has(v, ["seconds", "packets"], count)
  && typeof v.ready === "boolean" && text(v.sha256);
const point = (v: unknown) => isRec(v) && count(v.at) && orNull(v.score, num) && orNull(v.reason, text) && typeof v.over === "boolean"
  && (v.score === null) === (v.reason !== null);   // a missing score always has a reason, and is never a zero
export const driver = (v: unknown) => isRec(v) && text(v.name) && has(v, ["value", "usual", "distance"], num);
const result = (v: unknown) => isRec(v) && v.schema === "agnobet-model-trial-v1" && text(v.model) && text(v.recording)
  && has(v, ["seconds", "packets", "windows", "scored", "marked"], count) && isRec(v.notScored) && Object.values(v.notScored).every(count) && num(v.threshold)
  && all(v.series, point) && all(v.unusual, p => span(p) && isRec(p) && count(p.windows) && num(p.peak) && all(p.drivers, driver) && all(p.contributions, contribution))
  && has(v.rules, ["checked", "signals", "alerts", "keptBack", "errors"], count) && isRec(v.rules)
  && all(v.rules.periods, p => span(p) && isRec(p) && text(p.detector) && has(p, ["since", "signals", "alerts"], count))
  && has(v.comparison, ["modelPeriods", "rulePeriods", "both", "onlyModel", "onlyRules"], count)
  && isRec(v.timing) && orNull(v.timing.firstScoreAfterSeconds, count) && has(v.timing.scoreMs, ["p50", "p95"], x => orNull(x, num)) && num(v.timing.totalMs)
  && (v.timing.peakMemoryMiB === undefined || orNull(v.timing.peakMemoryMiB, num));
const trial = (v: unknown) => isRec(v) && text(v.id) && text(v.model) && text(v.recording) && one(v.state, STATES) && orNull(v.reason, text)
  && num(v.progress) && num(v.seconds) && orNull(v.result, result) && (v.result !== null) === (v.state === "completed");

/** null for anything that is not exactly this contract: the page then says that it could not be read. */
export function parseTrials(v: unknown): Trials | null {
  if (!isRec(v) || v.schema !== "agnobet-model-trials-v1" || !all(v.models, model) || !all(v.recordings, recording) || typeof v.busy !== "boolean"
    || !orNull(v.trial, trial) || !text(v.prepare) || !has(v.limits, ["memoryMiB", "seconds"], count)) return null;
  return v as unknown as Trials;
}
export const parseStarted = (v: unknown): Trial | null => (trial(v) ? v as unknown as Trial : null);
export const parseStopping = (v: unknown): true | null => (isRec(v) && v.stopping === true ? true : null);

/** Seconds of one measurement. Where there was no traffic at all there is no measurement either. */
export const WINDOW = 10;
/** Runs of neighbouring scores; a missing one or a time without traffic ends a run, so the line is never drawn across it. */
export function scoreRuns(series: readonly TrialPoint[]): (TrialPoint & { score: number })[][] {
  const runs: (TrialPoint & { score: number })[][] = [];
  let next = -1;
  for (const p of series) {
    if (p.score === null) { next = -1; continue; }
    if (p.at !== next) runs.push([]);
    next = p.at + WINDOW;
    runs.at(-1)!.push(p as TrialPoint & { score: number });
  }
  return runs;
}
/** The top of the score axis: just above the highest value, and a quarter of it is still a short number. */
export function axisTop(v: number): number {
  if (!(v > 0)) return 1;
  const p = 10 ** Math.floor(Math.log10(v));
  return Number((([1, 1.2, 1.6, 2, 2.4, 3.2, 4, 6, 8, 10].find(m => m * p >= v) ?? 10) * p).toPrecision(3));
}
/** 754 → "12:34", minutes and seconds from the start of the recording. */
export const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds) % 60).padStart(2, "0")}`;
