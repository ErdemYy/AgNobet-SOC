/**
 * Detection signals API client (Phase 2B, read-only).
 *
 * Signals are hypotheses derived from observations, never incidents. Every
 * value shown in the UI comes from these responses; nothing is computed or
 * invented client-side. Parsers reject malformed responses, so a broken API
 * shows an error state instead of partial or fabricated data.
 */
import { alertTitle } from "@/i18n/alert-names";
import type { RequestFn } from "./api";
import { bool, isRec, num, oneOf, str, type Rec } from "./validate";

export const DETECTOR_IDS = ["port_scan", "ssh_bruteforce", "beaconing", "dns_tunneling", "dga", "outbound_transfer", "ids_signature"] as const;
/** Detectors whose signals are rule (signature) matches from an IDS engine, not behavioural hypotheses. */
export const SIGNATURE_DETECTORS: readonly string[] = ["ids_signature"];
export type DetectionKind = "signature" | "behavioral";

export function detectionKind(detector: string): DetectionKind {
  return SIGNATURE_DETECTORS.includes(detector) ? "signature" : "behavioral";
}

/** Suricata signature id from a signal rule (`suricata_sid_<n>`); null for any other rule. */
export function signatureId(rule: string): number | null {
  const m = /^suricata_sid_(\d{1,10})$/.exec(rule);
  return m ? Number(m[1]) : null;
}
export const SEVERITIES = ["info", "low", "medium", "high", "critical"] as const;
export const SIGNAL_ORIGINS = ["derived", "lab_simulation", "live", "lab_live", "offline_replay"] as const;
/** Origins added by the live IDS; older APIs omit their counters, which then read as zero. */
export const ALERT_ORIGINS = ["live", "lab_live", "offline_replay"] as const;
export const OPTIONAL_ORIGINS: readonly string[] = ALERT_ORIGINS;
export const PAGE_SIZE = 25;

export type DetectorId = (typeof DETECTOR_IDS)[number];
export type Severity = (typeof SEVERITIES)[number];
export type SignalOrigin = (typeof SIGNAL_ORIGINS)[number];

export interface SignalItem {
  id: string;
  detector: string;
  detector_version: string;
  rule: string;
  title_en: string;
  title_tr: string;
  severity: Severity;
  confidence: number;
  src_ip: string;
  dst_ip: string | null;
  dst_port: number | null;
  domain: string | null;
  entity_kind: string;
  window_start: string;
  window_end: string;
  detected_at: string;
  evidence_count: number;
  mitre_techniques: string[];
  origin: SignalOrigin;
  is_synthetic: boolean;
  review_status: string;
}

