/**
 * Telemetry API client (Phase 1: offline PCAP analysis, NOT a live feed).
 *
 * The browser calls `/api/v1/telemetry/*` on its own origin (the Next.js BFF
 * rewrite forwards it to the API; the session cookie travels implicitly). Every payload is
 * validated defensively: a malformed body yields a typed failure instead of
 * partially trusted data, and nothing here ever fabricates a value.
 */

import { LOCAL_CLOCK, localStamp } from "./clock-zone";
import { utcQueryBound, validUtcRange } from "./utc-range";

export type EventEngine = "suricata" | "zeek";

export const ENGINES: readonly EventEngine[] = ["suricata", "zeek"];
export const EVENT_KINDS = ["flow", "dns", "http", "tls", "ssh", "ids_alert", "other"] as const;
export const DEFAULT_PAGE_SIZE = 50;

export interface StreamHealth {
  reachable: boolean;
  length: number | null;
  lag: number | null;
  pending: number | null;
  consumers: number | null;
  dead_letter_length: number | null;
}

export interface TelemetryHealth {
  state: string;
  database: string;
  stream: StreamHealth;
  total_events: number | null;
  last_persisted_at: string | null;
  mode: string;
}

export interface RunItem {
  id: string;
  status: string;
  classification: string;
  origin: string;
  pcap_name: string;
  pcap_sha256: string | null;
  pcap_size_bytes: number | null;
  pcap_format: string | null;
  packet_count: number | null;
  started_at: string | null;
  analyzed_at: string | null;
  published_at: string | null;
  persisted_at: string | null;
  suricata_version: string | null;
  zeek_version: string | null;
  suricata_status: string | null;
  zeek_status: string | null;
  ruleset: string | null;
  expected_events: number | null;
  published_events: number | null;
  persisted_events: number | null;
  error_code: string | null;
}

export type Counts = Record<string, number>;

export interface TelemetrySummary {
  total_events: number;
  synthetic_events: number;
  by_engine: Counts;
  by_kind: Counts;
  by_app_protocol: Counts;
  first_observed_at: string | null;
  last_observed_at: string | null;
  runs_total: number;
  last_run: RunItem | null;
}

export interface EventItem {
  id: string;
  observed_at: string;
  engine: string;
  kind: string;
  engine_event_type: string;
  app_protocol: string | null;
  transport: string;
  src_ip: string;
  src_port: number | null;
  dst_ip: string;
  dst_port: number | null;
  run_id: string | null;
  origin: string;
  is_synthetic: boolean;
  alert_signature: string | null;
  alert_category: string | null;
}

export type AttributeValue = string | number | boolean | null;

export interface EventSource {
  engine: string;
  engine_version: string | null;
  engine_event_type: string | null;
  engine_record_id: string | null;
  run_id: string | null;
  log_file: string | null;
  line_number: number | null;
  record_sha256: string | null;
  ruleset: string | null;
  evidence_path: string | null;
}

export interface EventProvenance {
  origin: string;
  is_synthetic: boolean;
  producer: string | null;
  producer_version: string | null;
  sensor_id: string | null;
  ingested_at: string | null;
  persisted_at: string | null;
}

export interface EventDetail extends EventItem {
  schema_version: string;
  community_id: string | null;
  attributes: Record<string, AttributeValue>;
  source: EventSource;
  provenance: EventProvenance;
  pcap_name: string | null;
  pcap_sha256: string | null;
}

export interface EventsPage {
  items: EventItem[];
  next_cursor: string | null;
  limit: number;
}

/* ------------------------------------------------------------------ parsing */

type Rec = Record<string, unknown>;

/**
 * Field specs: `s` string, `i` finite number, `b` boolean. A trailing `?` makes
 * the field nullable (null or absent -> null). Wrong types reject the object.
 */
type Spec = "s" | "s?" | "i" | "i?" | "b";

