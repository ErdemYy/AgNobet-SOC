/**
 * Live IDS alert client for the local Windows API (`/api/v1/windows/ids`).
 *
 * Every value shown comes from the API. Parsers reject malformed or inconsistent payloads
 * (for example a synthetic alert, or a source other than `live` / `lab_live` / `offline_replay`), so the UI
 * shows an error state rather than a fabricated alarm.
 */
import type { RequestFn } from "./api";
import { bool, isRec, num, oneOf, str } from "./validate";

/** `lab_live`: real packets from the isolated virtual lab capture (no physical network). Never counted as live. */
export const ALERT_SOURCES = ["live", "lab_live", "offline_replay"] as const;
export const ALERT_STATUSES = ["new", "acknowledged", "false_positive", "closed"] as const;
export const GATES = ["research_only", "shadow_ready", "live_candidate", "live_verified", "blocked"] as const;
export const ALERT_SEVERITIES = ["info", "low", "medium", "high", "critical"] as const;
export const REPLAY_CASES = ["portscan", "dos", "ddos"] as const;
export const NEXT_STATUSES: Record<AlertStatus, readonly AlertStatus[]> = {
  new: ["acknowledged", "false_positive", "closed"],
  acknowledged: ["false_positive", "closed"],
  false_positive: [],
  closed: [],
};

export type AlertSource = (typeof ALERT_SOURCES)[number];
export type AlertStatus = (typeof ALERT_STATUSES)[number];
export type Gate = (typeof GATES)[number];
export type AlertSeverity = (typeof ALERT_SEVERITIES)[number];
export type ReplayCase = (typeof REPLAY_CASES)[number];

export interface Bilingual { en: string; tr: string }
export interface AlertCondition { metric: string; operator: string; threshold: number; observed: number; met: boolean }
export interface EvidenceSample {
  index: number; time: string; source: string; destination: string;
  sourcePort: number | null; destinationPort: number | null; protocol: string; tcpFlags: number | null;
}
export interface DataQuality {
  status: "ok" | "degraded"; flags: string[]; incompleteTransportRatio: number;
  timestampRegressions: number; capacityEvents: number; snaplenBytes: number;
}
export interface AlertHistory { status: AlertStatus; at: string; actorType: string; actor: { id: string; display_name: string } | null; reason: string | null }
export interface LiveAlert {
  id: string; source: AlertSource; detector: string; detectorVersion: string; gate: Gate; liveVerified: boolean;
  category: string; attackType: string; rule: string; severity: AlertSeverity; confidence: number; mitre: string[];
  firstSeen: string; lastSeen: string; window: { start: string; end: string; seconds: number };
  sourceEndpoint: string; destinationEndpoint: string | null; destinationPort: number | null;
  metrics: Record<string, string | number | boolean>; conditions: AlertCondition[]; reason: Bilingual;
  dataQuality: DataQuality; evidence: { windowSha256: string; inputSha256?: string; captureSession?: string; samples: EvidenceSample[] };
  evidenceRefs: string[]; dedupKey: string; occurrences: number; status: AlertStatus; version: number;
  createdAt: string; updatedAt: string; incidentId: string | null; history: AlertHistory[];
}
export interface AlertPage { items: LiveAlert[]; total: number }
export interface DetectorSpec {
  id: string; kind: string; version: string; category: string; attackType: string; gate: Gate; liveAlert: boolean;
  observability: string; falsePositiveRisk: string; acceptance: { basis: string; criteria: string; liveVerified: boolean };
}
export interface SourceCounts {
  total: number; open: number; byStatus: Record<AlertStatus, number>; decisions: Record<string, number>; lastAlertAt: string | null;
}
export interface ShadowObservation {
  id: string; decision: "shadow" | "abstained"; source: AlertSource; detector: string; gate: Gate; rule: string;
  attackType: string; severity: AlertSeverity; firstSeen: string; lastSeen: string; sourceEndpoint: string;
  destinationEndpoint: string | null; destinationPort: number | null; reason: Bilingual; occurrences: number; liveAlert: false;
}
export interface PipelineStatus {
  /** Which capture fed the pipeline; `lab_live` is the isolated virtual lab, never a physical capture. */
  source: AlertSource | null;
  packets: number; parsed: number; incompleteTransportHeaders: number; timestampRegressions: number;
  capacityEvents: number; stateItems: number; stateBudget: number; signals: number;
}
export interface ReplayResult {
  source: "offline_replay"; case: ReplayCase; id: string; time: string; signals: number;
  decisions: Record<string, number>; alertIds: string[]; incidentIds: string[]; liveCounted: false; elapsedMs: number;
  pipeline: PipelineStatus;
}
export interface IdsStatus {
  detectors: DetectorSpec[];
  counts: Record<AlertSource, SourceCounts>;
  shadow: ShadowObservation[];
  policy: { cooldownSeconds: number; ratePerDetector: number; rateGlobal: number; rateWindowSeconds: number };
  liveCapture: { state: string; pipeline: PipelineStatus | null };
  lastReplay: ReplayResult | null;
  engines: { suricata: Gate; zeek: Gate };
  /** Phase 4J-R: false for a case whose CIC-IDS2017 excerpt is not distributed. Older APIs omit it (all runnable). */
  replayAvailable: Record<ReplayCase, boolean>;
}

