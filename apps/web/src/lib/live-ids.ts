/**
 * Live IDS alert client for the local Windows API (`/api/v1/windows/ids`).
 *
 * Every value shown comes from the API. Parsers reject malformed or inconsistent payloads
 * (for example a synthetic alert, or a source other than `live` / `lab_live` / `offline_replay`), so the UI
 * shows an error state rather than a fabricated alarm.
 */
import type { RequestFn } from "./api";
import { bool, isRec, num, oneOf, str } from "./validate";
import { parseAlertLatency, parseStamp, type AlertLatency, type ClockStamp } from "./latency";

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
  /** DETECT-02A, optional and additive: older engines and stored alerts omit it. */
  classification?: FloodClassification;
  /** DETECT-02A.2: decision and store stamps (live and lab captures only). */
  latency?: AlertLatency;
  /** DETECT-03B: what was seen of the replies in this alert's window. No rule reads it. */
  replyObservation?: ReplyObservation;
}
export const REPLY_REASONS = ["window_incomplete", "capacity", "no_attempt", "reverse_direction_not_seen", "no_evaluable_attempt"] as const;
export type ReplyReason = (typeof REPLY_REASONS)[number];
/** `agnobet-reply-observation-v1`: counts of distinct TCP connection attempts; the ratio is null with a reason when unknown. */
export interface ReplyObservation {
  schema: "agnobet-reply-observation-v1"; direction: "outbound" | "inbound" | "internal" | "unknown";
  windowSeconds: number; synPackets: number; attempts: number | null; repeatedSyn: number | null; evaluable: number | null;
  replied: number | null; accepted: number | null; refused: number | null; completed: number | null; peerData: number | null;
  replyShare: number | null; unavailable: ReplyReason | null;
}
/** `agnobet-flood-classification-v1`: what a flood rule saw, kept apart from what is verified. */
export interface FloodClassification {
  schema: "agnobet-flood-classification-v1"; candidate: string; legacyAttackType: string;
  evidenceQuality: "sufficient" | "insufficient"; evidenceFlags: string[]; visibleSources: number | null;
  independentSources: number | null; sourceAttribution: "unverified" | "verified"; verifiedClass: string | null; displayClass: string;
}
export interface AlertPage { items: LiveAlert[]; total: number; timing?: ClockStamp }

/** Flood rules count visible addresses, which never prove independent senders (NAT, spoofing). */
const FLOOD_DETECTORS = new Set(["single_source_flood", "distributed_flood", "udp_icmp_flood"]);
export interface FloodEvidence { sourcesUnverified: boolean; evidenceInsufficient: boolean }
/**
 * Display-only honesty for flood alerts; the alert payload and API contract are unchanged.
 * Sources count as verified only when the engine says so explicitly, and a degraded window is
 * shown as insufficient evidence rather than as a firm count.
 */
export function floodEvidence(a: Pick<LiveAlert, "detector" | "metrics" | "dataQuality" | "classification">): FloodEvidence | null {
  if (!FLOOD_DETECTORS.has(a.detector)) return null;
  const c = a.classification;
  // A verified class needs both an explicit class and verified attribution; anything else stays a candidate.
  const verified = c ? c.verifiedClass !== null && c.sourceAttribution === "verified" : a.metrics.independentSourcesVerified === true;
  return {
    sourcesUnverified: !verified,
    evidenceInsufficient: a.dataQuality.status !== "ok" || c?.evidenceQuality === "insufficient",
  };
}

