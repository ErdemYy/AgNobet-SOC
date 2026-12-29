/**
 * Backend health probing. The browser calls the API's `/health/ready` endpoint
 * and this module turns the *actual* response into a UI state. Nothing here is
 * hardcoded: a missing, malformed or failed response is reported as such.
 */

import { RESOURCE_STEPS, type ResourceState } from "./resource-state";

export type ComponentState = "up" | "degraded" | "down" | "unknown" | "not_used";
/**
 * `restricted`: the API and its store are ready, but the profile runs with declared design
 * restrictions (for example the Windows profile: live Suricata/Zeek blocked). It is not a fault.
 * `degraded`: a real dependency failed (HTTP 503).
 */
export type ConnectionState = "checking" | "connected" | "restricted" | "degraded" | "disconnected";
export type StoreKind = "local_json_store";

export interface BackendHealth {
  state: ConnectionState;
  /** ISO timestamp of the last completed probe, or null before the first one. */
  checkedAt: string | null;
  api: ComponentState;
  database: ComponentState;
  redis: ComponentState;
  /** Which store the "database" check measured; absent = the server did not say (PostgreSQL profile). */
  databaseKind?: StoreKind;
  /** Declared restriction codes from the server; absent when the server declares none. */
  restrictions?: string[];
  /**
   * Security warnings from read-only preflights (for example Npcap not in the reviewed admin-only
   * configuration). They do not make the API unready; they explain why a gated capability is off.
   */
  warnings?: string[];
  /** Release version the API reports (single source: apps/web/package.json); null = the server could not tell. */
  version?: string | null;
  /** How much room the computer has (Windows profile); absent when the server does not measure it. */
  resources?: ResourceState;
}

export const INITIAL_HEALTH: BackendHealth = {
  state: "checking",
  checkedAt: null,
  api: "unknown",
  database: "unknown",
  redis: "unknown",
};

interface ReadyBody {
  status: "ready" | "not_ready";
  checks: { database: { status: string; kind?: string }; redis: { status: string } };
  mode?: "restricted";
  restrictions?: string[];
  warnings?: string[];
  version?: string | null;
  resources?: ResourceState;
}

/** MAJOR.MINOR.PATCH[-rc.N], the only release version shape the build accepts (deploy/professional-live/release_version.py). */
export const RELEASE_VERSION_RE = /^(0|[1-9]\d{0,3})\.(0|[1-9]\d{0,3})\.(0|[1-9]\d{0,3})(-rc\.[1-9]\d{0,2})?$/;

const RESTRICTION_RE = /^[a-z0-9_]{1,64}$/;

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

/** Narrow, defensive validation of the readiness payload. */
export function parseReadyBody(value: unknown): ReadyBody | null {
  if (!isObject(value)) return null;
  const { status, checks } = value;
  if (status !== "ready" && status !== "not_ready") return null;
  if (!isObject(checks)) return null;
  const db = checks.database;
  const rd = checks.redis;
  if (!isObject(db) || typeof db.status !== "string") return null;
  if (!isObject(rd) || typeof rd.status !== "string") return null;
  const body: ReadyBody = { status, checks: { database: { status: db.status }, redis: { status: rd.status } } };
  if (typeof db.kind === "string") body.checks.database.kind = db.kind;
  if (value.mode !== undefined) {
    if (value.mode !== "restricted") return null;
    body.mode = "restricted";
  }
  if (value.restrictions !== undefined) {
    const list = value.restrictions;
    if (!Array.isArray(list) || list.length > 32 || !list.every((r) => typeof r === "string" && RESTRICTION_RE.test(r))) return null;
    body.restrictions = list as string[];
  }
  if (value.warnings !== undefined) {
    const list = value.warnings;
    if (!Array.isArray(list) || list.length > 16 || !list.every((r) => typeof r === "string" && RESTRICTION_RE.test(r))) return null;
    body.warnings = list as string[];
  }
  if (value.version !== undefined) {
    if (value.version !== null && (typeof value.version !== "string" || !RELEASE_VERSION_RE.test(value.version))) return null;
    body.version = value.version;
  }
  if (value.resources !== undefined) {
    const r = value.resources;
    if (!isObject(r) || !RESOURCE_STEPS.includes(r.state as ResourceState["state"])
      || (r.reason !== null && (typeof r.reason !== "string" || !RESTRICTION_RE.test(r.reason)))) return null;
    body.resources = { state: r.state as ResourceState["state"], reason: r.reason as string | null };
  }
  return body;
}

function toComponent(status: string): ComponentState {
  return status === "up" || status === "degraded" || status === "down" || status === "not_used" ? status : "unknown";
}

export interface ProbeOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
  now?: () => Date;
}

export async function probeBackend(baseUrl: string, options: ProbeOptions = {}): Promise<BackendHealth> {
  const { timeoutMs = 5000, fetchImpl = fetch, now = () => new Date() } = options;
  const signals = [AbortSignal.timeout(timeoutMs)];
  if (options.signal) signals.push(options.signal);
  const disconnected: BackendHealth = {
    state: "disconnected",
    checkedAt: null,
    api: "down",
    database: "unknown",
    redis: "unknown",
  };

  let response: Response;
  try {
    response = await fetchImpl(`${baseUrl.replace(/\/+$/, "")}/health/ready`, {
      method: "GET",
      cache: "no-store",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
      signal: AbortSignal.any(signals),
    });
  } catch {
    return { ...disconnected, checkedAt: now().toISOString() };
  }

  let body: ReadyBody | null = null;
  try {
    body = parseReadyBody(await response.json());
  } catch {
    body = null;
  }

  const checkedAt = now().toISOString();
  if (body === null || (response.status !== 200 && response.status !== 503)) {
    // Something answered, but not our API contract. Treat as not connected.
    return { ...disconnected, checkedAt };
  }

  const ready = response.status === 200 && body.status === "ready";
  // A declared restricted mode is only "restricted" while every check is ready; a 503 stays a fault.
  const state: ConnectionState = !ready ? "degraded" : body.mode === "restricted" ? "restricted" : "connected";
  const result: BackendHealth = {
    state,
    checkedAt,
    api: "up",
    database: toComponent(body.checks.database.status),
    redis: toComponent(body.checks.redis.status),
  };
  if (body.checks.database.kind === "local_json_store") result.databaseKind = "local_json_store";
  if (body.restrictions?.length) result.restrictions = body.restrictions;
  if (body.warnings?.length) result.warnings = body.warnings;
  if (body.version !== undefined) result.version = body.version;
  if (body.resources) result.resources = body.resources;
  return result;
}
