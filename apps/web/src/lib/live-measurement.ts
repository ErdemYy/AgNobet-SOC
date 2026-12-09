/**
 * Scoped capture consent and benign measurement reports (`/api/v1/windows/live/consents`,
 * `/api/v1/windows/validation`). The consent token is returned once by the API and is only kept in
 * component memory to start the session; it is never stored by the browser.
 */
import type { RequestFn } from "./api";
import { isRec, num, oneOf, str } from "./validate";

/** virtual_lab_portscan binds only the isolated lab adapter (Npcap loopback); the API enforces it. */
export const PURPOSES = ["portscan_lab", "benign_measurement", "virtual_lab_portscan"] as const;
export const CONDITIONS = ["web", "file_transfer", "media", "idle", "mixed"] as const;
export const CONSENT_STATES = ["active", "expired", "exhausted", "revoked"] as const;
export const MAX_MINUTES: Record<Purpose, number> = { portscan_lab: 90, benign_measurement: 60, virtual_lab_portscan: 30 };

export type Purpose = (typeof PURPOSES)[number];
export type Condition = (typeof CONDITIONS)[number];
export type ConsentState = (typeof CONSENT_STATES)[number];

export interface Consent {
  id: string; purpose: Purpose; interface: string; durationMinutes: number; condition: Condition | null; scope: string;
  sessionSeconds: number; maxSessions: number; sessionsUsed: number; createdAt: string; startDeadline: string;
  expiresAt: string; state: ConsentState;
}
export interface CreatedConsent extends Consent { token: string }
export interface DetectorBenign {
  sessions: number; evaluatedWindows: number; falseAlarms: number; effectiveWindows: number | null;
  fprInterval95: [number | null, number | null] | null; falseAlarmsPerHour: number | null;
  falseAlarmsPerHourInterval95: [number | null, number | null] | null; hours: number | null;
  gate: string; reasons: string[];
}
export interface MeasurementReport {
  id: string; condition: string; startedAt: string; endedAt: string; observedSeconds: number; packets: number;
  stopReason: string | null; ddosWarmupWindows: number; truncated: boolean;
}
export interface ValidationStatus { reports: MeasurementReport[]; sessions: number; ddosWarmupWindows: number; detectors: Record<string, DetectorBenign> }

const pair = (v: unknown): [number | null, number | null] | null =>
  Array.isArray(v) && v.length === 2 && v.every((x) => x === null || typeof x === "number") ? [v[0] as number | null, v[1] as number | null] : null;

export function parseConsent(v: unknown): Consent | null {
  if (!isRec(v)) return null;
  const purpose = oneOf(v.purpose, PURPOSES), state = oneOf(v.state, CONSENT_STATES);
  const condition = v.condition === null ? null : oneOf(v.condition, CONDITIONS);
  const text = ["id", "interface", "scope", "createdAt", "startDeadline", "expiresAt"].map((k) => str(v[k]));
  const nums = ["durationMinutes", "sessionSeconds", "maxSessions", "sessionsUsed"].map((k) => num(v[k]));
  if (!purpose || !state || (v.condition !== null && !condition) || text.some((t) => t === null) || nums.some((n) => n === null)) return null;
  // A benign measurement always declares its traffic condition; a lab window never does.
  if ((purpose === "benign_measurement") !== (condition !== null)) return null;
  const [id, iface, scope, createdAt, startDeadline, expiresAt] = text as string[];
  const [durationMinutes, sessionSeconds, maxSessions, sessionsUsed] = nums as number[];
  return { id: id!, purpose, interface: iface!, durationMinutes: durationMinutes!, condition, scope: scope!, sessionSeconds: sessionSeconds!,
    maxSessions: maxSessions!, sessionsUsed: sessionsUsed!, createdAt: createdAt!, startDeadline: startDeadline!, expiresAt: expiresAt!, state };
}

export function parseCreatedConsent(v: unknown): CreatedConsent | null {
  const c = parseConsent(v);
  const token = isRec(v) ? str(v.token) : null;
  return c && token && token.length >= 20 ? { ...c, token } : null;
}

export function parseConsentList(v: unknown): Consent[] | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseConsent);
  // A listing must never carry a token.
  if (v.items.some((i) => isRec(i) && ("token" in i || "tokenSha256" in i))) return null;
  return items.some((i) => i === null) ? null : items as Consent[];
}

