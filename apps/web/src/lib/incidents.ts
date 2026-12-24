/**
 * Incident case-management API client (Phase 2C).
 *
 * An incident is an investigation case built from correlated detection
 * signals, never proof of compromise. Every value shown in the UI comes from
 * these responses; nothing is computed or invented client-side. Parsers are
 * strict: a malformed response is rejected (null) so a broken API shows an
 * error state instead of partial or fabricated data.
 *
 * Mutations go through the session `request` function, which attaches the
 * CSRF token. Every state-changing call names the `expected_version` it was
 * based on; the server answers 409 `incident_conflict` when it is stale.
 */
import { alertTitle, caseSummary } from "@/i18n/alert-names";
import type { ApiFailure, RequestFn } from "./api";
import { DETECTOR_IDS, OPTIONAL_ORIGINS, SEVERITIES, SIGNAL_ORIGINS, type DetectorId, type Severity, type SignalOrigin } from "./detections";
import { bool, isRec, num, oneOf, str, type Rec } from "./validate";
import { utcInputToIso } from "./utc-range";

export { DETECTOR_IDS, SEVERITIES, SIGNAL_ORIGINS };
export type { DetectorId, Severity, SignalOrigin };

export const STATUSES = ["new", "triaged", "investigating", "resolved", "closed"] as const;
export const OPEN_STATUSES = ["new", "triaged", "investigating"] as const;
export const DISPOSITIONS = ["true_positive", "false_positive", "benign_authorized", "inconclusive"] as const;
export const RULE_IDS = [
  "recon_to_ssh",
  "recon_to_suspicious_comm",
  "ssh_to_beacon",
  "dns_tunnel_to_outbound",
  "dga_to_beacon",
  "repeated_activity",
] as const;
export const SORT_KEYS = ["last_observed_at", "risk_score", "severity", "created_at", "updated_at"] as const;
export const SIGNAL_ROLES = ["seed", "member", "repeat", "duplicate"] as const;
export const ENTITY_ROLES = ["actor", "target", "destination", "domain"] as const;
export const TIME_BASES = ["event", "processing", "analyst"] as const;
export const PAGE_SIZE = 25;
export const NOTE_MAX = 4000;
export const REASON_MAX = 1000;

export type Status = (typeof STATUSES)[number];
export type Disposition = (typeof DISPOSITIONS)[number];
export type RuleId = (typeof RULE_IDS)[number];
export type SortKey = (typeof SORT_KEYS)[number];
export type SignalRole = (typeof SIGNAL_ROLES)[number];
export type EntityRole = (typeof ENTITY_ROLES)[number];
export type TimeBasis = (typeof TIME_BASES)[number];

export interface UserRef {
  id: string;
  display_name: string;
  role: string;
}

export interface IncidentItem {
  id: string;
  title_en: string;
  title_tr: string;
  status: Status;
  severity: Severity;
  computed_severity: Severity;
  severity_overridden: boolean;
  risk_score: number;
  evidence_strength: number;
  score_basis: "heuristic";
  rule_id: string;
  rules: string[];
  detectors: string[];
  anchor_ip: string;
  first_observed_at: string;
  last_observed_at: string;
  created_at: string;
  updated_at: string;
  assignee: UserRef | null;
  signal_count: number;
  disposition: Disposition | null;
  mitre_techniques: string[];
  origin: SignalOrigin;
  is_synthetic: boolean;
  version: number;
}