const strings = (v: unknown): string[] | null => Array.isArray(v) && v.every((x) => typeof x === "string") ? v as string[] : null;
const nul = <T>(v: unknown, parse: (x: unknown) => T | null): T | null | undefined => v === null ? null : (parse(v) ?? undefined);

function bilingual(v: unknown): Bilingual | null {
  if (!isRec(v)) return null;
  const en = str(v.en), tr = str(v.tr);
  return en !== null && tr !== null ? { en, tr } : null;
}

function quality(v: unknown): DataQuality | null {
  if (!isRec(v)) return null;
  const status = oneOf(v.status, ["ok", "degraded"] as const);
  const flags = strings(v.flags);
  const nums = ["incompleteTransportRatio", "timestampRegressions", "capacityEvents", "snaplenBytes"].map((k) => num(v[k]));
  if (!status || !flags || nums.some((n) => n === null)) return null;
  // A degraded window always names why; an ok window never carries a flag.
  if ((status === "degraded") !== (flags.length > 0)) return null;
  const [ratio, regressions, capacity, snaplen] = nums as number[];
  return { status, flags, incompleteTransportRatio: ratio!, timestampRegressions: regressions!, capacityEvents: capacity!, snaplenBytes: snaplen! };
}

function sample(v: unknown): EvidenceSample | null {
  if (!isRec(v)) return null;
  const index = num(v.index), time = str(v.time), source = str(v.source), destination = str(v.destination), protocol = str(v.protocol);
  const sp = nul(v.sourcePort, num), dp = nul(v.destinationPort, num), flags = nul(v.tcpFlags, num);
  if (index === null || !time || !source || !destination || !protocol || sp === undefined || dp === undefined || flags === undefined) return null;
  return { index, time, source, destination, sourcePort: sp, destinationPort: dp, protocol, tcpFlags: flags };
}

function conditionOf(v: unknown): AlertCondition | null {
  if (!isRec(v)) return null;
  const metric = str(v.metric), operator = str(v.operator), threshold = num(v.threshold), observed = num(v.observed), met = bool(v.met);
  return metric && operator && threshold !== null && observed !== null && met !== null ? { metric, operator, threshold, observed, met } : null;
}

function history(v: unknown): AlertHistory | null {
  if (!isRec(v)) return null;
  const status = oneOf(v.status, ALERT_STATUSES), at = str(v.at), actorType = str(v.actorType), reason = nul(v.reason, str);
  const actor = v.actor === null ? null : isRec(v.actor) && str(v.actor.id) && str(v.actor.display_name)
    ? { id: str(v.actor.id)!, display_name: str(v.actor.display_name)! } : undefined;
  if (!status || !at || !actorType || reason === undefined || actor === undefined) return null;
  return { status, at, actorType, actor, reason };
}

