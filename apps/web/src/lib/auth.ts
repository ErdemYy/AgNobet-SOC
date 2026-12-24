import { apiRequest, ignoreBody, type ApiFailure, type ApiResult } from "./api";
import { bool, isRec, oneOf, str, strOrNull } from "./validate";

export const ROLES = ["admin", "analyst"] as const;
export type Role = (typeof ROLES)[number];

export interface UserOut {
  id: string;
  username: string;
  display_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
  password_changed_at: string;
}

export interface Session {
  user: UserOut;
  csrf_token: string;
  idle_expires_at: string;
  absolute_expires_at: string;
  /** Present only in the reply to an account's first sign-in. */
  first_login?: boolean;
}

export function parseUser(value: unknown): UserOut | null {
  if (!isRec(value)) return null;
  const role = oneOf(value.role, ROLES);
  const id = str(value.id);
  const username = str(value.username);
  const display = str(value.display_name);
  const active = bool(value.is_active);
  const created = str(value.created_at);
  const changed = str(value.password_changed_at);
  const last = strOrNull(value.last_login_at);
  if (!role || !id || !username || display === null || active === null || !created || !changed || last === undefined) {
    return null;
  }
  return {
    id,
    username,
    display_name: display,
    role,
    is_active: active,
    created_at: created,
    last_login_at: last,
    password_changed_at: changed,
  };
}

export function parseSession(value: unknown): Session | null {
  if (!isRec(value)) return null;
  const user = parseUser(value.user);
  const csrf = str(value.csrf_token);
  const idle = str(value.idle_expires_at);
  const abs = str(value.absolute_expires_at);
  if (!user || !csrf || !idle || !abs) return null;
  return { user, csrf_token: csrf, idle_expires_at: idle, absolute_expires_at: abs, ...(value.first_login === true ? { first_login: true } : {}) };
}

/* ------------------------------------------------------------------ login */

export type LoginError =
  | { kind: "invalid_credentials" }
  | { kind: "rate_limited"; retryAfter: number | null }
  | { kind: "unavailable" }
  | { kind: "network" }
  | { kind: "origin" }
  | { kind: "validation" }
  | { kind: "unknown" };

export type LoginResult = { ok: true; session: Session } | { ok: false; error: LoginError };

/**
 * Maps an API failure to the login screen's error kinds. Unknown user, wrong
 * password and inactive account are deliberately indistinguishable (the API
 * answers all three with the same 401).
 */
export function mapLoginFailure(failure: ApiFailure): LoginError {
  if (failure.kind === "network") return { kind: "network" };
  if (failure.kind === "malformed") return { kind: "unknown" };
  if (failure.status === 401) return { kind: "invalid_credentials" };
  if (failure.status === 429) return { kind: "rate_limited", retryAfter: failure.retryAfter };
  if (failure.status === 503) return { kind: "unavailable" };
  if (failure.status === 422) return { kind: "validation" };
  if (failure.status === 403 && failure.code === "csrf_origin") return { kind: "origin" };
  return { kind: "unknown" };
}

interface CallOptions {
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
}

/**
 * Login is the one call that is deliberately expensive server-side: an
 * Argon2id hash, queued behind the API's bounded hashing pool. On a busy host
 * the generic 10 s budget would report a slow success as "unreachable".
 */
export const LOGIN_TIMEOUT_MS = 30_000;

export async function login(username: string, password: string, options: CallOptions = {}): Promise<LoginResult> {
  const result = await apiRequest("/api/v1/auth/login", {
    method: "POST",
    body: { username: username.trim(), password },
    parse: parseSession,
    timeoutMs: LOGIN_TIMEOUT_MS,
    signal: options.signal,
    fetchImpl: options.fetchImpl,
  });
  return result.ok ? { ok: true, session: result.data } : { ok: false, error: mapLoginFailure(result.failure) };
}

export function fetchSession(options: CallOptions = {}): Promise<ApiResult<Session>> {
  return apiRequest("/api/v1/auth/session", { parse: parseSession, signal: options.signal, fetchImpl: options.fetchImpl });
}

/** Revokes the session server-side (idempotent) and clears the cookie. */
export function logout(csrfToken: string | null, options: CallOptions = {}) {
  return apiRequest("/api/v1/auth/logout", {
    method: "POST",
    csrfToken,
    parse: ignoreBody,
    signal: options.signal,
    fetchImpl: options.fetchImpl,
  });
}