export interface IncidentPage {
  items: IncidentItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface RecentChange {
  incident_id: string;
  title_en: string;
  title_tr: string;
  action: string;
  actor_type: string;
  occurred_at: string;
}

export interface Summary {
  total: number;
  open: number;
  by_status: Record<Status, number>;
  by_severity: Record<Severity, number>;
  open_by_severity: Record<Severity, number>;
  by_origin: Record<SignalOrigin, number>;
  assigned_to_me: number;
  unassigned_open: number;
  recent_changes: RecentChange[];
  correlator: { state: "active" | "idle" | "never_run"; last_heartbeat_at: string | null; config_version: string | null };
}

export interface ScoreComponent {
  id: string;
  points: number;
  max: number;
  inputs: Record<string, string | number | boolean>;
}

export interface ScoreBreakdown {
  model: string;
  components: ScoreComponent[];
  raw: number;
  entity_factor: number;
  anchor_internal: boolean;
  score: number;
  severity: Severity;
  bands: Record<"low" | "medium" | "high" | "critical", number>;
  signals: { signal_id: string; role: string; independence: number; counted: boolean }[];
  basis: "heuristic";
}

export interface Entity {
  kind: string;
  value: string;
  role: EntityRole;
}

export interface MemberSignal {
  id: string;
  detector: string;
  rule: string;
  title_en: string;
  title_tr: string;
  severity: Severity;
  confidence: number;
  src_ip: string;
  dst_ip: string | null;
  dst_port: number | null;
  domain: string | null;
  first_observed_at: string;
  last_observed_at: string;
  detected_at: string;
  evidence_count: number;
  mitre_techniques: string[];
  role: SignalRole;
  rule_id: string | null;
  relation: string | null;
  partner_signal_id: string | null;
  duplicate_of: string | null;
  independence: number;
  attached_at: string;
}

export interface Allowed {
  transitions: Status[];
  resolve_requires_disposition: boolean;
  assign: "any" | "claim" | "release" | null;
  disposition: boolean;
  severity: boolean;
  note: boolean;
}

export interface IncidentDetail extends IncidentItem {
  summary_en: string;
  summary_tr: string;
  rule_version: string;
  config_version: string;
  score_breakdown: ScoreBreakdown;
  severity_override: Severity | null;
  entities: Entity[];
  signals: MemberSignal[];
  duplicate_count: number;
  related_incident_id: string | null;
  disposition_by: UserRef | null;
  disposition_at: string | null;
  closure_reason: string | null;
  resolved_at: string | null;
  closed_at: string | null;
  allowed: Allowed;
}

export interface TimelineEntry {
  kind: string;
  time: string;
  time_basis: TimeBasis;
  end_time: string | null;
  actor: UserRef | null;
  actor_type: string | null;
  signal_id: string | null;
  from_status: string | null;
  to_status: string | null;
  version: number | null;
  details: Rec;
  note_id: string | null;
  body: string | null;
}

export interface Timeline {
  incident_id: string;
  entries: TimelineEntry[];
  truncated: boolean;
  /** Users referenced by this incident's history (actors, assignees). */
  users: UserRef[];
}

export interface Observation {
  id: string;
  observed_at: string;
  engine: string;
  kind: string;
  engine_event_type: string;
  transport: string;
  src_ip: string;
  src_port: number | null;
  dst_ip: string;
  dst_port: number | null;
  app_protocol: string | null;
  run_id: string;
  sensor_id: string;
  log_file: string;
  line_number: number;
  record_sha256: string;
}

export interface EvidenceSignal extends MemberSignal {
  run_ids: string[];
  sensor_ids: string[];
  producer: string;
  producer_version: string;
  config_version: string;
  observations: Observation[];
  observations_listed: number;
  observations_unavailable: number;
}

export interface EvidenceRun {
  id: string;
  pcap_name: string;
  pcap_sha256: string;
  classification: string;
  origin: string;
  suricata_version: string | null;
  zeek_version: string | null;
  /** windows-native / wsl2-linux / docker-recorded; absent on older payloads. */
  suricata_platform: string | null;
  zeek_platform: string | null;
  analyzed_at: string | null;
  persisted_at: string | null;
}

export interface CrossEngineFlow {
  id: string;
  engine: string;
  engine_version: string | null;
  observed_at: string;
  community_id: string;
  run_id: string;
  sensor_id: string;
  log_file: string;
  line_number: number;
  record_sha256: string;
}

export interface EvidenceChain {
  incident_id: string;
  chain: string[];
  runs: EvidenceRun[];
  sensors: { id: string; name: string; kind: string }[];
  signals: EvidenceSignal[];
  cross_engine_flows: CrossEngineFlow[];
}

export interface NoteOut {
  id: string;
  incident_id: string;
  author: UserRef;
  body: string;
  created_at: string;
  created: boolean;
}

// --------------------------------------------------------------------------- parsing

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export const isUuid = (v: unknown): v is string => typeof v === "string" && UUID.test(v);

/** `null`/absent -> null; present but invalid -> undefined (caller rejects). */
const nul = <T>(v: unknown, parse: (x: unknown) => T | null): T | null | undefined =>
  v === null || v === undefined ? null : (parse(v) ?? undefined);

const strings = (v: unknown): string[] | null =>
  Array.isArray(v) && v.every((x) => typeof x === "string") ? (v as string[]) : null;

const allOk = <T>(list: (T | null)[]): list is T[] => list.every((x) => x !== null);

function counts<K extends string>(v: unknown, keys: readonly K[]): Record<K, number> | null {
  if (!isRec(v)) return null;
  const out = {} as Record<K, number>;
  for (const k of keys) {
    const n = v[k] === undefined && OPTIONAL_ORIGINS.includes(k) ? 0 : num(v[k]);
    if (n === null) return null;
    out[k] = n;
  }
  return out;
}

export function parseUserRef(v: unknown): UserRef | null {
  if (!isRec(v)) return null;
  const id = str(v.id);
  const name = str(v.display_name);
  const role = str(v.role);
  return id !== null && name !== null && role !== null ? { id, display_name: name, role } : null;
}

export function parseIncidentItem(v: unknown): IncidentItem | null {
  if (!isRec(v)) return null;
  const status = oneOf(v.status, STATUSES);
  const severity = oneOf(v.severity, SEVERITIES);
  const computed = oneOf(v.computed_severity, SEVERITIES);
  const origin = oneOf(v.origin, SIGNAL_ORIGINS);
  const overridden = bool(v.severity_overridden);
  const synthetic = bool(v.is_synthetic);
  const nums = ["risk_score", "evidence_strength", "signal_count", "version"].map((k) => num(v[k]));
  const text = ["id", "title_en", "title_tr", "rule_id", "anchor_ip", "first_observed_at", "last_observed_at", "created_at", "updated_at"].map((k) => str(v[k]));
  const rules = strings(v.rules);
  const detectors = strings(v.detectors);
  const mitre = strings(v.mitre_techniques);
  const assignee = nul(v.assignee, parseUserRef);
  const disposition = nul(v.disposition, (x) => oneOf(x, DISPOSITIONS));
  if (!status || !severity || !computed || !origin || overridden === null || synthetic === null) return null;
  if (v.score_basis !== "heuristic" || !rules || !detectors || !mitre) return null;
  if (assignee === undefined || disposition === undefined || nums.some((n) => n === null) || text.some((t) => t === null)) return null;
  // The synthetic flag is derived from the origin server-side; refuse inconsistent data.
  if (synthetic !== (origin === "lab_simulation")) return null;
  const [risk, strength, count, version] = nums as number[];
  const [id, title_en, title_tr, rule_id, anchor_ip, first, last, created, updated] = text as string[];
  if (!isUuid(id)) return null;
  return {
    id, title_en: title_en!, title_tr: title_tr!, status, severity, computed_severity: computed, severity_overridden: overridden,
    risk_score: risk!, evidence_strength: strength!, score_basis: "heuristic", rule_id: rule_id!, rules, detectors,
    anchor_ip: anchor_ip!, first_observed_at: first!, last_observed_at: last!, created_at: created!, updated_at: updated!,
    assignee, signal_count: count!, disposition, mitre_techniques: mitre, origin, is_synthetic: synthetic, version: version!,
  };
}

export function parseIncidentPage(v: unknown): IncidentPage | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseIncidentItem);
  const total = num(v.total);
  const limit = num(v.limit);
  const offset = num(v.offset);
  if (!allOk(items) || total === null || limit === null || offset === null) return null;
  return { items, total, limit, offset };
}