export interface SignalPage {
  items: SignalItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface Condition {
  id: string;
  metric: string;
  operator: string;
  threshold: number;
  observed: number;
  met: boolean;
  required: boolean;
}

export interface Bilingual {
  en: string;
  tr: string;
}

export interface SignalContext {
  rule: string;
  config_version: string;
  conditions: Condition[];
  metrics: Record<string, string | number | boolean>;
  title: Bilingual;
  explanation: Bilingual;
  mitre: { technique: string; rationale: Bilingual }[];
  mitre_note: Bilingual | null;
  window: { start: string; end: string; first_observed_at: string; last_observed_at: string };
}

export interface Evidence {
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
  log_file: string;
  line_number: number;
  record_sha256: string;
}

export interface SignalDetail extends SignalItem {
  config_version: string;
  producer: string;
  producer_version: string;
  run_ids: string[];
  sensor_ids: string[];
  context: SignalContext;
  evidence: Evidence[];
  evidence_listed: number;
  evidence_unavailable: number;
}

export interface Summary {
  total: number;
  by_severity: Record<Severity, number>;
  by_detector: Record<string, number>;
  by_origin: Record<SignalOrigin, number>;
  synthetic: number;
  recent_detectors: string[];
  range: { first_window_start: string | null; last_window_end: string | null; last_detected_at: string | null };
}

export interface DetectorStatus {
  id: string;
  version: string;
  name: Bilingual;
  description: Bilingual;
  telemetry: string[];
  rules: string[];
  techniques: string[];
  /** `recorded_only`: evaluates recorded engine runs and never live traffic (Windows profile). */
  status: "enabled" | "disabled" | "not_deployed" | "recorded_only";
  config_version: string | null;
  config: Record<string, unknown> | null;
  windows_evaluated: number;
  signals_emitted: number;
  late_observations: number;
  overflow: number;
  signals_visible: number;
  last_signal_at: string | null;
}

export interface DetectorCatalog {
  /** `recorded_runs`: these rules only read stored engine runs here; live detection is a separate engine. */
  scope: "stream" | "recorded_runs";
  detectors: DetectorStatus[];
  worker: { state: "active" | "idle" | "never_run"; last_checkpoint_at: string | null; messages_committed: number | null };
}

// --------------------------------------------------------------------------- parsing

const nullable = <T>(v: unknown, parse: (x: unknown) => T | null): T | null | undefined =>
  v === null || v === undefined ? null : (parse(v) ?? undefined);

const strings = (v: unknown): string[] | null =>
  Array.isArray(v) && v.every((x) => typeof x === "string") ? (v as string[]) : null;

function bilingual(v: unknown): Bilingual | null {
  if (!isRec(v)) return null;
  const en = str(v.en);
  const tr = str(v.tr);
  return en !== null && tr !== null ? { en, tr } : null;
}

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

export function parseSignalItem(v: unknown): SignalItem | null {
  if (!isRec(v)) return null;
  const severity = oneOf(v.severity, SEVERITIES);
  const origin = oneOf(v.origin, SIGNAL_ORIGINS);
  const mitre = strings(v.mitre_techniques);
  const confidence = num(v.confidence);
  const evidence = num(v.evidence_count);
  const synthetic = bool(v.is_synthetic);
  const text = ["id", "detector", "detector_version", "rule", "title_en", "title_tr", "src_ip", "entity_kind",
    "window_start", "window_end", "detected_at", "review_status"] as const;
  const values = text.map((k) => str(v[k]));
  const dstIp = nullable(v.dst_ip, str);
  const dstPort = nullable(v.dst_port, num);
  const domain = nullable(v.domain, str);
  if (!severity || !origin || !mitre || confidence === null || evidence === null || synthetic === null) return null;
  if (values.some((x) => x === null) || dstIp === undefined || dstPort === undefined || domain === undefined) return null;
  // The synthetic flag is derived from the origin server-side; refuse inconsistent data.
  if (synthetic !== (origin === "lab_simulation")) return null;
  const [id, detector, detector_version, rule, title_en, title_tr, src_ip, entity_kind, window_start, window_end, detected_at, review_status] =
    values as string[];
  return {
    id: id!, detector: detector!, detector_version: detector_version!, rule: rule!, title_en: title_en!,
    title_tr: title_tr!, severity, confidence, src_ip: src_ip!, dst_ip: dstIp, dst_port: dstPort, domain,
    entity_kind: entity_kind!, window_start: window_start!, window_end: window_end!, detected_at: detected_at!,
    evidence_count: evidence, mitre_techniques: mitre, origin, is_synthetic: synthetic, review_status: review_status!,
  };
}

export function parseSignalPage(v: unknown): SignalPage | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseSignalItem);
  const total = num(v.total);
  const limit = num(v.limit);
  const offset = num(v.offset);
  if (items.some((i) => i === null) || total === null || limit === null || offset === null) return null;
  return { items: items as SignalItem[], total, limit, offset };
}

function parseCondition(v: unknown): Condition | null {
  if (!isRec(v)) return null;
  const id = str(v.id);
  const metric = str(v.metric);
  const operator = str(v.operator);
  const threshold = num(v.threshold);
  const observed = num(v.observed);
  const met = bool(v.met);
  const required = bool(v.required);
  if (id === null || metric === null || operator === null || threshold === null || observed === null || met === null || required === null) return null;
  return { id, metric, operator, threshold, observed, met, required };
}

function parseContext(v: unknown): SignalContext | null {
  if (!isRec(v) || !Array.isArray(v.conditions) || !Array.isArray(v.mitre) || !isRec(v.metrics) || !isRec(v.window)) return null;
  const conditions = v.conditions.map(parseCondition);
  const title = bilingual(v.title);
  const explanation = bilingual(v.explanation);
  const note = nullable(v.mitre_note, bilingual);
  const rule = str(v.rule);
  const cfg = str(v.config_version);
  const mitre = v.mitre.map((m: unknown) => {
    if (!isRec(m)) return null;
    const technique = str(m.technique);
    const rationale = bilingual(m.rationale);
    return technique && rationale ? { technique, rationale } : null;
  });
  const w = v.window as Rec;
  const window = {
    start: str(w.start), end: str(w.end), first_observed_at: str(w.first_observed_at), last_observed_at: str(w.last_observed_at),
  };
  const metrics: Record<string, string | number | boolean> = {};
  for (const [k, val] of Object.entries(v.metrics)) {
    if (typeof val === "string" || typeof val === "number" || typeof val === "boolean") metrics[k] = val;
  }
  if (conditions.some((c) => c === null) || mitre.some((m) => m === null) || !title || !explanation || note === undefined) return null;
  if (!rule || !cfg || Object.values(window).some((x) => x === null)) return null;
  return {
    rule, config_version: cfg, conditions: conditions as Condition[], metrics, title, explanation,
    mitre: mitre as SignalContext["mitre"], mitre_note: note, window: window as SignalContext["window"],
  };
}