/** Parse the optional classification; a malformed one is dropped (display falls back to the safe default). */
export function parseClassification(v: unknown): FloodClassification | undefined {
  if (!isRec(v) || v.schema !== "agnobet-flood-classification-v1") return undefined;
  const flags = strings(v.evidenceFlags);
  const count = (x: unknown) => (x === null ? null : typeof x === "number" && Number.isInteger(x) && x >= 0 ? x : undefined);
  const visible = count(v.visibleSources), independent = count(v.independentSources);
  const quality = v.evidenceQuality === "sufficient" || v.evidenceQuality === "insufficient" ? v.evidenceQuality : null;
  const attribution = v.sourceAttribution === "unverified" || v.sourceAttribution === "verified" ? v.sourceAttribution : null;
  const verifiedClass = v.verifiedClass === null ? null : str(v.verifiedClass);
  const text = [v.candidate, v.legacyAttackType, v.displayClass].map(str);
  if (!flags || visible === undefined || independent === undefined || !quality || !attribution || verifiedClass === undefined) return undefined;
  if (v.verifiedClass !== null && verifiedClass === null) return undefined;
  if (text.some((t) => t === null)) return undefined;
  const [candidate, legacyAttackType, displayClass] = text as string[];
  return { schema: "agnobet-flood-classification-v1", candidate: candidate!, legacyAttackType: legacyAttackType!, evidenceQuality: quality,
    evidenceFlags: flags, visibleSources: visible, independentSources: independent, sourceAttribution: attribution,
    verifiedClass, displayClass: displayClass! };
}
/** Optional block: a malformed or self-contradicting one is dropped, never repaired. */
export function parseReplyObservation(v: unknown): ReplyObservation | undefined {
  if (!isRec(v) || v.schema !== "agnobet-reply-observation-v1" || v.protocol !== "TCP" || v.usedInDecision !== false) return undefined;
  const count = (x: unknown) => (x === null ? null : typeof x === "number" && Number.isInteger(x) && x >= 0 ? x : undefined);
  const direction = oneOf(v.direction, ["outbound", "inbound", "internal", "unknown"] as const);
  const windowSeconds = num(v.windowSeconds), syn = count(v.synPackets), share = v.replyShare === null ? null : num(v.replyShare);
  const why = v.unavailable === null ? null : oneOf(v.unavailable, REPLY_REASONS) ?? undefined;
  const [attempts, repeatedSyn, evaluable, replied, accepted, refused, completed, peerData] =
    [v.attempts, v.repeatedSyn, v.evaluable, v.replied, v.accepted, v.refused, v.completed, v.peerData].map(count);
  if (!direction || !windowSeconds || typeof syn !== "number" || why === undefined || attempts === undefined || repeatedSyn === undefined
    || evaluable === undefined || replied === undefined || accepted === undefined || refused === undefined
    || completed === undefined || peerData === undefined) return undefined;
  if (why === null) {
    // A share is shown only with a consistent numerator and denominator.
    if (replied === null || accepted === null || refused === null || completed === null || peerData === null || attempts === null || !evaluable) return undefined;
    if (evaluable > attempts || replied > evaluable || accepted + refused !== replied || completed > accepted || peerData > completed) return undefined;
    if (share === null || Math.abs(share - replied / evaluable) > 0.001) return undefined;
  } else if (share !== null || replied !== null) return undefined;
  return { schema: "agnobet-reply-observation-v1", direction, windowSeconds, synPackets: syn, attempts, repeatedSyn, evaluable,
    replied, accepted, refused, completed, peerData, replyShare: share, unavailable: why };
}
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
  /** null when the API does not report detectors separately (older versions) or in a form this client does not know. */
  detectors: DetectorHealth[] | null;
}
/** What one detector saw, lost and could not judge in this capture. Counters only: they say nothing about accuracy. */
export interface DetectorHealth {
  id: string; capacityEvents: number; losses: Record<string, number>; detailLimits: Record<string, number>;
  /** Tracked records; null for a detector whose table is not part of the shared budget. */
  stateItems: number | null;
  /** The detector's own table: null when it has none, undefined when the API does not report it. */
  ownTable: { items: number; limit: number } | null | undefined;
  /** The API sent the table, but not in a readable form: unknown, which is not the same as not measured. */
  ownTableUnreadable: boolean;
  windows: number; degradedWindows: number;
  /** Candidates that were not allowed to alert. */
  abstained: number;
  /** UI-02A fields: undefined when the API is older and does not report them. */
  degradedReasons: Record<string, number> | undefined;
  warmup: { requiredSeconds: number; observedSeconds: number } | null | undefined;
  lastWindowAt: string | null | undefined; lastReliableWindowAt: string | null | undefined;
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
  const classification = parseClassification(v.classification);
  const latency = parseAlertLatency(v.latency);
  const replyObservation = parseReplyObservation(v.replyObservation);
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
    ...(classification ? { classification } : {}),
    ...(latency ? { latency } : {}),
    ...(replyObservation ? { replyObservation } : {}),
  };
}