function parseRecentChange(v: unknown): RecentChange | null {
  if (!isRec(v)) return null;
  const vals = ["incident_id", "title_en", "title_tr", "action", "actor_type", "occurred_at"].map((k) => str(v[k]));
  if (vals.some((x) => x === null) || !isUuid(vals[0])) return null;
  const [incident_id, title_en, title_tr, action, actor_type, occurred_at] = vals as string[];
  return { incident_id: incident_id!, title_en: title_en!, title_tr: title_tr!, action: action!, actor_type: actor_type!, occurred_at: occurred_at! };
}

export function parseSummary(v: unknown): Summary | null {
  if (!isRec(v) || !Array.isArray(v.recent_changes) || !isRec(v.correlator)) return null;
  const total = num(v.total);
  const open = num(v.open);
  const mine = num(v.assigned_to_me);
  const unassigned = num(v.unassigned_open);
  const byStatus = counts(v.by_status, STATUSES);
  const bySeverity = counts(v.by_severity, SEVERITIES);
  const openBySeverity = counts(v.open_by_severity, SEVERITIES);
  const byOrigin = counts(v.by_origin, SIGNAL_ORIGINS);
  const recent = v.recent_changes.map(parseRecentChange);
  const state = oneOf(v.correlator.state, ["active", "idle", "never_run"] as const);
  const heartbeat = nul(v.correlator.last_heartbeat_at, str);
  const cfg = nul(v.correlator.config_version, str);
  if (total === null || open === null || mine === null || unassigned === null) return null;
  if (!byStatus || !bySeverity || !openBySeverity || !byOrigin || !allOk(recent) || !state) return null;
  if (heartbeat === undefined || cfg === undefined) return null;
  return {
    total, open, by_status: byStatus, by_severity: bySeverity, open_by_severity: openBySeverity, by_origin: byOrigin,
    assigned_to_me: mine, unassigned_open: unassigned, recent_changes: recent,
    correlator: { state, last_heartbeat_at: heartbeat, config_version: cfg },
  };
}