function isRec(value: unknown): value is Rec {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function pick<T>(value: unknown, spec: { [K in keyof T]-?: Spec }): T | null {
  if (!isRec(value)) return null;
  const out: Rec = {};
  for (const [key, kind] of Object.entries(spec) as [string, Spec][]) {
    const raw = value[key];
    const nullable = kind.endsWith("?");
    if (raw === null || raw === undefined) {
      if (!nullable) return null;
      out[key] = null;
      continue;
    }
    const base = kind[0];
    if (base === "s" && typeof raw !== "string") return null;
    if (base === "i" && !(typeof raw === "number" && Number.isFinite(raw))) return null;
    if (base === "b" && typeof raw !== "boolean") return null;
    out[key] = raw;
  }
  return out as T;
}

function parseCounts(value: unknown): Counts | null {
  if (!isRec(value)) return null;
  const out: Counts = {};
  for (const [key, count] of Object.entries(value)) {
    if (typeof count !== "number" || !Number.isFinite(count) || count < 0) return null;
    out[key] = count;
  }
  return out;
}

export function parseHealth(value: unknown): TelemetryHealth | null {
  if (!isRec(value)) return null;
  const stream = pick<StreamHealth>(value.stream, {
    reachable: "b",
    length: "i?",
    lag: "i?",
    pending: "i?",
    consumers: "i?",
    dead_letter_length: "i?",
  });
  const head = pick<Omit<TelemetryHealth, "stream">>(value, {
    state: "s",
    database: "s",
    total_events: "i?",
    last_persisted_at: "s?",
    mode: "s",
  });
  return stream && head ? { ...head, stream } : null;
}

const RUN_SPEC = {
  id: "s",
  status: "s",
  classification: "s",
  origin: "s",
  pcap_name: "s",
  pcap_sha256: "s?",
  pcap_size_bytes: "i?",
  pcap_format: "s?",
  packet_count: "i?",
  started_at: "s?",
  analyzed_at: "s?",
  published_at: "s?",
  persisted_at: "s?",
  suricata_version: "s?",
  zeek_version: "s?",
  suricata_status: "s?",
  zeek_status: "s?",
  ruleset: "s?",
  expected_events: "i?",
  published_events: "i?",
  persisted_events: "i?",
  error_code: "s?",
} as const satisfies { [K in keyof RunItem]-?: Spec };

export function parseRun(value: unknown): RunItem | null {
  return pick<RunItem>(value, RUN_SPEC);
}

export function parseSummary(value: unknown): TelemetrySummary | null {
  if (!isRec(value)) return null;
  const head = pick<Pick<TelemetrySummary, "total_events" | "synthetic_events" | "first_observed_at" | "last_observed_at" | "runs_total">>(
    value,
    { total_events: "i", synthetic_events: "i", first_observed_at: "s?", last_observed_at: "s?", runs_total: "i" },
  );
  const byEngine = parseCounts(value.by_engine);
  const byKind = parseCounts(value.by_kind);
  const byProtocol = parseCounts(value.by_app_protocol);
  if (!head || !byEngine || !byKind || !byProtocol) return null;
  let lastRun: RunItem | null = null;
  if (value.last_run !== null && value.last_run !== undefined) {
    lastRun = parseRun(value.last_run);
    if (!lastRun) return null;
  }
  return { ...head, by_engine: byEngine, by_kind: byKind, by_app_protocol: byProtocol, last_run: lastRun };
}

const EVENT_SPEC = {
  id: "s",
  observed_at: "s",
  engine: "s",
  kind: "s",
  engine_event_type: "s",
  app_protocol: "s?",
  transport: "s",
  src_ip: "s",
  src_port: "i?",
  dst_ip: "s",
  dst_port: "i?",
  run_id: "s?",
  origin: "s",
  is_synthetic: "b",
  alert_signature: "s?",
  alert_category: "s?",
} as const satisfies { [K in keyof EventItem]-?: Spec };

export function parseEvent(value: unknown): EventItem | null {
  return pick<EventItem>(value, EVENT_SPEC);
}

export function parseEventsPage(value: unknown): EventsPage | null {
  if (!isRec(value) || !Array.isArray(value.items)) return null;
  const items: EventItem[] = [];
  for (const raw of value.items) {
    const item = parseEvent(raw);
    if (!item) return null;
    items.push(item);
  }
  const rest = pick<Pick<EventsPage, "next_cursor" | "limit">>(value, { next_cursor: "s?", limit: "i" });
  // An empty-string cursor would loop forever; treat it as "no more pages".
  return rest ? { items, next_cursor: rest.next_cursor || null, limit: rest.limit } : null;
}

function parseAttributes(value: unknown): Record<string, AttributeValue> | null {
  if (value === null || value === undefined) return {};
  if (!isRec(value)) return null;
  const out: Record<string, AttributeValue> = {};
  for (const [key, raw] of Object.entries(value)) {
    if (raw === null || typeof raw === "string" || typeof raw === "boolean") out[key] = raw;
    else if (typeof raw === "number" && Number.isFinite(raw)) out[key] = raw;
    else out[key] = JSON.stringify(raw) ?? null;
  }
  return out;
}

export function parseEventDetail(value: unknown): EventDetail | null {
  if (!isRec(value)) return null;
  const base = parseEvent(value);
  const head = pick<Pick<EventDetail, "schema_version" | "community_id" | "pcap_name" | "pcap_sha256">>(value, {
    schema_version: "s",
    community_id: "s?",
    pcap_name: "s?",
    pcap_sha256: "s?",
  });
  const attributes = parseAttributes(value.attributes);
  const source = pick<EventSource>(value.source, {
    engine: "s",
    engine_version: "s?",
    engine_event_type: "s?",
    engine_record_id: "s?",
    run_id: "s?",
    log_file: "s?",
    line_number: "i?",
    record_sha256: "s?",
    ruleset: "s?",
    evidence_path: "s?",
  });
  const provenance = pick<EventProvenance>(value.provenance, {
    origin: "s",
    is_synthetic: "b",
    producer: "s?",
    producer_version: "s?",
    sensor_id: "s?",
    ingested_at: "s?",
    persisted_at: "s?",
  });
  if (!base || !head || !attributes || !source || !provenance) return null;
  return { ...base, ...head, attributes, source, provenance };
}

/* ------------------------------------------------------------------ filters */

export interface EventFilters {
  engine: "" | EventEngine;
  kind: string;
  protocol: string;
  /** Absolute UTC ISO timestamp or "". */
  since: string;
  until: string;
}

export const EMPTY_FILTERS: EventFilters = { engine: "", kind: "", protocol: "", since: "", until: "" };

export function eventFiltersFromQuery(params: Pick<URLSearchParams, "get">): EventFilters {
  const engine = params.get("engine");
  const kind = params.get("kind");
  const protocol = params.get("protocol");
  const time = (key: string) => utcQueryBound(params.get(key) ?? "");
  return {
    engine: engine === "suricata" || engine === "zeek" ? engine : "",
    kind: EVENT_KINDS.find(value => value === kind) ?? "",
    protocol: protocol && /^[a-z0-9][a-z0-9_.-]{0,31}$/i.test(protocol) ? protocol : "",
    since: time("since"), until: time("until"),
  };
}

export function eventViewQuery(filters: EventFilters, event: string | null): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(filters)) {
    if (value) params.set(name, name === "since" || name === "until" ? utcQueryBound(value) : value);
  }
  if (event) params.set("event", event);
  const query = params.toString();
  return query ? `?${query}` : "";
}

