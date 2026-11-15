/**
 * Backend health probing. The browser calls the API's `/health/ready` endpoint
 * and this module turns the *actual* response into a UI state. Nothing here is
 * hardcoded: a missing, malformed or failed response is reported as such.
 */

export type ComponentState = "up" | "degraded" | "down" | "unknown";
export type ConnectionState = "checking" | "connected" | "degraded" | "disconnected";

export interface BackendHealth {
  state: ConnectionState;
  /** ISO timestamp of the last completed probe, or null before the first one. */
  checkedAt: string | null;
  api: ComponentState;
  database: ComponentState;
  redis: ComponentState;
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
  checks: { database: { status: string }; redis: { status: string } };
}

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
  return { status, checks: { database: { status: db.status }, redis: { status: rd.status } } };
}

function toComponent(status: string): ComponentState {
  return status === "up" || status === "degraded" || status === "down" ? status : "unknown";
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
  return {
    state: ready ? "connected" : "degraded",
    checkedAt,
    api: "up",
    database: toComponent(body.checks.database.status),
    redis: toComponent(body.checks.redis.status),
  };
}