export function parseAssignees(v: unknown): UserRef[] | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseUserRef);
  return allOk(items) ? items : null;
}

function parseScalarMap(v: unknown): Record<string, string | number | boolean> | null {
  if (!isRec(v)) return null;
  const out: Record<string, string | number | boolean> = {};
  for (const [k, val] of Object.entries(v)) {
    if (typeof val === "string" || typeof val === "boolean" || (typeof val === "number" && Number.isFinite(val))) out[k] = val;
  }
  return out;
}

function parseScoreBreakdown(v: unknown): ScoreBreakdown | null {
  if (!isRec(v) || !Array.isArray(v.components) || !Array.isArray(v.signals) || !isRec(v.bands)) return null;
  const model = str(v.model);
  const raw = num(v.raw);
  const factor = num(v.entity_factor);
  const internal = bool(v.anchor_internal);
  const score = num(v.score);
  const severity = oneOf(v.severity, SEVERITIES);
  const bands = counts(v.bands, ["low", "medium", "high", "critical"] as const);
  const components = v.components.map((c: unknown) => {
    if (!isRec(c)) return null;
    const id = str(c.id);
    const points = num(c.points);
    const max = num(c.max);
    const inputs = parseScalarMap(c.inputs);
    return id !== null && points !== null && max !== null && inputs ? { id, points, max, inputs } : null;
  });
  const signals = v.signals.map((s: unknown) => {
    if (!isRec(s)) return null;
    const signal_id = str(s.signal_id);
    const role = str(s.role);
    const independence = num(s.independence);
    const counted = bool(s.counted);
    return signal_id !== null && role !== null && independence !== null && counted !== null ? { signal_id, role, independence, counted } : null;
  });
  if (model === null || raw === null || factor === null || internal === null || score === null || !severity || !bands) return null;
  if (!allOk(components) || !allOk(signals) || v.basis !== "heuristic") return null;
  return { model, components, raw, entity_factor: factor, anchor_internal: internal, score, severity, bands, signals, basis: "heuristic" };
}

function parseEntity(v: unknown): Entity | null {
  if (!isRec(v)) return null;
  const kind = str(v.kind);
  const value = str(v.value);
  const role = oneOf(v.role, ENTITY_ROLES);
  return kind !== null && value !== null && role ? { kind, value, role } : null;
}

export function parseMemberSignal(v: unknown): MemberSignal | null {
  if (!isRec(v)) return null;
  const severity = oneOf(v.severity, SEVERITIES);
  const role = oneOf(v.role, SIGNAL_ROLES);
  const confidence = num(v.confidence);
  const independence = num(v.independence);
  const evidence = num(v.evidence_count);
  const mitre = strings(v.mitre_techniques);
  const text = ["id", "detector", "rule", "title_en", "title_tr", "src_ip", "first_observed_at", "last_observed_at", "detected_at", "attached_at"].map((k) => str(v[k]));
  const dstIp = nul(v.dst_ip, str);
  const dstPort = nul(v.dst_port, num);
  const domain = nul(v.domain, str);
  const ruleId = nul(v.rule_id, str);
  const relation = nul(v.relation, str);
  const partner = nul(v.partner_signal_id, str);
  const dupOf = nul(v.duplicate_of, str);
  if (!severity || !role || confidence === null || independence === null || evidence === null || !mitre) return null;
  if (text.some((t) => t === null)) return null;
  if ([dstIp, dstPort, domain, ruleId, relation, partner, dupOf].some((x) => x === undefined)) return null;
  const [id, detector, rule, title_en, title_tr, src_ip, first, last, detected, attached] = text as string[];
  return {
    id: id!, detector: detector!, rule: rule!, title_en: title_en!, title_tr: title_tr!, severity, confidence,
    src_ip: src_ip!, dst_ip: dstIp ?? null, dst_port: dstPort ?? null, domain: domain ?? null, first_observed_at: first!,
    last_observed_at: last!, detected_at: detected!, evidence_count: evidence, mitre_techniques: mitre, role,
    rule_id: ruleId ?? null, relation: relation ?? null, partner_signal_id: partner ?? null, duplicate_of: dupOf ?? null,
    independence, attached_at: attached!,
  };
}