export function hasActiveFilters(filters: EventFilters): boolean {
  return Object.values(filters).some((v) => v !== "");
}

export function buildEventsQuery(
  filters: EventFilters,
  options: { limit?: number; cursor?: string | null } = {},
): string {
  const params = new URLSearchParams();
  if (filters.engine) params.set("engine", filters.engine);
  if (filters.kind) params.set("kind", filters.kind);
  if (filters.protocol) params.set("app_protocol", filters.protocol);
  if (filters.since) params.set("since", utcQueryBound(filters.since));
  if (filters.until) params.set("until", utcQueryBound(filters.until));
  params.set("limit", String(Math.min(200, Math.max(1, options.limit ?? DEFAULT_PAGE_SIZE))));
  if (options.cursor) params.set("cursor", options.cursor);
  return params.toString();
}

/* ------------------------------------------------------------------- client */

export type TelemetryFailure =
  | { kind: "network" }
  | { kind: "timeout" }
  | { kind: "api"; status: number; code: string }
  | { kind: "malformed" };

export type TelemetryResult<T> = { ok: true; data: T } | { ok: false; failure: TelemetryFailure };

/** UI state a failure maps to: unreachable API vs. an API-reported error. */
export function failureState(failure: TelemetryFailure): "disconnected" | "error" {
  return failure.kind === "network" ? "disconnected" : "error";
}