function report(v: unknown): MeasurementReport | null {
  if (!isRec(v)) return null;
  const text = ["id", "condition", "startedAt", "endedAt"].map((k) => str(v[k]));
  const nums = ["observedSeconds", "packets", "ddosWarmupWindows"].map((k) => num(v[k]));
  const stop = v.stopReason === null ? null : str(v.stopReason);
  if (text.some((t) => t === null) || nums.some((n) => n === null) || typeof v.truncated !== "boolean" || (v.stopReason !== null && stop === null)) return null;
  const [id, condition, startedAt, endedAt] = text as string[];
  const [observedSeconds, packets, ddosWarmupWindows] = nums as number[];
  return { id: id!, condition: condition!, startedAt: startedAt!, endedAt: endedAt!, observedSeconds: observedSeconds!, packets: packets!,
    stopReason: stop, ddosWarmupWindows: ddosWarmupWindows!, truncated: v.truncated };
}

function detector(v: unknown): DetectorBenign | null {
  if (!isRec(v) || !isRec(v.benign) || !isRec(v.gateDecision)) return null;
  const b = v.benign, g = v.gateDecision;
  const sessions = num(b.sessions), evaluated = num(b.evaluatedWindows), alarms = num(b.falseAlarms), gate = str(g.supportedGate);
  const reasons = Array.isArray(g.reasons) && g.reasons.every((r) => typeof r === "string") ? g.reasons as string[] : null;
  if (sessions === null || evaluated === null || alarms === null || !gate || !reasons || g.appliesAutomatically !== false) return null;
  return {
    sessions, evaluatedWindows: evaluated, falseAlarms: alarms, effectiveWindows: num(b.effectiveWindows),
    fprInterval95: pair(b.fprInterval95), falseAlarmsPerHour: num(b.falseAlarmsPerHour),
    falseAlarmsPerHourInterval95: pair(b.falseAlarmsPerHourInterval95), hours: num(b.hours), gate, reasons,
  };
}

export function parseValidation(v: unknown): ValidationStatus | null {
  if (!isRec(v) || !Array.isArray(v.reports) || !isRec(v.aggregate) || !isRec(v.aggregate.detectors)) return null;
  const reports = v.reports.map(report);
  const sessions = num(v.aggregate.sessions), warmup = num(v.aggregate.ddosWarmupWindows);
  const detectors: Record<string, DetectorBenign> = {};
  for (const [k, d] of Object.entries(v.aggregate.detectors)) {
    const parsed = detector(d);
    if (!parsed) return null;
    detectors[k] = parsed;
  }
  if (reports.some((r) => r === null) || sessions === null || warmup === null) return null;
  return { reports: reports as MeasurementReport[], sessions, ddosWarmupWindows: warmup, detectors };
}

export interface ConsentDraft { interface: string; purpose: Purpose; durationMinutes: number; condition: Condition | null; scope: string; noRawPcap: boolean }

export const CONSENTS_PATH = "/api/v1/windows/live/consents";
export const listConsents = (request: RequestFn, signal?: AbortSignal) =>
  request(CONSENTS_PATH, signal ? { parse: parseConsentList, signal } : { parse: parseConsentList });
export const createConsent = (request: RequestFn, draft: ConsentDraft) =>
  request(CONSENTS_PATH, { method: "POST", parse: parseCreatedConsent, body: { ...draft, scope: draft.scope.trim() } });
export const revokeConsent = (request: RequestFn, id: string) =>
  request(`${CONSENTS_PATH}/${encodeURIComponent(id)}/revoke`, { method: "POST", body: {}, parse: parseConsent });
export const getValidation = (request: RequestFn, signal?: AbortSignal) =>
  request("/api/v1/windows/validation", signal ? { parse: parseValidation, signal } : { parse: parseValidation });
export const startWithConsent = (request: RequestFn, iface: string, token: string) =>
  request("/api/v1/windows/live/start", { method: "POST", body: { interface: iface, consent: token }, parse: (v: unknown) => (isRec(v) ? v : null) });

export function draftError(d: ConsentDraft): string | null {
  if (!d.interface) return "interface";
  if (!Number.isInteger(d.durationMinutes) || d.durationMinutes < 1 || d.durationMinutes > MAX_MINUTES[d.purpose]) return "duration";
  if (d.purpose === "benign_measurement" && !d.condition) return "condition";
  if (!d.scope.trim() || d.scope.trim().length > 200) return "scope";
  if (!d.noRawPcap) return "noRawPcap";
  return null;
}