function parseAllowed(v: unknown): Allowed | null {
  if (!isRec(v) || !Array.isArray(v.transitions)) return null;
  const transitions = v.transitions.map((t: unknown) => oneOf(t, STATUSES));
  const requires = bool(v.resolve_requires_disposition);
  const assign = nul(v.assign, (x) => oneOf(x, ["any", "claim", "release"] as const));
  const disposition = bool(v.disposition);
  const severity = bool(v.severity);
  const note = bool(v.note);
  if (!allOk(transitions) || requires === null || assign === undefined || disposition === null || severity === null || note === null) return null;
  return { transitions, resolve_requires_disposition: requires, assign, disposition, severity, note };
}

export function parseIncidentDetail(v: unknown): IncidentDetail | null {
  const item = parseIncidentItem(v);
  if (!item || !isRec(v) || !Array.isArray(v.entities) || !Array.isArray(v.signals)) return null;
  const summaryEn = str(v.summary_en);
  const summaryTr = str(v.summary_tr);
  const ruleVersion = str(v.rule_version);
  const cfg = str(v.config_version);
  const breakdown = parseScoreBreakdown(v.score_breakdown);
  const override = nul(v.severity_override, (x) => oneOf(x, SEVERITIES));
  const entities = v.entities.map(parseEntity);
  const signals = v.signals.map(parseMemberSignal);
  const dupes = num(v.duplicate_count);
  const related = nul(v.related_incident_id, (x) => (isUuid(x) ? x : null));
  const dispBy = nul(v.disposition_by, parseUserRef);
  const dispAt = nul(v.disposition_at, str);
  const closure = nul(v.closure_reason, str);
  const resolved = nul(v.resolved_at, str);
  const closed = nul(v.closed_at, str);
  const allowed = parseAllowed(v.allowed);
  if (summaryEn === null || summaryTr === null || ruleVersion === null || cfg === null || !breakdown || dupes === null || !allowed) return null;
  if (override === undefined || !allOk(entities) || !allOk(signals) || related === undefined) return null;
  if (dispBy === undefined || dispAt === undefined || closure === undefined || resolved === undefined || closed === undefined) return null;
  return {
    ...item, summary_en: summaryEn, summary_tr: summaryTr, rule_version: ruleVersion, config_version: cfg,
    score_breakdown: breakdown, severity_override: override, entities, signals, duplicate_count: dupes,
    related_incident_id: related, disposition_by: dispBy, disposition_at: dispAt, closure_reason: closure,
    resolved_at: resolved, closed_at: closed, allowed,
  };
}

function parseTimelineEntry(v: unknown): TimelineEntry | null {
  if (!isRec(v)) return null;
  const kind = str(v.kind);
  const time = str(v.time);
  const basis = oneOf(v.time_basis, TIME_BASES);
  const end = nul(v.end_time, str);
  const actor = nul(v.actor, parseUserRef);
  const actorType = nul(v.actor_type, str);
  const signalId = nul(v.signal_id, str);
  const from = nul(v.from_status, str);
  const to = nul(v.to_status, str);
  const version = nul(v.version, num);
  const noteId = nul(v.note_id, str);
  const body = nul(v.body, str);
  const details = v.details === null || v.details === undefined ? {} : isRec(v.details) ? v.details : undefined;
  if (kind === null || time === null || !basis || details === undefined) return null;
  if ([end, actor, actorType, signalId, from, to, version, noteId, body].some((x) => x === undefined)) return null;
  return {
    kind, time, time_basis: basis, end_time: end ?? null, actor: actor ?? null, actor_type: actorType ?? null,
    signal_id: signalId ?? null, from_status: from ?? null, to_status: to ?? null, version: version ?? null,
    details, note_id: noteId ?? null, body: body ?? null,
  };
}

export function parseTimeline(v: unknown): Timeline | null {
  if (!isRec(v) || !Array.isArray(v.entries)) return null;
  const id = str(v.incident_id);
  const truncated = bool(v.truncated);
  const entries = v.entries.map(parseTimelineEntry);
  const users = Array.isArray(v.users) ? v.users.map(parseUserRef) : [];
  if (id === null || truncated === null || !allOk(entries) || !allOk(users)) return null;
  return { incident_id: id, entries, truncated, users };
}