export function parseAlert(v: unknown): LiveAlert | null {
  if (!isRec(v) || !isRec(v.window) || !isRec(v.evidence) || !isRec(v.metrics)) return null;
  // Alerts are never synthetic and never shadow observations.
  if (v.isSynthetic !== false || v.shadowMode !== false) return null;
  const source = oneOf(v.source, ALERT_SOURCES), status = oneOf(v.status, ALERT_STATUSES), gate = oneOf(v.gate, GATES);
  const severity = oneOf(v.severity, ALERT_SEVERITIES);
  const text = ["id", "detector", "detectorVersion", "category", "attackType", "rule", "firstSeen", "lastSeen",
    "sourceEndpoint", "dedupKey", "createdAt", "updatedAt"].map((k) => str(v[k]));
  const nums = ["confidence", "occurrences", "version"].map((k) => num(v[k]));
  const liveVerified = bool(v.liveVerified);
  const mitre = strings(v.mitre), refs = strings(v.evidenceRefs);
  const dst = nul(v.destinationEndpoint, str), port = nul(v.destinationPort, num), incident = nul(v.incidentId, str);
  const reason = bilingual(v.reason), dq = quality(v.dataQuality);
  const conditions = Array.isArray(v.conditions) ? v.conditions.map(conditionOf) : null;
  const hist = Array.isArray(v.history) ? v.history.map(history) : null;
  const w = v.window, ws = str(w.start), we = str(w.end), wsec = num(w.seconds);
  const sha = str(v.evidence.windowSha256);
  const samples = Array.isArray(v.evidence.samples) ? v.evidence.samples.map(sample) : null;
  if (!source || !status || !gate || !severity || liveVerified === null || !mitre || !refs || !reason || !dq) return null;
  if (text.some((t) => t === null) || nums.some((n) => n === null) || dst === undefined || port === undefined || incident === undefined) return null;
  if (!conditions || conditions.some((c) => c === null) || !hist || hist.some((h) => h === null) || !ws || !we || wsec === null) return null;
  if (!sha || !/^[0-9a-f]{64}$/.test(sha) || !samples || samples.some((s) => s === null)) return null;
  // Only detectors whose gate admits live alerts may raise one; live_verified must agree with the gate.
  if (gate !== "live_candidate" && gate !== "live_verified") return null;
  if (liveVerified !== (gate === "live_verified")) return null;
  const metrics: Record<string, string | number | boolean> = {};
  for (const [k, val] of Object.entries(v.metrics)) {
    if (typeof val === "string" || typeof val === "number" || typeof val === "boolean") metrics[k] = val;
  }
  const [id, detector, detectorVersion, category, attackType, rule, firstSeen, lastSeen, sourceEndpoint, dedupKey, createdAt, updatedAt] = text as string[];
  const [confidence, occurrences, version] = nums as number[];
  return {
    id: id!, source, detector: detector!, detectorVersion: detectorVersion!, gate, liveVerified, category: category!,
    attackType: attackType!, rule: rule!, severity, confidence: confidence!, mitre, firstSeen: firstSeen!, lastSeen: lastSeen!,
    window: { start: ws, end: we, seconds: wsec }, sourceEndpoint: sourceEndpoint!, destinationEndpoint: dst,
    destinationPort: port, metrics, conditions: conditions as AlertCondition[], reason, dataQuality: dq,
    evidence: {
      windowSha256: sha, samples: samples as EvidenceSample[],
      ...(typeof v.evidence.inputSha256 === "string" ? { inputSha256: v.evidence.inputSha256 } : {}),
      ...(typeof v.evidence.captureSession === "string" ? { captureSession: v.evidence.captureSession } : {}),
    },
    evidenceRefs: refs, dedupKey: dedupKey!, occurrences: occurrences!, status, version: version!,
    createdAt: createdAt!, updatedAt: updatedAt!, incidentId: incident, history: hist as AlertHistory[],
  };
}

export function parseAlertPage(v: unknown): AlertPage | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseAlert);
  const total = num(v.total);
  return total !== null && !items.some((i) => i === null) ? { items: items as LiveAlert[], total } : null;
}

