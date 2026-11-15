/**
 * Threat Intelligence Center API client (Phase 3A).
 *
 * Intelligence is REPUTATION CONTEXT, never proof of compromise: a match says
 * an observed value also appears in a public feed. Feeds can be stale, shared
 * (NAT/CDN/cloud) or wrong, and AğNöbet blocks nothing. Every value shown in
 * the UI comes from these responses; nothing is computed or invented
 * client-side. Parsers are strict: a malformed response is rejected (null) so
 * a broken API shows an error state instead of partial or fabricated data.
 *
 * Feed-derived strings (classification, tags, attributes, names) are
 * attacker-influenced: the UI renders them as plain text only.
 */
import type { ApiFailure, RequestFn } from "./api";
import { SIGNAL_ORIGINS, type SignalOrigin } from "./detections";
import { isUuid } from "./incidents";
import { bool, isRec, num, oneOf, str, type Rec } from "./validate";

export { SIGNAL_ORIGINS };
export type { SignalOrigin };

export const PROVIDER_STATUSES = ["unconfigured", "configured", "healthy", "degraded", "failed", "disabled"] as const;
export const REFRESH_STATUSES = ["queued", "running", "success", "not_modified", "failed"] as const;
export const INDICATOR_TYPES = ["ipv4", "ipv6", "cidr", "domain", "url", "ja3", "ja4", "md5", "sha1", "sha256"] as const;
export const INDICATOR_STATUSES = ["active", "inactive"] as const;
export const INDICATOR_STATUS_FILTERS = ["active", "inactive", "any"] as const;
export const INDICATOR_SORTS = ["updated_at", "value", "last_seen"] as const;
export const SOURCE_STATUSES = ["active", "expired", "revoked"] as const;
export const MATCH_FIELDS = ["src_ip", "dst_ip", "dns_query", "http_host", "http_url", "tls_sni"] as const;
export const MATCH_METHODS = ["exact", "subdomain", "network"] as const;
export const MATCH_STATUSES = ["active", "withdrawn"] as const;
export const MATCH_STATUS_FILTERS = ["active", "withdrawn", "any"] as const;
export const RANSOMWARE_FILTERS = ["", "true", "false"] as const;
export const PAGE_SIZE = 25;
export const Q_MAX = 253;

export type ProviderStatus = (typeof PROVIDER_STATUSES)[number];
export type RefreshStatus = (typeof REFRESH_STATUSES)[number];
export type IndicatorType = (typeof INDICATOR_TYPES)[number];
export type IndicatorStatus = (typeof INDICATOR_STATUSES)[number];
export type IndicatorStatusFilter = (typeof INDICATOR_STATUS_FILTERS)[number];
export type IndicatorSort = (typeof INDICATOR_SORTS)[number];
export type SourceStatus = (typeof SOURCE_STATUSES)[number];
export type MatchField = (typeof MATCH_FIELDS)[number];
export type MatchMethod = (typeof MATCH_METHODS)[number];
export type MatchStatus = (typeof MATCH_STATUSES)[number];
export type MatchStatusFilter = (typeof MATCH_STATUS_FILTERS)[number];
export type RansomwareFilter = (typeof RANSOMWARE_FILTERS)[number];

export interface ProviderItem {
  id: string;
  /** feodo | threatfox | otx | kev | lab_fixture (kept open so a new kind never breaks the page). */
  kind: string;
  name: string;
  enabled: boolean;
  configured: boolean;
  requires_key: boolean;
  status: ProviderStatus;
  status_detail: string | null;
  stale: boolean;
  is_synthetic: boolean;
  license: string;
  terms_url: string;
  redistribution: string;
  refresh_interval_seconds: number;
  stale_after_seconds: number;
  last_attempt_at: string | null;
  last_success_at: string | null;
  indicator_count: number;
  /** Administrators only: `null` for analysts (the server decides, not the client). */
  url: string | null;
  config_version: string | null;
}

export interface RefreshItem {
  id: string;
  trigger: string;
  status: RefreshStatus;
  requested_at: string;
  started_at: string | null;
  finished_at: string | null;
  http_status: number | null;
  response_bytes: number | null;
  records_seen: number;
  accepted: number;
  rejected: number;
  created: number;
  updated: number;
  expired: number;
  revoked: number;
  encoding_repairs: number;
  rejections: Record<string, number>;
  error_code: string | null;
}