function parseObservation(v: unknown): Observation | null {
  if (!isRec(v)) return null;
  const text = ["id", "observed_at", "engine", "kind", "engine_event_type", "transport", "src_ip", "dst_ip", "run_id", "sensor_id", "log_file", "record_sha256"].map((k) => str(v[k]));
  const line = num(v.line_number);
  const sp = nul(v.src_port, num);
  const dp = nul(v.dst_port, num);
  const app = nul(v.app_protocol, str);
  if (text.some((t) => t === null) || line === null || sp === undefined || dp === undefined || app === undefined) return null;
  const [id, observed_at, engine, kind, engine_event_type, transport, src_ip, dst_ip, run_id, sensor_id, log_file, record_sha256] = text as string[];
  return {
    id: id!, observed_at: observed_at!, engine: engine!, kind: kind!, engine_event_type: engine_event_type!, transport: transport!,
    src_ip: src_ip!, src_port: sp, dst_ip: dst_ip!, dst_port: dp, app_protocol: app, run_id: run_id!, sensor_id: sensor_id!,
    log_file: log_file!, line_number: line, record_sha256: record_sha256!,
  };
}

function parseEvidenceSignal(v: unknown): EvidenceSignal | null {
  const member = parseMemberSignal(v);
  if (!member || !isRec(v) || !Array.isArray(v.observations)) return null;
  const runIds = strings(v.run_ids);
  const sensorIds = strings(v.sensor_ids);
  const producer = str(v.producer);
  const pv = str(v.producer_version);
  const cfg = str(v.config_version);
  const observations = v.observations.map(parseObservation);
  const listed = num(v.observations_listed);
  const unavailable = num(v.observations_unavailable);
  if (!runIds || !sensorIds || producer === null || pv === null || cfg === null || !allOk(observations) || listed === null || unavailable === null) return null;
  return {
    ...member, run_ids: runIds, sensor_ids: sensorIds, producer, producer_version: pv, config_version: cfg,
    observations, observations_listed: listed, observations_unavailable: unavailable,
  };
}

function parseRun(v: unknown): EvidenceRun | null {
  if (!isRec(v)) return null;
  const text = ["id", "pcap_name", "pcap_sha256", "classification", "origin"].map((k) => str(v[k]));
  const suricata = nul(v.suricata_version, str);
  const zeek = nul(v.zeek_version, str);
  const analyzed = nul(v.analyzed_at, str);
  const persisted = nul(v.persisted_at, str);
  const suriPlatform = v.suricata_platform === undefined ? null : nul(v.suricata_platform, str);
  const zeekPlatform = v.zeek_platform === undefined ? null : nul(v.zeek_platform, str);
  if (text.some((t) => t === null) || [suricata, zeek, analyzed, persisted, suriPlatform, zeekPlatform].some((x) => x === undefined)) return null;
  const [id, pcap_name, pcap_sha256, classification, origin] = text as string[];
  return {
    id: id!, pcap_name: pcap_name!, pcap_sha256: pcap_sha256!, classification: classification!, origin: origin!,
    suricata_version: suricata ?? null, zeek_version: zeek ?? null, analyzed_at: analyzed ?? null, persisted_at: persisted ?? null,
    suricata_platform: suriPlatform ?? null, zeek_platform: zeekPlatform ?? null,
  };
}

function parseCrossFlow(v: unknown): CrossEngineFlow | null {
  if (!isRec(v)) return null;
  const text = ["id", "engine", "observed_at", "community_id", "run_id", "sensor_id", "log_file", "record_sha256"].map((k) => str(v[k]));
  const version = nul(v.engine_version, str);
  const line = typeof v.line_number === "number" && Number.isInteger(v.line_number) && v.line_number > 0 ? v.line_number : null;
  if (text.some((t) => t === null) || version === undefined || line === null || !/^[a-f0-9]{64}$/.test(text[7]!)) return null;
  const [id, engine, observed_at, community_id, run_id, sensor_id, log_file, record_sha256] = text as string[];
  return { id: id!, engine: engine!, engine_version: version ?? null, observed_at: observed_at!, community_id: community_id!,
    run_id: run_id!, sensor_id: sensor_id!, log_file: log_file!, line_number: line, record_sha256: record_sha256! };
}

export function parseEvidence(v: unknown): EvidenceChain | null {
  if (!isRec(v) || !Array.isArray(v.runs) || !Array.isArray(v.sensors) || !Array.isArray(v.signals)) return null;
  const id = str(v.incident_id);
  const chain = strings(v.chain);
  const runs = v.runs.map(parseRun);
  const sensors = v.sensors.map((s: unknown) => {
    if (!isRec(s)) return null;
    const sid = str(s.id);
    const name = str(s.name);
    const kind = str(s.kind);
    return sid !== null && name !== null && kind !== null ? { id: sid, name, kind } : null;
  });
  const signals = v.signals.map(parseEvidenceSignal);
  if (v.cross_engine_flows !== undefined && !Array.isArray(v.cross_engine_flows)) return null;
  const cross = (Array.isArray(v.cross_engine_flows) ? v.cross_engine_flows : []).map(parseCrossFlow);
  if (id === null || !chain || !allOk(runs) || !allOk(sensors) || !allOk(signals) || !allOk(cross)) return null;
  return { incident_id: id, chain, runs, sensors, signals, cross_engine_flows: cross };
}