function parseEvidence(v: unknown): Evidence | null {
  if (!isRec(v)) return null;
  const text = ["id", "observed_at", "engine", "kind", "engine_event_type", "transport", "src_ip", "dst_ip", "run_id",
    "log_file", "record_sha256"] as const;
  const vals = text.map((k) => str(v[k]));
  const line = num(v.line_number);
  const sp = nullable(v.src_port, num);
  const dp = nullable(v.dst_port, num);
  const app = nullable(v.app_protocol, str);
  if (vals.some((x) => x === null) || line === null || sp === undefined || dp === undefined || app === undefined) return null;
  const [id, observed_at, engine, kind, engine_event_type, transport, src_ip, dst_ip, run_id, log_file, record_sha256] = vals as string[];
  return {
    id: id!, observed_at: observed_at!, engine: engine!, kind: kind!, engine_event_type: engine_event_type!,
    transport: transport!, src_ip: src_ip!, src_port: sp, dst_ip: dst_ip!, dst_port: dp, app_protocol: app,
    run_id: run_id!, log_file: log_file!, line_number: line, record_sha256: record_sha256!,
  };
}

export function parseSignalDetail(v: unknown): SignalDetail | null {
  const item = parseSignalItem(v);
  if (!item || !isRec(v) || !Array.isArray(v.evidence)) return null;
  const context = parseContext(v.context);
  const evidence = v.evidence.map(parseEvidence);
  const runs = strings(v.run_ids);
  const sensors = strings(v.sensor_ids);
  const cfg = str(v.config_version);
  const producer = str(v.producer);
  const pv = str(v.producer_version);
  const listed = num(v.evidence_listed);
  const unavailable = num(v.evidence_unavailable);
  if (!context || evidence.some((e) => e === null) || !runs || !sensors || !cfg || !producer || !pv) return null;
  if (listed === null || unavailable === null) return null;
  return {
    ...item, config_version: cfg, producer, producer_version: pv, run_ids: runs, sensor_ids: sensors, context,
    evidence: evidence as Evidence[], evidence_listed: listed, evidence_unavailable: unavailable,
  };
}

export function parseSummary(v: unknown): Summary | null {
  if (!isRec(v) || !isRec(v.range) || !isRec(v.by_detector)) return null;
  const total = num(v.total);
  const synthetic = num(v.synthetic);
  const bySeverity = counts(v.by_severity, SEVERITIES);
  const byOrigin = counts(v.by_origin, SIGNAL_ORIGINS);
  const byDetector = counts(v.by_detector, Object.keys(v.by_detector));
  const recent = strings(v.recent_detectors);
  const r = v.range;
  const range = {
    first_window_start: nullable(r.first_window_start, str),
    last_window_end: nullable(r.last_window_end, str),
    last_detected_at: nullable(r.last_detected_at, str),
  };
  if (total === null || synthetic === null || !bySeverity || !byOrigin || !byDetector || !recent) return null;
  if (Object.values(range).some((x) => x === undefined)) return null;
  return { total, synthetic, by_severity: bySeverity, by_origin: byOrigin, by_detector: byDetector, recent_detectors: recent, range: range as Summary["range"] };
}