export interface ProviderDetail extends ProviderItem {
  /** Administrators only; always empty for analysts. */
  refreshes: RefreshItem[];
}

export interface IndicatorItem {
  id: string;
  type: IndicatorType;
  value: string;
  matchable: boolean;
  status: IndicatorStatus;
  active_sources: number;
  sources: number;
  providers: string[];
  classifications: string[];
  /** The provider's own value (usually 0-100); not a probability. `null` = not published. */
  max_provider_confidence: number | null;
  first_seen: string | null;
  last_seen: string | null;
  expires_at: string | null;
  updated_at: string;
}

export interface IndicatorPage {
  items: IndicatorItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface SourceDetail {
  provider_id: string;
  provider_name: string;
  is_synthetic: boolean;
  source_record_id: string;
  source_reference: string | null;
  status: SourceStatus;
  first_seen: string | null;
  last_seen: string | null;
  last_fetched_at: string;
  expires_at: string | null;
  revoked_at: string | null;
  revocation_reason: string | null;
  provider_confidence: number | null;
  confidence_scale: string | null;
  classification: string | null;
  tags: string[];
  match_subdomains: boolean;
  attributes: Rec;
  raw_sha256: string;
  license: string;
}

export interface TimelineEntry {
  time: string;
  kind: string;
  provider_id: string | null;
}

export interface MatchItem {
  id: string;
  indicator_id: string;
  indicator_type: IndicatorType;
  indicator_value: string;
  field: MatchField;
  method: MatchMethod;
  status: MatchStatus;
  observed_value: string;
  observed_at: string;
  matched_at: string;
  withdrawn_at: string | null;
  providers: string[];
  active_sources: number;
  origin: SignalOrigin;
  is_synthetic: boolean;
  sensor_id: string;
  sensor_name: string | null;
  run_id: string;
  pcap_name: string | null;
  observation_id: string;
  engine: string;
  engine_event_type: string;
  log_file: string;
  line_number: number;
  record_sha256: string;
  src_ip: string;
  dst_ip: string;
  dst_port: number | null;
  signal_id: string | null;
}

export interface MatchPage {
  items: MatchItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface Limitations {
  en: string;
  tr: string;
  confidence_en: string;
  confidence_tr: string;
}

export interface IndicatorDetail extends IndicatorItem {
  sources_detail: SourceDetail[];
  timeline: TimelineEntry[];
  matches_visible: number;
  recent_matches: MatchItem[];
  limitations: Limitations;
}

export interface StaleProvider {
  id: string;
  name: string;
  last_success_at: string | null;
}

export interface Summary {
  indicators_total: number;
  indicators_active: number;
  active_by_type: Record<string, number>;
  providers_by_status: Record<string, number>;
  providers_enabled: number;
  stale_providers: StaleProvider[];
  last_update_at: string | null;
  matches_total: number;
  matches_active: number;
  intel_signals: number;
  recent_matches: MatchItem[];
  vulnerabilities: number;
  kev_catalog_version: string | null;
}

export interface VulnItem {
  cve_id: string;
  vendor: string;
  product: string;
  name: string;
  date_added: string | null;
  due_date: string | null;
  short_description: string;
  required_action: string;
  /** "Known" | "Unknown" as published by CISA (kept open); `null` = not stated. */
  known_ransomware_use: string | null;
  cwes: string[];
  catalog_version: string;
  withdrawn: boolean;
}

export interface VulnPage {
  items: VulnItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface Queued {
  refresh_id: string;
  provider_id: string;
  status: "queued";
}

// --------------------------------------------------------------------------- parsing

/** `null`/absent -> null; present but invalid -> undefined (caller rejects). */
const nul = <T>(v: unknown, parse: (x: unknown) => T | null): T | null | undefined =>
  v === null || v === undefined ? null : (parse(v) ?? undefined);

const strings = (v: unknown): string[] | null =>
  Array.isArray(v) && v.every((x) => typeof x === "string") ? (v as string[]) : null;

const allOk = <T>(list: (T | null)[]): list is T[] => list.every((x) => x !== null);

function countMap(v: unknown): Record<string, number> | null {
  if (!isRec(v)) return null;
  const out: Record<string, number> = {};
  for (const [k, n] of Object.entries(v)) {
    const parsed = num(n);
    if (parsed === null) return null;
    out[k] = parsed;
  }
  return out;
}

/** Reads `keys` as strings; null when any is missing / not a string. */
function textFields(v: Rec, keys: readonly string[]): string[] | null {
  const out = keys.map((k) => str(v[k]));
  return out.every((x) => x !== null) ? (out as string[]) : null;
}

function numFields(v: Rec, keys: readonly string[]): number[] | null {
  const out = keys.map((k) => num(v[k]));
  return out.every((x) => x !== null) ? (out as number[]) : null;
}

export function parseProviderItem(v: unknown): ProviderItem | null {
  if (!isRec(v)) return null;
  const text = textFields(v, ["id", "kind", "name", "license", "terms_url", "redistribution"]);
  const nums = numFields(v, ["refresh_interval_seconds", "stale_after_seconds", "indicator_count"]);
  const enabled = bool(v.enabled);
  const configured = bool(v.configured);
  const requiresKey = bool(v.requires_key);
  const stale = bool(v.stale);
  const synthetic = bool(v.is_synthetic);
  const status = oneOf(v.status, PROVIDER_STATUSES);
  const detail = nul(v.status_detail, str);
  const attempt = nul(v.last_attempt_at, str);
  const success = nul(v.last_success_at, str);
  const url = nul(v.url, str);
  const cfg = nul(v.config_version, str);
  if (!text || !nums || !status) return null;
  if (enabled === null || configured === null || requiresKey === null || stale === null || synthetic === null) return null;
  if ([detail, attempt, success, url, cfg].some((x) => x === undefined)) return null;
  const [id, kind, name, license, terms_url, redistribution] = text as [string, string, string, string, string, string];
  const [interval, staleAfter, count] = nums as [number, number, number];
  return {
    id, kind, name, enabled, configured, requires_key: requiresKey, status, status_detail: detail ?? null, stale,
    is_synthetic: synthetic, license, terms_url, redistribution, refresh_interval_seconds: interval,
    stale_after_seconds: staleAfter, last_attempt_at: attempt ?? null, last_success_at: success ?? null,
    indicator_count: count, url: url ?? null, config_version: cfg ?? null,
  };
}

export function parseProviderList(v: unknown): ProviderItem[] | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseProviderItem);
  return allOk(items) ? items : null;
}

function parseRefresh(v: unknown): RefreshItem | null {
  if (!isRec(v)) return null;
  const text = textFields(v, ["id", "trigger", "requested_at"]);
  const nums = numFields(v, ["records_seen", "accepted", "rejected", "created", "updated", "expired", "revoked", "encoding_repairs"]);
  const status = oneOf(v.status, REFRESH_STATUSES);
  const started = nul(v.started_at, str);
  const finished = nul(v.finished_at, str);
  const http = nul(v.http_status, num);
  const bytes = nul(v.response_bytes, num);
  const error = nul(v.error_code, str);
  const rejections = v.rejections === null || v.rejections === undefined ? {} : countMap(v.rejections);
  if (!text || !nums || !status || !rejections || !isUuid(text[0])) return null;
  if ([started, finished, http, bytes, error].some((x) => x === undefined)) return null;
  const [id, trigger, requested] = text as [string, string, string];
  const [seen, accepted, rejected, created, updated, expired, revoked, repairs] = nums as [number, number, number, number, number, number, number, number];
  return {
    id, trigger, status, requested_at: requested, started_at: started ?? null, finished_at: finished ?? null,
    http_status: http ?? null, response_bytes: bytes ?? null, records_seen: seen, accepted, rejected, created,
    updated, expired, revoked, encoding_repairs: repairs, rejections, error_code: error ?? null,
  };
}

export function parseProviderDetail(v: unknown): ProviderDetail | null {
  const item = parseProviderItem(v);
  if (!item || !isRec(v) || !Array.isArray(v.refreshes)) return null;
  const refreshes = v.refreshes.map(parseRefresh);
  return allOk(refreshes) ? { ...item, refreshes } : null;
}

export function parseQueued(v: unknown): Queued | null {
  if (!isRec(v)) return null;
  const refreshId = str(v.refresh_id);
  const providerId = str(v.provider_id);
  if (refreshId === null || providerId === null || v.status !== "queued" || !isUuid(refreshId)) return null;
  return { refresh_id: refreshId, provider_id: providerId, status: "queued" };
}

export function parseIndicatorItem(v: unknown): IndicatorItem | null {
  if (!isRec(v)) return null;
  const id = str(v.id);
  const value = str(v.value);
  const updated = str(v.updated_at);
  const type = oneOf(v.type, INDICATOR_TYPES);
  const status = oneOf(v.status, INDICATOR_STATUSES);
  const matchable = bool(v.matchable);
  const active = num(v.active_sources);
  const sources = num(v.sources);
  const providers = strings(v.providers);
  const classes = strings(v.classifications);
  const confidence = nul(v.max_provider_confidence, num);
  const first = nul(v.first_seen, str);
  const last = nul(v.last_seen, str);
  const expires = nul(v.expires_at, str);
  if (id === null || !isUuid(id) || value === null || updated === null || !type || !status || matchable === null) return null;
  if (active === null || sources === null || !providers || !classes) return null;
  if ([confidence, first, last, expires].some((x) => x === undefined)) return null;
  return {
    id, type, value, matchable, status, active_sources: active, sources, providers, classifications: classes,
    max_provider_confidence: confidence ?? null, first_seen: first ?? null, last_seen: last ?? null,
    expires_at: expires ?? null, updated_at: updated,
  };
}

function parsePage<T>(v: unknown, parseItem: (x: unknown) => T | null): { items: T[]; total: number; limit: number; offset: number } | null {
  if (!isRec(v) || !Array.isArray(v.items)) return null;
  const items = v.items.map(parseItem);
  const total = num(v.total);
  const limit = num(v.limit);
  const offset = num(v.offset);
  if (!allOk(items) || total === null || limit === null || offset === null) return null;
  return { items, total, limit, offset };
}

export const parseIndicatorPage = (v: unknown): IndicatorPage | null => parsePage(v, parseIndicatorItem);

function parseSource(v: unknown): SourceDetail | null {
  if (!isRec(v)) return null;
  const text = textFields(v, ["provider_id", "provider_name", "source_record_id", "last_fetched_at", "raw_sha256", "license"]);
  const status = oneOf(v.status, SOURCE_STATUSES);
  const synthetic = bool(v.is_synthetic);
  const subdomains = bool(v.match_subdomains);
  const tags = strings(v.tags);
  const attributes = v.attributes === null || v.attributes === undefined ? {} : isRec(v.attributes) ? v.attributes : null;
  const reference = nul(v.source_reference, str);
  const first = nul(v.first_seen, str);
  const last = nul(v.last_seen, str);
  const expires = nul(v.expires_at, str);
  const revokedAt = nul(v.revoked_at, str);
  const reason = nul(v.revocation_reason, str);
  const confidence = nul(v.provider_confidence, num);
  const scale = nul(v.confidence_scale, str);
  const classification = nul(v.classification, str);
  if (!text || !status || synthetic === null || subdomains === null || !tags || !attributes) return null;
  if ([reference, first, last, expires, revokedAt, reason, confidence, scale, classification].some((x) => x === undefined)) return null;
  const [provider_id, provider_name, source_record_id, last_fetched_at, raw_sha256, license] = text as [string, string, string, string, string, string];
  return {
    provider_id, provider_name, is_synthetic: synthetic, source_record_id, source_reference: reference ?? null, status,
    first_seen: first ?? null, last_seen: last ?? null, last_fetched_at, expires_at: expires ?? null,
    revoked_at: revokedAt ?? null, revocation_reason: reason ?? null, provider_confidence: confidence ?? null,
    confidence_scale: scale ?? null, classification: classification ?? null, tags, match_subdomains: subdomains,
    attributes, raw_sha256, license,
  };
}

function parseTimelineEntry(v: unknown): TimelineEntry | null {
  if (!isRec(v)) return null;
  const time = str(v.time);
  const kind = str(v.kind);
  const provider = nul(v.provider_id, str);
  if (time === null || kind === null || provider === undefined) return null;
  return { time, kind, provider_id: provider ?? null };
}

export function parseMatchItem(v: unknown): MatchItem | null {
  if (!isRec(v)) return null;
  const text = textFields(v, [
    "id", "indicator_id", "indicator_value", "observed_value", "observed_at", "matched_at", "sensor_id", "run_id",
    "observation_id", "engine", "engine_event_type", "log_file", "record_sha256", "src_ip", "dst_ip",
  ]);
  const type = oneOf(v.indicator_type, INDICATOR_TYPES);
  const field = oneOf(v.field, MATCH_FIELDS);
  const method = oneOf(v.method, MATCH_METHODS);
  const status = oneOf(v.status, MATCH_STATUSES);
  const origin = oneOf(v.origin, SIGNAL_ORIGINS);
  const synthetic = bool(v.is_synthetic);
  const active = num(v.active_sources);
  const line = num(v.line_number);
  const providers = strings(v.providers);
  const withdrawn = nul(v.withdrawn_at, str);
  const sensorName = nul(v.sensor_name, str);
  const pcap = nul(v.pcap_name, str);
  const port = nul(v.dst_port, num);
  const signal = nul(v.signal_id, str);
  if (!text || !type || !field || !method || !status || !origin || synthetic === null || active === null || line === null || !providers) return null;
  if ([withdrawn, sensorName, pcap, port, signal].some((x) => x === undefined)) return null;
  // The synthetic flag is derived from the origin server-side; refuse inconsistent data.
  if (synthetic !== (origin === "lab_simulation")) return null;
  const [id, indicator_id, indicator_value, observed_value, observed_at, matched_at, sensor_id, run_id, observation_id, engine, engine_event_type, log_file, record_sha256, src_ip, dst_ip] =
    text as [string, string, string, string, string, string, string, string, string, string, string, string, string, string, string];
  if (!isUuid(id) || !isUuid(indicator_id)) return null;
  return {
    id, indicator_id, indicator_type: type, indicator_value, field, method, status, observed_value, observed_at,
    matched_at, withdrawn_at: withdrawn ?? null, providers, active_sources: active, origin, is_synthetic: synthetic,
    sensor_id, sensor_name: sensorName ?? null, run_id, pcap_name: pcap ?? null, observation_id, engine,
    engine_event_type, log_file, line_number: line, record_sha256, src_ip, dst_ip, dst_port: port ?? null,
    signal_id: signal ?? null,
  };
}

export const parseMatchPage = (v: unknown): MatchPage | null => parsePage(v, parseMatchItem);

function parseLimitations(v: unknown): Limitations | null {
  if (!isRec(v)) return null;
  const text = textFields(v, ["en", "tr", "confidence_en", "confidence_tr"]);
  return text ? { en: text[0]!, tr: text[1]!, confidence_en: text[2]!, confidence_tr: text[3]! } : null;
}

export function parseIndicatorDetail(v: unknown): IndicatorDetail | null {
  const item = parseIndicatorItem(v);
  if (!item || !isRec(v) || !Array.isArray(v.sources_detail) || !Array.isArray(v.timeline) || !Array.isArray(v.recent_matches)) return null;
  const sources = v.sources_detail.map(parseSource);
  const timeline = v.timeline.map(parseTimelineEntry);
  const recent = v.recent_matches.map(parseMatchItem);
  const visible = num(v.matches_visible);
  const limitations = parseLimitations(v.limitations);
  if (!allOk(sources) || !allOk(timeline) || !allOk(recent) || visible === null || !limitations) return null;
  return { ...item, sources_detail: sources, timeline, matches_visible: visible, recent_matches: recent, limitations };
}

function parseStaleProvider(v: unknown): StaleProvider | null {
  if (!isRec(v)) return null;
  const id = str(v.id);
  const name = str(v.name);
  const last = nul(v.last_success_at, str);
  return id !== null && name !== null && last !== undefined ? { id, name, last_success_at: last ?? null } : null;
}

export function parseSummary(v: unknown): Summary | null {
  if (!isRec(v) || !Array.isArray(v.stale_providers) || !Array.isArray(v.recent_matches)) return null;
  const nums = numFields(v, ["indicators_total", "indicators_active", "providers_enabled", "matches_total", "matches_active", "intel_signals", "vulnerabilities"]);
  const byType = countMap(v.active_by_type);
  const byStatus = countMap(v.providers_by_status);
  const stale = v.stale_providers.map(parseStaleProvider);
  const recent = v.recent_matches.map(parseMatchItem);
  const lastUpdate = nul(v.last_update_at, str);
  const kev = nul(v.kev_catalog_version, str);
  if (!nums || !byType || !byStatus || !allOk(stale) || !allOk(recent) || lastUpdate === undefined || kev === undefined) return null;
  const [total, active, enabled, mTotal, mActive, signals, vulns] = nums as [number, number, number, number, number, number, number];
  return {
    indicators_total: total, indicators_active: active, active_by_type: byType, providers_by_status: byStatus,
    providers_enabled: enabled, stale_providers: stale, last_update_at: lastUpdate ?? null, matches_total: mTotal,
    matches_active: mActive, intel_signals: signals, recent_matches: recent, vulnerabilities: vulns,
    kev_catalog_version: kev ?? null,
  };
}

function parseVuln(v: unknown): VulnItem | null {
  if (!isRec(v)) return null;
  const text = textFields(v, ["cve_id", "vendor", "product", "name", "short_description", "required_action", "catalog_version"]);
  const added = nul(v.date_added, str);
  const due = nul(v.due_date, str);
  const ransomware = nul(v.known_ransomware_use, str);
  const cwes = strings(v.cwes);
  const withdrawn = bool(v.withdrawn);
  if (!text || !cwes || withdrawn === null || added === undefined || due === undefined || ransomware === undefined) return null;
  const [cve_id, vendor, product, name, short_description, required_action, catalog_version] = text as [string, string, string, string, string, string, string];
  return {
    cve_id, vendor, product, name, date_added: added ?? null, due_date: due ?? null, short_description, required_action,
    known_ransomware_use: ransomware ?? null, cwes, catalog_version, withdrawn,
  };
}

export const parseVulnPage = (v: unknown): VulnPage | null => parsePage(v, parseVuln);

// --------------------------------------------------------------------------- filters / requests

/** Mirrors the server: only these characters, 1-253 long (anything else is a 422). */
const Q_PATTERN = /^[A-Za-z0-9.:/_\-[\]%?=&]+$/;

export type QueryCheck = { ok: true; value: string } | { ok: false };

/** Trims and validates the free-text search box; empty means "no search". */
export function checkQuery(raw: string): QueryCheck {
  const value = raw.trim();
  if (value === "") return { ok: true, value: "" };
  return value.length <= Q_MAX && Q_PATTERN.test(value) ? { ok: true, value } : { ok: false };
}

export interface IndicatorFilters {
  type: IndicatorType | "";
  provider: string;
  status: IndicatorStatusFilter;
  q: string;
  sort: IndicatorSort;
}

export const EMPTY_INDICATOR_FILTERS: IndicatorFilters = { type: "", provider: "", status: "active", q: "", sort: "updated_at" };

export interface MatchFilters {
  field: MatchField | "";
  method: MatchMethod | "";
  status: MatchStatusFilter;
  origin: SignalOrigin | "";
  provider: string;
  indicatorType: IndicatorType | "";
}

export const EMPTY_MATCH_FILTERS: MatchFilters = { field: "", method: "", status: "active", origin: "", provider: "", indicatorType: "" };

export interface VulnFilters {
  q: string;
  ransomware: RansomwareFilter;
}

export const EMPTY_VULN_FILTERS: VulnFilters = { q: "", ransomware: "" };

/** True when a narrowing filter differs from the default (the sort order does not narrow). */
export const isIndicatorFiltered = (f: IndicatorFilters): boolean =>
  f.type !== "" || f.provider !== "" || f.status !== "active" || f.q !== "";
export const isMatchFiltered = (f: MatchFilters): boolean =>
  f.field !== "" || f.method !== "" || f.status !== "active" || f.origin !== "" || f.provider !== "" || f.indicatorType !== "";
export const isVulnFiltered = (f: VulnFilters): boolean => f.q !== "" || f.ransomware !== "";

export function buildIndicatorQuery(f: IndicatorFilters, offset: number, limit = PAGE_SIZE): string {
  const p = new URLSearchParams();
  if (f.type) p.set("type", f.type);
  if (f.provider) p.set("provider", f.provider);
  p.set("status", f.status);
  if (f.q) p.set("q", f.q);
  p.set("sort", f.sort);
  p.set("limit", String(limit));
  p.set("offset", String(offset));
  return p.toString();
}

export function buildMatchQuery(f: MatchFilters, offset: number, limit = PAGE_SIZE): string {
  const p = new URLSearchParams();
  if (f.field) p.set("field", f.field);
  if (f.method) p.set("method", f.method);
  p.set("status", f.status);
  if (f.provider) p.set("provider", f.provider);
  if (f.indicatorType) p.set("indicator_type", f.indicatorType);
  if (f.origin) p.set("origin", f.origin);
  p.set("limit", String(limit));
  p.set("offset", String(offset));
  return p.toString();
}

export function buildVulnQuery(f: VulnFilters, offset: number, limit = PAGE_SIZE): string {
  const p = new URLSearchParams();
  if (f.q) p.set("q", f.q);
  if (f.ransomware) p.set("ransomware", f.ransomware);
  p.set("limit", String(limit));
  p.set("offset", String(offset));
  return p.toString();
}

const BASE = "/api/v1/intelligence";
const withSignal = (signal?: AbortSignal) => (signal ? { signal } : {});

export const getSummary = (request: RequestFn, signal?: AbortSignal) =>
  request(`${BASE}/summary`, { parse: parseSummary, ...withSignal(signal) });
export const getProviders = (request: RequestFn, signal?: AbortSignal) =>
  request(`${BASE}/providers`, { parse: parseProviderList, ...withSignal(signal) });
export const getProvider = (request: RequestFn, id: string, signal?: AbortSignal) =>
  request(`${BASE}/providers/${encodeURIComponent(id)}`, { parse: parseProviderDetail, ...withSignal(signal) });
/** Only QUEUES a refresh (202); the intelligence worker performs it later. */
export const queueRefresh = (request: RequestFn, id: string) =>
  request(`${BASE}/providers/${encodeURIComponent(id)}/refresh`, { method: "POST", parse: parseQueued });
export const listIndicators = (request: RequestFn, f: IndicatorFilters, offset: number, signal?: AbortSignal) =>
  request(`${BASE}/indicators?${buildIndicatorQuery(f, offset)}`, { parse: parseIndicatorPage, ...withSignal(signal) });
export const getIndicator = (request: RequestFn, id: string, signal?: AbortSignal) =>
  request(`${BASE}/indicators/${encodeURIComponent(id)}`, { parse: parseIndicatorDetail, ...withSignal(signal) });
export const listMatches = (request: RequestFn, f: MatchFilters, offset: number, signal?: AbortSignal) =>
  request(`${BASE}/matches?${buildMatchQuery(f, offset)}`, { parse: parseMatchPage, ...withSignal(signal) });
export const listVulnerabilities = (request: RequestFn, f: VulnFilters, offset: number, signal?: AbortSignal) =>
  request(`${BASE}/vulnerabilities?${buildVulnQuery(f, offset)}`, { parse: parseVulnPage, ...withSignal(signal) });

// --------------------------------------------------------------------------- helpers

export const isNotFound = (f: ApiFailure): boolean => f.kind === "api" && f.status === 404;
export const isUnavailable = (f: ApiFailure): boolean => f.kind === "api" && f.status === 503;

/** The localized limitation text for an indicator type (the server supplies both languages). */
export const limitationOf = (l: Limitations, locale: string): string => (locale === "en" ? l.en : l.tr);
export const confidenceNoteOf = (l: Limitations, locale: string): string => (locale === "en" ? l.confidence_en : l.confidence_tr);

/** Plain-text rendering of an arbitrary feed attribute value (never HTML). */
export function attributeText(value: unknown, max = 300): string {
  const text =
    typeof value === "string" ? value : typeof value === "number" || typeof value === "boolean" ? String(value) : (JSON.stringify(value) ?? "");
  return text.length > max ? `${text.slice(0, max)}…` : text;
}

/** Only http(s) URLs are made clickable (a feed reference can never become a `javascript:` link). */
export function safeHttpUrl(value: string | null | undefined): string | null {
  if (!value) return null;
  try {
    const u = new URL(value);
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
  } catch {
    return null;
  }
}
