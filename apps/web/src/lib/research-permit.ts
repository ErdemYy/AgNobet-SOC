import { isRec } from "./validate";

/** MASTER-14C: the permission with an end (`research` in the shadow resource, contract `agnobet-research-permit-v1`). It accepts no model. */
export const RESEARCH = "/api/v1/ml/shadow/research";
export const CHECKS = ["alarms_unchanged", "no_way_to_an_alert", "third_day", "model_file", "same_score", "explanation", "real_capture", "failure_is_harmless",
  "labelled_as_research", "nothing_stands_in", "no_address"] as const;
export type CheckId = (typeof CHECKS)[number];
export type CheckState = "met" | "failed" | "missing";
export type Measurement = { sessions: number; hours: number; queueLost: number; captureLost: number };
export type ResearchPermit = {
  state: "closed" | "open" | "measuring"; may: "show" | "measure" | null; reason: string | null;
  model: { family: string; mark: string; until: string } | null; checks: { id: CheckId; state: CheckState }[];
  minutes: number[]; measureMinutes: number; until: string | null; secondsLeft: number | null; endedBy: string | null; measurement: Measurement | null;
};

const count = (v: unknown) => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const text = (v: unknown) => typeof v === "string";
const moment = (v: unknown) => typeof v === "string" && Number.isFinite(Date.parse(v));
const orNull = (v: unknown, ok: (v: unknown) => boolean) => v === null || ok(v);

/** null for anything that is not exactly this contract. A list that lacks one of the eleven checks is not shown as complete. */
export function parsePermit(v: unknown): ResearchPermit | null {
  if (!isRec(v) || v.schema !== "agnobet-research-permit-v1" || v.accepted !== false || !["closed", "open", "measuring"].includes(String(v.state))
    || !orNull(v.may, x => x === "show" || x === "measure") || !orNull(v.reason, text) || !orNull(v.endedBy, text)
    || !orNull(v.model, m => isRec(m) && text(m.family) && text(m.mark) && moment(m.until))
    || !Array.isArray(v.checks) || v.checks.length !== CHECKS.length || !v.checks.every((c, i) => isRec(c) && c.id === CHECKS[i] && ["met", "failed", "missing"].includes(String(c.state)))
    || !Array.isArray(v.minutes) || !v.minutes.every(count) || !count(v.measureMinutes)
    || !orNull(v.measurement, m => isRec(m) && count(m.sessions) && typeof m.hours === "number" && m.hours >= 0 && count(m.queueLost) && count(m.captureLost))) return null;
  const live = v.state !== "closed";
  if (live ? !moment(v.until) || !count(v.secondsLeft) : v.until !== null || v.secondsLeft !== null) return null;
  if (v.may !== null && v.model === null) return null;
  return v as unknown as ResearchPermit;
}
export const parseChange = (v: unknown) => isRec(v) && typeof v.state === "string" ? { state: v.state } : null;