function parseDetector(v: unknown): DetectorStatus | null {
  if (!isRec(v)) return null;
  const status = oneOf(v.status, ["enabled", "disabled", "not_deployed", "recorded_only"] as const);
  const name = bilingual(v.name);
  const description = bilingual(v.description);
  const id = str(v.id);
  const version = str(v.version);
  const telemetry = strings(v.telemetry);
  const rules = strings(v.rules);
  const techniques = strings(v.techniques);
  const cfgVersion = nullable(v.config_version, str);
  const config = v.config === null || v.config === undefined ? null : isRec(v.config) ? v.config : undefined;
  const nums = ["windows_evaluated", "signals_emitted", "late_observations", "overflow", "signals_visible"].map((k) => num(v[k]));
  const last = nullable(v.last_signal_at, str);
  if (!status || !name || !description || !id || !version || !telemetry || !rules || !techniques) return null;
  if (cfgVersion === undefined || config === undefined || last === undefined || nums.some((n) => n === null)) return null;
  const [windows, emitted, late, overflow, visible] = nums as number[];
  return {
    id, version, name, description, telemetry, rules, techniques, status, config_version: cfgVersion, config,
    windows_evaluated: windows!, signals_emitted: emitted!, late_observations: late!, overflow: overflow!,
    signals_visible: visible!, last_signal_at: last,
  };
}

export function parseCatalog(v: unknown): DetectorCatalog | null {
  if (!isRec(v) || !Array.isArray(v.detectors) || !isRec(v.worker)) return null;
  const detectors = v.detectors.map(parseDetector);
  const scope = v.scope === undefined ? "stream" : oneOf(v.scope, ["stream", "recorded_runs"] as const);
  const state = oneOf(v.worker.state, ["active", "idle", "never_run"] as const);
  const last = nullable(v.worker.last_checkpoint_at, str);
  const committed = nullable(v.worker.messages_committed, num);
  if (detectors.some((d) => d === null) || !scope || !state || last === undefined || committed === undefined) return null;
  return { scope, detectors: detectors as DetectorStatus[], worker: { state, last_checkpoint_at: last, messages_committed: committed } };
}

// --------------------------------------------------------------------------- requests

export interface SignalFilters {
  event_id?: string;
  detector: DetectorId | "";
  severity: Severity | "";
  origin: SignalOrigin | "";
  src_ip: string;
  /** Event-time range as `datetime-local` values (interpreted as UTC). */
  since: string;
  until: string;
}

export const EMPTY_FILTERS: SignalFilters = { detector: "", severity: "", origin: "", src_ip: "", since: "", until: "" };

/** A `datetime-local` value (`YYYY-MM-DDTHH:MM`) that is a real calendar time, else "". */
export function sinceParam(value: string | undefined): string {
  if (!value || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return "";
  const at = Date.parse(`${value}:00Z`);
  return Number.isNaN(at) || new Date(at).toISOString().slice(0, 16) !== value ? "" : value;
}

const toUtc = (local: string) => (local ? `${local.length === 16 ? `${local}:00` : local}Z` : "");

export function buildSignalQuery(f: SignalFilters, offset: number, limit = PAGE_SIZE): string {
  const p = new URLSearchParams();
  if (f.detector) p.set("detector", f.detector);
  if (f.event_id) p.set("event_id", f.event_id);
  if (f.severity) p.set("severity", f.severity);
  if (f.origin) p.set("origin", f.origin);
  if (f.src_ip.trim()) p.set("src_ip", f.src_ip.trim());
  if (f.since) p.set("since", toUtc(f.since));
  if (f.until) p.set("until", toUtc(f.until));
  p.set("sort", "window_end");
  p.set("order", "desc");
  p.set("limit", String(limit));
  p.set("offset", String(offset));
  return p.toString();
}

const BASE = "/api/v1/detections";

export const listSignals = (request: RequestFn, f: SignalFilters, offset: number, signal?: AbortSignal, limit?: number) =>
  request(`${BASE}/signals?${buildSignalQuery(f, offset, limit)}`, { parse: parseSignalPage, ...(signal ? { signal } : {}) });
export const getSignal = (request: RequestFn, id: string, signal?: AbortSignal) =>
  request(`${BASE}/signals/${encodeURIComponent(id)}`, { parse: parseSignalDetail, ...(signal ? { signal } : {}) });
export const getSummary = (request: RequestFn, signal?: AbortSignal) =>
  request(`${BASE}/summary`, { parse: parseSummary, ...(signal ? { signal } : {}) });
export const getCatalog = (request: RequestFn, signal?: AbortSignal) =>
  request(`${BASE}/detectors`, { parse: parseCatalog, ...(signal ? { signal } : {}) });

/** Locale-appropriate text of a bilingual value. */
export const pick = (b: Bilingual, locale: string) => (locale === "en" ? b.en : b.tr);
export const titleOf = (s: SignalItem, locale: string) => alertTitle(locale === "en" ? s.title_en : s.title_tr, locale);