export function failureCode(failure: TelemetryFailure): string {
  if (failure.kind === "api") return failure.code;
  if (failure.kind === "timeout") return "timeout";
  return failure.kind === "network" ? "network_error" : "malformed_response";
}

export interface RequestOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
}

export const TELEMETRY_PREFIX = "/api/v1/telemetry";

async function request<T>(
  baseUrl: string,
  path: string,
  parse: (value: unknown) => T | null,
  options: RequestOptions,
): Promise<TelemetryResult<T>> {
  const { timeoutMs = 8000, fetchImpl = fetch } = options;
  const timeout = AbortSignal.timeout(timeoutMs);
  const signals = [timeout];
  if (options.signal) signals.push(options.signal);

  let response: Response;
  try {
    response = await fetchImpl(`${baseUrl.replace(/\/+$/, "")}${TELEMETRY_PREFIX}${path}`, {
      method: "GET",
      cache: "no-store",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
      signal: AbortSignal.any(signals),
    });
  } catch {
    return { ok: false, failure: { kind: timeout.aborted ? "timeout" : "network" } };
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch {
    if (timeout.aborted) return { ok: false, failure: { kind: "timeout" } };
    body = undefined;
  }

  if (!response.ok) {
    const code = isRec(body) && typeof body.error === "string" && body.error ? body.error : `http_${response.status}`;
    return { ok: false, failure: { kind: "api", status: response.status, code } };
  }

  const data = parse(body);
  return data === null ? { ok: false, failure: { kind: "malformed" } } : { ok: true, data };
}

export function fetchTelemetryHealth(baseUrl: string, options: RequestOptions = {}) {
  return request(baseUrl, "/health", parseHealth, options);
}

export function fetchTelemetrySummary(baseUrl: string, options: RequestOptions = {}) {
  return request(baseUrl, "/summary", parseSummary, options);
}

export function fetchEvents(
  baseUrl: string,
  filters: EventFilters,
  paging: { limit?: number; cursor?: string | null } = {},
  options: RequestOptions = {},
): Promise<TelemetryResult<EventsPage>> {
  if (!validUtcRange(filters)) {
    return Promise.resolve({ ok: false, failure: { kind: "api", status: 422, code: "invalid_time_range" } });
  }
  return request(baseUrl, `/events?${buildEventsQuery(filters, paging)}`, parseEventsPage, options);
}

export function fetchEventDetail(baseUrl: string, id: string, options: RequestOptions = {}) {
  return request(baseUrl, `/events/${encodeURIComponent(id)}`, parseEventDetail, options);
}

/* --------------------------------------------------------------- formatting */

const pad = (n: number, width = 2) => String(n).padStart(width, "0");

/** Deterministic UTC timestamp (no locale dependence, hydration safe). */
export function formatTimestamp(iso: string | null): string | null {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  if (LOCAL_CLOCK) return `${localStamp(d)},${pad(d.getMilliseconds(), 3)}`;
  return (
    `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ` +
    `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}.${pad(d.getUTCMilliseconds(), 3)} UTC`
  );
}

export function truncateHash(hash: string, head = 10, tail = 6): string {
  return hash.length <= head + tail + 1 ? hash : `${hash.slice(0, head)}…${hash.slice(-tail)}`;
}

export function formatEndpoint(ip: string, port: number | null): string {
  if (port === null) return ip;
  return ip.includes(":") ? `[${ip}]:${port}` : `${ip}:${port}`;
}