export function parseAlertPage(v: unknown): AlertPage | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseAlert);
  const total = num(v.total);
  const timing = parseStamp(v.timing);
  return total !== null && !items.some((i) => i === null) ? { items: items as LiveAlert[], total, ...(timing ? { timing } : {}) } : null;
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
  out.detectors = detectorHealth(v.detectors);
  return out;
}

const count = (v: unknown): number | null => typeof v === "number" && Number.isSafeInteger(v) && v >= 0 ? v : null;
function tally(v: unknown): Record<string, number> | null {
  if (!isRec(v)) return null;
  return Object.values(v).every((n) => count(n) !== null) ? v as Record<string, number> : null;
}
const optionalTime = (v: unknown): string | null | undefined =>
  v === null ? null : typeof v === "string" && Number.isFinite(Date.parse(v)) ? v : undefined;

/** All or nothing: one unreadable detector makes the whole block unknown, never a partial list that looks complete. */
export function detectorHealth(v: unknown): DetectorHealth[] | null {
  if (!isRec(v) || v.schema !== "agnobet-detector-capacity-v1" || !isRec(v.items)) return null;
  const rows: DetectorHealth[] = [];
  for (const [id, d] of Object.entries(v.items)) {
    if (!isRec(d)) return null;
    const [capacityEvents, windows, degradedWindows, degradedSignals] =
      [d.capacityEvents, d.windows, d.degradedWindows, d.degradedSignals].map(count);
    const losses = tally(d.losses), detailLimits = tally(d.detailLimits), withheld = tally(d.withheld);
    const stateItems = d.stateItems === null ? null : count(d.stateItems) ?? undefined;
    if (capacityEvents == null || windows == null || degradedWindows == null || degradedSignals == null
      || !losses || !detailLimits || !withheld || stateItems === undefined) return null;
    const own = isRec(d.ownTable) ? { items: count(d.ownTable.items), limit: count(d.ownTable.limit) } : null;
    const w = isRec(d.warmup) ? { requiredSeconds: num(d.warmup.requiredSeconds), observedSeconds: num(d.warmup.observedSeconds) } : null;
    rows.push({
      id, capacityEvents, losses, detailLimits, stateItems,
      ownTable: d.ownTable === null ? null : own && own.items != null && own.limit ? { items: own.items, limit: own.limit } : undefined,
      ownTableUnreadable: d.ownTable != null && !(own && own.items != null && own.limit),
      windows, degradedWindows,
      abstained: degradedSignals + Object.values(withheld).reduce((a, b) => a + b, 0),
      degradedReasons: tally(d.degradedReasons) ?? undefined,
      warmup: d.warmup === null ? null : w && w.requiredSeconds !== null && w.observedSeconds !== null
        ? { requiredSeconds: w.requiredSeconds, observedSeconds: w.observedSeconds } : undefined,
      lastWindowAt: optionalTime(d.lastWindowAt), lastReliableWindowAt: optionalTime(d.lastReliableWindowAt),
    });
  }
  return rows;
}

export type DetectorState = "loss" | "warming" | "waiting" | "first" | "limited" | "ok";
/** Records the detector holds now; null when this API does not say. */
export const trackedRecords = (d: DetectorHealth): number | null => d.stateItems ?? d.ownTable?.items ?? null;
/** One state per detector, most serious first. A loss stays visible for the whole session: its evidence is gone. */
export function detectorState(d: DetectorHealth): DetectorState {
  if (d.capacityEvents > 0) return "loss";
  const reasons = Object.keys(d.degradedReasons ?? {});
  const lastWasPoor = d.lastWindowAt === undefined ? d.degradedWindows > 0 : d.lastWindowAt !== d.lastReliableWindowAt;
  if (d.warmup && (d.warmup.observedSeconds < d.warmup.requiredSeconds
    || (lastWasPoor && reasons.every((r) => r === "conversation_history_warmup")))) return "warming";
  // Keeping records is not yet an evaluation: that needs a completed window. Unknown occupancy claims neither.
  if (d.windows === 0) return trackedRecords(d) === 0 ? "waiting" : "first";
  return lastWasPoor ? "limited" : "ok";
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