function detector(v: unknown): DetectorSpec | null {
  if (!isRec(v) || !isRec(v.acceptance)) return null;
  const gate = oneOf(v.gate, GATES), liveAlert = bool(v.liveAlert), verified = bool(v.acceptance.liveVerified);
  const text = ["id", "kind", "version", "category", "attackType", "observability", "falsePositiveRisk"].map((k) => str(v[k]));
  const basis = str(v.acceptance.basis), criteria = str(v.acceptance.criteria);
  if (!gate || liveAlert === null || verified === null || text.some((t) => t === null) || !basis || !criteria) return null;
  if (liveAlert && gate !== "live_candidate" && gate !== "live_verified") return null;
  const [id, kind, version, category, attackType, observability, falsePositiveRisk] = text as string[];
  return { id: id!, kind: kind!, version: version!, category: category!, attackType: attackType!, gate, liveAlert,
    observability: observability!, falsePositiveRisk: falsePositiveRisk!, acceptance: { basis, criteria, liveVerified: verified } };
}

const EMPTY_COUNTS: SourceCounts = { total: 0, open: 0, byStatus: { new: 0, acknowledged: 0, false_positive: 0, closed: 0 }, decisions: {}, lastAlertAt: null };

function counts(v: unknown): SourceCounts | null {
  if (!isRec(v) || !isRec(v.byStatus) || !isRec(v.decisions)) return null;
  const total = num(v.total), open = num(v.open), last = nul(v.lastAlertAt, str);
  const byStatus = {} as Record<AlertStatus, number>;
  for (const s of ALERT_STATUSES) {
    const n = num(v.byStatus[s]);
    if (n === null) return null;
    byStatus[s] = n;
  }
  const decisions: Record<string, number> = {};
  for (const [k, n] of Object.entries(v.decisions)) if (typeof n === "number") decisions[k] = n;
  return total !== null && open !== null && last !== undefined ? { total, open, byStatus, decisions, lastAlertAt: last } : null;
}

function shadow(v: unknown): ShadowObservation | null {
  if (!isRec(v) || v.liveAlert !== false) return null;
  const decision = oneOf(v.decision, ["shadow", "abstained"] as const), source = oneOf(v.source, ALERT_SOURCES);
  const gate = oneOf(v.gate, GATES), severity = oneOf(v.severity, ALERT_SEVERITIES), reason = bilingual(v.reason);
  const text = ["id", "detector", "rule", "attackType", "firstSeen", "lastSeen", "sourceEndpoint"].map((k) => str(v[k]));
  const dst = nul(v.destinationEndpoint, str), port = nul(v.destinationPort, num), occurrences = num(v.occurrences);
  if (!decision || !source || !gate || !severity || !reason || text.some((t) => t === null) || dst === undefined || port === undefined || occurrences === null) return null;
  const [id, det, rule, attackType, firstSeen, lastSeen, sourceEndpoint] = text as string[];
  return { id: id!, decision, source, detector: det!, gate, rule: rule!, attackType: attackType!, severity, firstSeen: firstSeen!,
    lastSeen: lastSeen!, sourceEndpoint: sourceEndpoint!, destinationEndpoint: dst, destinationPort: port, reason, occurrences, liveAlert: false };
}

function pipeline(v: unknown): PipelineStatus | null {
  if (!isRec(v)) return null;
  const keys = ["packets", "parsed", "incompleteTransportHeaders", "timestampRegressions", "capacityEvents", "stateItems", "stateBudget", "signals"] as const;
  const out = { source: oneOf(v.source, ALERT_SOURCES) ?? null } as PipelineStatus;
  for (const k of keys) {
    const n = num(v[k]);
    if (n === null) return null;
    out[k] = n;
  }
  return out;
}

export function parseReplayResult(v: unknown): ReplayResult | null {
  if (!isRec(v) || v.source !== "offline_replay" || v.liveCounted !== false || !isRec(v.decisions)) return null;
  const replayCase = oneOf(v.case, REPLAY_CASES), id = str(v.id), time = str(v.time), signals = num(v.signals), elapsed = num(v.elapsedMs);
  const alertIds = strings(v.alertIds), incidentIds = strings(v.incidentIds), pipe = pipeline(v.pipeline);
  if (!replayCase || !id || !time || signals === null || elapsed === null || !alertIds || !incidentIds || !pipe) return null;
  const decisions: Record<string, number> = {};
  for (const [k, n] of Object.entries(v.decisions)) if (typeof n === "number") decisions[k] = n;
  return { source: "offline_replay", case: replayCase, id, time, signals, decisions, alertIds, incidentIds, liveCounted: false, elapsedMs: elapsed, pipeline: pipe };
}

