import { bool, isRec, num, oneOf, str, strOrNull } from "./validate";
import { CERTIFICATE_STATES, CONNECTION_STATES, TRUST_STATES, type TrustState } from "./sensor-operations";

export const SENSOR_KINDS = ["suricata", "zeek"] as const;
export const SENSOR_MODES = ["offline_pcap", "remote"] as const;
export const SENSOR_STATUSES = ["registered", "active", "inactive", "disabled", "error"] as const;
export const SENSOR_CAPABILITIES = ["offline_pcap", "lab_mtls", "lab_heartbeat", "lab_batch"] as const;

export type SensorKind = (typeof SENSOR_KINDS)[number];
export type SensorMode = (typeof SENSOR_MODES)[number];
export type SensorStatus = (typeof SENSOR_STATUSES)[number];
export type SensorCapability = (typeof SENSOR_CAPABILITIES)[number];
export const MODE_CAPABILITIES: Record<SensorMode, readonly SensorCapability[]> = {
  offline_pcap: ["offline_pcap"], remote: ["lab_mtls", "lab_heartbeat", "lab_batch"],
};

/** One data source of the sensor, apart from the sensor's own status. A warning here is never an alarm. */
export const SOURCE_STATES = ["not_installed", "disabled", "not_configured", "waiting", "ok", "interrupted", "missing", "unreadable", "incomplete"] as const;
export type SourceState = (typeof SOURCE_STATES)[number];
export interface SourceHealth {
  state: SourceState;
  warning: boolean;
  since: string | null;
  lastOkAt: string | null;
}

/** null: not reported (an older server, or a sensor without such a source). undefined: malformed. */
export function parseSourceHealth(value: unknown): SourceHealth | null | undefined {
  if (value === undefined || value === null) return null;
  if (!isRec(value) || value.source !== "connection_log") return undefined;
  const state = oneOf(value.state, SOURCE_STATES);
  const warning = bool(value.warning);
  const since = strOrNull(value.since);
  const lastOkAt = strOrNull(value.last_ok_at);
  if (!state || warning === null || since === undefined || lastOkAt === undefined) return undefined;
  if ([since, lastOkAt].some((v) => v !== null && !Number.isFinite(Date.parse(v)))) return undefined;
  if (warning !== (state === "missing" || state === "unreadable" || state === "incomplete")) return undefined;
  return { state, warning, since, lastOkAt };
}

export interface Sensor {
  id: string;
  name: string;
  kind: SensorKind;
  mode: SensorMode;
  status: SensorStatus;
  /** Backend reason code. Presentation uses localized, allow-listed messages. */
  status_reason: string;
  enabled: boolean;
  analyst_visible: boolean;
  engine_version: string | null;
  config_version: string | null;
  description: string | null;
  hostname: string | null;
  network_scope: string | null;
  registered_at: string;
  updated_at: string;
  last_activity_at: string | null;
  last_traffic_at: string | null;
  observation_count: number;
  capabilities?: SensorCapability[];
  trust_state?: TrustState;
  connection_state?: (typeof CONNECTION_STATES)[number];
  certificate_state?: (typeof CERTIFICATE_STATES)[number];
  last_authenticated_heartbeat_at?: string | null;
  active_window_minutes?: number;
  source_health?: SourceHealth;
}

export interface SensorList {
  items: Sensor[];
  active_window_minutes: number;
}

const OPTIONAL_TEXT = [
  "engine_version",
  "config_version",
  "description",
  "hostname",
  "network_scope",
  "last_activity_at",
  "last_traffic_at",
] as const;

export function parseSensor(value: unknown): Sensor | null {
  if (!isRec(value)) return null;
  const kind = oneOf(value.kind, SENSOR_KINDS);
  const mode = oneOf(value.mode, SENSOR_MODES);
  const status = oneOf(value.status, SENSOR_STATUSES);
  const id = str(value.id);
  const name = str(value.name);
  const reason = str(value.status_reason);
  const enabled = bool(value.enabled);
  const visible = bool(value.analyst_visible);
  const registered = str(value.registered_at);
  const updated = str(value.updated_at);
  const count = num(value.observation_count);
  const opt: Record<string, string | null | undefined> = {};
  for (const key of OPTIONAL_TEXT) opt[key] = strOrNull(value[key]);
  if (!kind || !mode || !status || !id || !name || reason === null || enabled === null || visible === null) return null;
  if (!registered || !updated || count === null || Object.values(opt).some((v) => v === undefined)) return null;
  const capabilities = value.capabilities;
  const trust = oneOf(value.trust_state, TRUST_STATES);
  const connection = oneOf(value.connection_state, CONNECTION_STATES);
  const certificate = oneOf(value.certificate_state, CERTIFICATE_STATES);
  const heartbeat = strOrNull(value.last_authenticated_heartbeat_at);
  const window = num(value.active_window_minutes);
  const source = parseSourceHealth(value.source_health);
  if (source === undefined) return null;
  if (capabilities !== undefined && (!Array.isArray(capabilities) || !capabilities.every(c => oneOf(c, SENSOR_CAPABILITIES)))) return null;
  if ((value.trust_state !== undefined && !trust)
    || (value.connection_state !== undefined && !connection)
    || (value.certificate_state !== undefined && !certificate)
    || heartbeat === undefined || (heartbeat !== null && !Number.isFinite(Date.parse(heartbeat)))
    || (connection && ((connection === "not_measured") !== (heartbeat === null)))
    || (value.active_window_minutes !== undefined && (window === null || window < 1))) return null;
  return {
    id,
    name,
    kind,
    mode,
    status,
    status_reason: reason,
    enabled,
    analyst_visible: visible,
    engine_version: opt.engine_version ?? null,
    config_version: opt.config_version ?? null,
    description: opt.description ?? null,
    hostname: opt.hostname ?? null,
    network_scope: opt.network_scope ?? null,
    registered_at: registered,
    updated_at: updated,
    last_activity_at: opt.last_activity_at ?? null,
    last_traffic_at: opt.last_traffic_at ?? null,
    observation_count: count,
    ...(capabilities !== undefined ? { capabilities: capabilities as SensorCapability[] } : {}),
    ...(trust ? { trust_state: trust } : {}),
    ...(connection ? { connection_state: connection } : {}),
    ...(certificate ? { certificate_state: certificate } : {}),
    ...(value.last_authenticated_heartbeat_at !== undefined ? { last_authenticated_heartbeat_at: heartbeat } : {}),
    ...(window !== null ? { active_window_minutes: window } : {}),
    ...(source ? { source_health: source } : {}),
  };
}