export function parseNote(v: unknown): NoteOut | null {
  if (!isRec(v)) return null;
  const text = ["id", "incident_id", "body", "created_at"].map((k) => str(v[k]));
  const author = parseUserRef(v.author);
  const created = bool(v.created);
  if (text.some((t) => t === null) || !author || created === null) return null;
  const [id, incident_id, body, created_at] = text as string[];
  return { id: id!, incident_id: incident_id!, author, body: body!, created_at: created_at!, created };
}

// --------------------------------------------------------------------------- requests

export interface IncidentFilters {
  signal_id?: string;
  /** `open` expands to every non-final status. */
  status: Status | "open" | "";
  severity: Severity | "";
  assignee: "me" | "unassigned" | "";
  origin: SignalOrigin | "";
  rule: RuleId | "";
  detector: DetectorId | "";
  /** Event-time range as `datetime-local` values (interpreted as UTC). */
  since: string;
  until: string;
  sort: SortKey;
}

export const EMPTY_FILTERS: IncidentFilters = {
  status: "", severity: "", assignee: "", origin: "", rule: "", detector: "", since: "", until: "", sort: "last_observed_at",
};

/** True when any narrowing filter is set (the sort order does not narrow). */
export const isFiltered = (f: IncidentFilters): boolean =>
  Object.entries(f).some(([k, v]) => k !== "sort" && Boolean(v));

export function readIncidentFilters(params: Record<string, string | string[] | undefined>): IncidentFilters {
  const bound = (value: unknown) => typeof value === "string" && utcInputToIso(value) ? value : "";
  const { signal, status, severity, assignee, origin, rule, detector, sort, since, until } = params;
  return {
    ...(isUuid(signal) ? { signal_id: signal } : {}),
    status: status === "open" ? status : oneOf(status, STATUSES) ?? "",
    severity: oneOf(severity, SEVERITIES) ?? "",
    assignee: assignee === "me" || assignee === "unassigned" ? assignee : "",
    origin: oneOf(origin, SIGNAL_ORIGINS) ?? "",
    rule: oneOf(rule, RULE_IDS) ?? "",
    detector: oneOf(detector, DETECTOR_IDS) ?? "",
    sort: oneOf(sort, SORT_KEYS) ?? EMPTY_FILTERS.sort,
    since: bound(since),
    until: bound(until),
  };
}

export function incidentPath(filters: IncidentFilters, id?: string) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value && (key !== "sort" || value !== EMPTY_FILTERS.sort)) query.set(key === "signal_id" ? "signal" : key, value);
  }
  const path = id ? `/incidents/${encodeURIComponent(id)}` : "/incidents";
  return query.size ? `${path}?${query}` : path;
}

const toUtc = (local: string) => (local ? `${local.length === 16 ? `${local}:00` : local}Z` : "");

export function buildIncidentQuery(f: IncidentFilters, offset: number, limit = PAGE_SIZE): string {
  const p = new URLSearchParams();
  if (f.status === "open") for (const s of OPEN_STATUSES) p.append("status", s);
  else if (f.status) p.append("status", f.status);
  if (f.severity) p.set("severity", f.severity);
  if (f.assignee) p.set("assignee", f.assignee);
  if (f.rule) p.set("rule", f.rule);
  if (f.detector) p.set("detector", f.detector);
  if (f.signal_id) p.set("signal_id", f.signal_id);
  if (f.origin) p.set("origin", f.origin);
  if (f.since) p.set("since", toUtc(f.since));
  if (f.until) p.set("until", toUtc(f.until));
  p.set("sort", f.sort);
  p.set("order", "desc");
  p.set("limit", String(limit));
  p.set("offset", String(offset));
  return p.toString();
}

const BASE = "/api/v1/incidents";
const withSignal = (signal?: AbortSignal) => (signal ? { signal } : {});

export const listIncidents = (request: RequestFn, f: IncidentFilters, offset: number, signal?: AbortSignal, limit?: number) =>
  request(`${BASE}?${buildIncidentQuery(f, offset, limit)}`, { parse: parseIncidentPage, ...withSignal(signal) });