export function parseIdsStatus(v: unknown): IdsStatus | null {
  if (!isRec(v) || !Array.isArray(v.detectors) || !isRec(v.engine) || !isRec(v.engine.alerts) || !isRec(v.engine.policy)) return null;
  if (!Array.isArray(v.engine.shadowObservations) || !isRec(v.liveCapture) || !isRec(v.engines)) return null;
  const detectors = v.detectors.map(detector);
  const live = counts(v.engine.alerts.live), replay = counts(v.engine.alerts.offline_replay);
  // Older APIs have no virtual lab source; its counters then read as empty.
  const lab = v.engine.alerts.lab_live === undefined ? EMPTY_COUNTS : counts(v.engine.alerts.lab_live);
  const shadows = v.engine.shadowObservations.map(shadow);
  const p = v.engine.policy;
  const policy = { cooldownSeconds: num(p.cooldownSeconds), ratePerDetector: num(p.ratePerDetector), rateGlobal: num(p.rateGlobal), rateWindowSeconds: num(p.rateWindowSeconds) };
  const state = str(v.liveCapture.state);
  const pipe = v.liveCapture.pipeline === null ? null : pipeline(v.liveCapture.pipeline);
  const last = v.lastReplay === null ? null : parseReplayResult(v.lastReplay);
  const suricata = oneOf(v.engines.suricata, GATES), zeek = oneOf(v.engines.zeek, GATES);
  if (detectors.some((d) => d === null) || !live || !replay || !lab || shadows.some((s) => s === null) || Object.values(policy).some((n) => n === null)) return null;
  if (!state || (v.liveCapture.pipeline !== null && !pipe) || (v.lastReplay !== null && !last) || !suricata || !zeek) return null;
  const availability = v.replayAvailable;
  if (availability !== undefined && (!isRec(availability) || !REPLAY_CASES.every((c) => typeof availability[c] === "boolean"))) return null;
  const replayAvailable = Object.fromEntries(REPLAY_CASES.map((c) => [c, availability === undefined ? true : availability[c] === true])) as Record<ReplayCase, boolean>;
  return {
    detectors: detectors as DetectorSpec[], counts: { live, lab_live: lab, offline_replay: replay }, shadow: shadows as ShadowObservation[],
    policy: policy as IdsStatus["policy"], liveCapture: { state, pipeline: pipe ?? null }, lastReplay: last ?? null,
    engines: { suricata, zeek }, replayAvailable,
  };
}

export const IDS_PATH = "/api/v1/windows/ids";
export const getIdsStatus = (request: RequestFn, signal?: AbortSignal) =>
  request(IDS_PATH, signal ? { parse: parseIdsStatus, signal } : { parse: parseIdsStatus });
export const listAlerts = (request: RequestFn, source: AlertSource, signal?: AbortSignal) =>
  request(`${IDS_PATH}/alerts?source=${source}&limit=100`, signal ? { parse: parseAlertPage, signal } : { parse: parseAlertPage });
export const setAlertStatus = (request: RequestFn, id: string, status: AlertStatus, expectedVersion: number, reason: string) =>
  request(`${IDS_PATH}/alerts/${encodeURIComponent(id)}/status`, {
    method: "POST", parse: parseAlert,
    body: { status, expected_version: expectedVersion, ...(reason.trim() ? { reason: reason.trim() } : {}) },
  });
export const runIdsReplay = (request: RequestFn, replayCase: ReplayCase) =>
  request(`${IDS_PATH}/replay`, { method: "POST", body: { case: replayCase }, parse: parseReplayResult });

/** New live alerts since the previous poll (replay alerts never notify). */
export function freshLiveAlerts(previous: ReadonlySet<string> | null, items: readonly LiveAlert[]): LiveAlert[] {
  if (previous === null) return [];
  return items.filter((a) => a.source === "live" && a.status === "new" && !previous.has(a.id));
}