export function parseSensorList(value: unknown): SensorList | null {
  if (!isRec(value) || !Array.isArray(value.items)) return null;
  const window = num(value.active_window_minutes);
  if (window === null) return null;
  const items = value.items.map(parseSensor);
  if (items.some((s) => s === null)) return null;
  return { items: items as Sensor[], active_window_minutes: window };
}

export type { RequestFn } from "./api";
import type { RequestFn } from "./api";

export interface SensorInput {
  name: string;
  kind: SensorKind;
  mode: SensorMode;
  engine_version?: string | null;
  config_version?: string | null;
  description?: string | null;
  hostname?: string | null;
  network_scope?: string | null;
  enabled?: boolean;
  analyst_visible?: boolean;
}

export type SensorPatch = Partial<Omit<SensorInput, "kind" | "mode">> & { expected_updated_at?: string };

export const listSensors = (request: RequestFn, signal?: AbortSignal) =>
  request("/api/v1/sensors", signal ? { parse: parseSensorList, signal } : { parse: parseSensorList });
export const getSensor = (request: RequestFn, id: string, signal?: AbortSignal) =>
  request(`/api/v1/sensors/${encodeURIComponent(id)}`, signal ? { parse: parseSensor, signal } : { parse: parseSensor });
export const registerSensor = (request: RequestFn, body: SensorInput) =>
  request("/api/v1/admin/sensors", { method: "POST", body, parse: parseSensor });
export const updateSensor = (request: RequestFn, id: string, body: SensorPatch) =>
  request(`/api/v1/admin/sensors/${encodeURIComponent(id)}`, { method: "PATCH", body, parse: parseSensor });

/* ------------------------------------------------------------- form logic */

const NAME_RE = /^[A-Za-z0-9][A-Za-z0-9 ._-]{1,63}$/;
const VERSION_RE = /^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$/;
const HOST_RE = /^(?=.{1,253}$)[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$/;

export type SensorFieldError = "name" | "engine_version" | "config_version" | "description" | "hostname" | "network_scope";

/** Loose client-side CIDR check (the API is authoritative and rejects host bits / bad masks). */
export function looksLikeCidr(value: string): boolean {
  const m = /^([0-9a-fA-F:.]+)\/(\d{1,3})$/.exec(value);
  if (!m) return false;
  const addr = m[1]!;
  const bits = Number(m[2]);
  if (addr.includes(":")) return /^[0-9a-fA-F:]+$/.test(addr) && bits <= 128;
  const octets = addr.split(".");
  return octets.length === 4 && octets.every((o) => /^\d{1,3}$/.test(o) && Number(o) <= 255) && bits <= 32;
}

export interface SensorFormValues {
  name: string;
  engine_version: string;
  config_version: string;
  description: string;
  hostname: string;
  network_scope: string;
}

export function validateSensorForm(values: SensorFormValues): SensorFieldError[] {
  const errors: SensorFieldError[] = [];
  if (!NAME_RE.test(values.name.trim())) errors.push("name");
  if (values.engine_version.trim() && !VERSION_RE.test(values.engine_version.trim())) errors.push("engine_version");
  if (values.config_version.trim() && !VERSION_RE.test(values.config_version.trim())) errors.push("config_version");
  if (values.description.trim().length > 500) errors.push("description");
  if (values.hostname.trim() && !HOST_RE.test(values.hostname.trim())) errors.push("hostname");
  if (values.network_scope.trim() && !looksLikeCidr(values.network_scope.trim())) errors.push("network_scope");
  return errors;
}

/** Blank optional text becomes `null` (clears the value on PATCH). */
export const blankToNull = (v: string): string | null => (v.trim() === "" ? null : v.trim());

/**
 * Whether an update failure means the record changed since it was loaded. Both the main API and the
 * local Windows API report a stale `expected_updated_at` as `sensor_changed`. A duplicate name is
 * `sensor_conflict` on the main API and `sensor_exists` on the Windows API.
 */
export function isStaleSensorUpdate(code: string | null): boolean {
  return code === "sensor_changed";
}