export const getSummary = (request: RequestFn, signal?: AbortSignal) =>
  request(`${BASE}/summary`, { parse: parseSummary, ...withSignal(signal) });
export const getAssignees = (request: RequestFn, signal?: AbortSignal) =>
  request(`${BASE}/assignees`, { parse: parseAssignees, ...withSignal(signal) });
export const getIncident = (request: RequestFn, id: string, signal?: AbortSignal) =>
  request(`${BASE}/${encodeURIComponent(id)}`, { parse: parseIncidentDetail, ...withSignal(signal) });
export const getTimeline = (request: RequestFn, id: string, signal?: AbortSignal) =>
  request(`${BASE}/${encodeURIComponent(id)}/timeline`, { parse: parseTimeline, ...withSignal(signal) });
export const getEvidence = (request: RequestFn, id: string, signal?: AbortSignal) =>
  request(`${BASE}/${encodeURIComponent(id)}/evidence`, { parse: parseEvidence, ...withSignal(signal) });

const post = <T>(request: RequestFn, id: string, action: string, body: unknown, parse: (v: unknown) => T | null) =>
  request(`${BASE}/${encodeURIComponent(id)}/${action}`, { method: "POST", body, parse });

export const assignIncident = (request: RequestFn, id: string, expectedVersion: number, assigneeId: string | null) =>
  post(request, id, "assign", { expected_version: expectedVersion, assignee_id: assigneeId }, parseIncidentDetail);

export const transitionIncident = (request: RequestFn, id: string, expectedVersion: number, toStatus: Status, reason: string) => {
  const trimmed = reason.trim();
  return post(request, id, "transition", { expected_version: expectedVersion, to_status: toStatus, ...(trimmed ? { reason: trimmed } : {}) }, parseIncidentDetail);
};

export const setDisposition = (request: RequestFn, id: string, expectedVersion: number, disposition: Disposition, reason: string) =>
  post(request, id, "disposition", { expected_version: expectedVersion, disposition, reason: reason.trim() }, parseIncidentDetail);

/** `severity: null` reverts to the computed severity. */
export const setSeverity = (request: RequestFn, id: string, expectedVersion: number, severity: Severity | null, reason: string) =>
  post(request, id, "severity", { expected_version: expectedVersion, severity, reason: reason.trim() }, parseIncidentDetail);

export const addNote = (request: RequestFn, id: string, clientRequestId: string, body: string) =>
  post(request, id, "notes", { client_request_id: clientRequestId, body }, parseNote);

// --------------------------------------------------------------------------- helpers

export const titleOf = (i: { title_en: string; title_tr: string }, locale: string) => alertTitle(locale === "en" ? i.title_en : i.title_tr, locale);
export const summaryOf = (i: { summary_en: string; summary_tr: string }, locale: string) => caseSummary(locale === "en" ? i.summary_en : i.summary_tr, locale);

export const isConflict = (f: ApiFailure): boolean => f.kind === "api" && f.status === 409 && f.code === "incident_conflict";
export const isNotFound = (f: ApiFailure): boolean => f.kind === "api" && f.status === 404;
export const isUnavailable = (f: ApiFailure): boolean => f.kind === "api" && f.status === 503;

/** Statuses from which a transition reopens the case. */
export const isReopen = (from: Status, to: Status): boolean =>
  (from === "resolved" || from === "closed") && (OPEN_STATUSES as readonly string[]).includes(to);

/** The server demands a written reason for these target statuses (resolve, close, reopen). */
export const reasonRequired = (from: Status, to: Status): boolean => to === "resolved" || to === "closed" || isReopen(from, to);

/**
 * A fresh idempotency key for a note draft. `crypto.randomUUID` is only
 * available in secure contexts, so fall back to `getRandomValues` (v4 layout).
 */
export function newRequestId(): string {
  const c = globalThis.crypto;
  if (typeof c?.randomUUID === "function") return c.randomUUID();
  const b = new Uint8Array(16);
  c.getRandomValues(b);
  b[6] = (b[6]! & 0x0f) | 0x40;
  b[8] = (b[8]! & 0x3f) | 0x80;
  const h = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

const TECHNIQUE = /^T(\d{4})(?:\.(\d{3}))?$/;

/** attack.mitre.org URL for a technique id such as T1046 or T1071.004; null for anything else. */
export function mitreUrl(technique: string): string | null {
  const m = TECHNIQUE.exec(technique);
  if (!m) return null;
  return `https://attack.mitre.org/techniques/T${m[1]}/${m[2] ? `${m[2]}/` : ""}`;
}
