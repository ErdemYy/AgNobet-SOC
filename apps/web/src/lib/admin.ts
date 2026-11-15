import { parseUser, type Role, type UserOut } from "./auth";
import { isRec, num, str } from "./validate";
import type { RequestFn } from "./sensors";

/* ------------------------------------------------------------------ users */

export interface UserList {
  items: UserOut[];
}

export function parseUserList(value: unknown): UserList | null {
  if (!isRec(value) || !Array.isArray(value.items)) return null;
  const items = value.items.map(parseUser);
  return items.some((u) => u === null) ? null : { items: items as UserOut[] };
}

export interface NewUser {
  username: string;
  display_name: string;
  role: Role;
  password: string;
}

export interface UserPatch {
  display_name?: string;
  role?: Role;
  is_active?: boolean;
}

export const listUsers = (request: RequestFn, signal?: AbortSignal) =>
  request("/api/v1/admin/users", signal ? { parse: parseUserList, signal } : { parse: parseUserList });
export const createUser = (request: RequestFn, body: NewUser) =>
  request("/api/v1/admin/users", { method: "POST", body, parse: parseUser });
export const patchUser = (request: RequestFn, id: string, body: UserPatch) =>
  request(`/api/v1/admin/users/${encodeURIComponent(id)}`, { method: "PATCH", body, parse: parseUser });
export const resetPassword = (request: RequestFn, id: string, password: string) =>
  request(`/api/v1/admin/users/${encodeURIComponent(id)}/password`, {
    method: "POST",
    body: { password },
    parse: () => true as const,
  });
export const revokeSessions = (request: RequestFn, id: string) =>
  request(`/api/v1/admin/users/${encodeURIComponent(id)}/sessions/revoke`, {
    method: "POST",
    parse: (v) => (isRec(v) && num(v.revoked) !== null ? { revoked: v.revoked as number } : null),
  });
export const activeSessions = (request: RequestFn, id: string) =>
  request(`/api/v1/admin/users/${encodeURIComponent(id)}/sessions`, {
    parse: (v) => (isRec(v) && num(v.active_sessions) !== null ? { active_sessions: v.active_sessions as number } : null),
  });

/* ---- client-side form checks (hints only; the API is authoritative) ---- */

export const USERNAME_RE = /^[a-z0-9][a-z0-9._-]{2,63}$/;
export const MIN_PASSWORD = 12;
export const MAX_PASSWORD = 128;

export type PasswordProblem = "too_short" | "too_long" | "contains_username";

/** Mirrors the API's length / username checks; "too common" is only known server-side. */
export function passwordProblems(password: string, username: string): PasswordProblem[] {
  const problems: PasswordProblem[] = [];
  if (password.length < MIN_PASSWORD) problems.push("too_short");
  if (password.length > MAX_PASSWORD) problems.push("too_long");
  if (username && password.toLowerCase().includes(username.toLowerCase())) problems.push("contains_username");
  return problems;
}

export type UserFormError = "username" | "display_name" | "password";

export function validateNewUser(values: { username: string; display_name: string; password: string }): UserFormError[] {
  const errors: UserFormError[] = [];
  if (!USERNAME_RE.test(values.username.trim().toLowerCase())) errors.push("username");
  const name = values.display_name.trim();
  if (name.length < 1 || name.length > 128) errors.push("display_name");
  if (passwordProblems(values.password, values.username.trim().toLowerCase()).length > 0) errors.push("password");
  return errors;
}

/* ------------------------------------------------------------------ audit */

export const AUDIT_OUTCOMES = ["success", "failure", "denied"] as const;
export type AuditOutcome = (typeof AUDIT_OUTCOMES)[number];

/** Action prefixes the filter offers (dotted-prefix match on the API). */
export const AUDIT_ACTION_PREFIXES = ["auth", "user", "sensor", "access"] as const;

export type AuditDetailValue = string | number | boolean | null;

export interface AuditItem {
  id: string;
  occurred_at: string;
  actor_type: string;
  actor_id: string;
  action: string;
  target_type: string | null;
  target_id: string | null;
  outcome: string;
  request_id: string | null;
  details: Record<string, AuditDetailValue>;
}

export interface AuditPage {
  items: AuditItem[];
  total: number;
  limit: number;
  offset: number;
}

function parseDetails(value: unknown): Record<string, AuditDetailValue> | null {
  if (!isRec(value)) return null;
  const out: Record<string, AuditDetailValue> = {};
  for (const [k, v] of Object.entries(value)) {
    // Non-scalar values are shown as compact JSON instead of being dropped.
    out[k] = v === null || typeof v === "string" || typeof v === "number" || typeof v === "boolean" ? v : JSON.stringify(v);
  }
  return out;
}

export function parseAuditItem(value: unknown): AuditItem | null {
  if (!isRec(value)) return null;
  const id = str(value.id);
  const at = str(value.occurred_at);
  const actorType = str(value.actor_type);
  const actorId = str(value.actor_id);
  const action = str(value.action);
  const outcome = str(value.outcome);
  const details = parseDetails(value.details ?? {});
  const tt = value.target_type ?? null;
  const ti = value.target_id ?? null;
  const rid = value.request_id ?? null;
  if (!id || !at || actorType === null || actorId === null || !action || !outcome || !details) return null;
  if ((tt !== null && typeof tt !== "string") || (ti !== null && typeof ti !== "string") || (rid !== null && typeof rid !== "string")) return null;
  return {
    id,
    occurred_at: at,
    actor_type: actorType,
    actor_id: actorId,
    action,
    target_type: tt,
    target_id: ti,
    outcome,
    request_id: rid,
    details,
  };
}

export function parseAuditPage(value: unknown): AuditPage | null {
  if (!isRec(value) || !Array.isArray(value.items)) return null;
  const total = num(value.total);
  const limit = num(value.limit);
  const offset = num(value.offset);
  if (total === null || limit === null || offset === null) return null;
  const items = value.items.map(parseAuditItem);
  if (items.some((i) => i === null)) return null;
  return { items: items as AuditItem[], total, limit, offset };
}

export interface AuditFilters {
  action: string;
  outcome: string;
  actor_id: string;
}

export const EMPTY_AUDIT_FILTERS: AuditFilters = { action: "", outcome: "", actor_id: "" };
export const AUDIT_PAGE_SIZE = 25;

export function buildAuditQuery(filters: AuditFilters, offset: number, limit = AUDIT_PAGE_SIZE): string {
  const params = new URLSearchParams();
  if (filters.action) params.set("action", filters.action);
  if (filters.outcome) params.set("outcome", filters.outcome);
  if (filters.actor_id) params.set("actor_id", filters.actor_id);
  params.set("limit", String(Math.min(200, Math.max(1, limit))));
  params.set("offset", String(Math.max(0, offset)));
  return params.toString();
}

export const fetchAudit = (request: RequestFn, filters: AuditFilters, offset: number, signal?: AbortSignal) => {
  const path = `/api/v1/admin/audit?${buildAuditQuery(filters, offset)}`;
  return request(path, signal ? { parse: parseAuditPage, signal } : { parse: parseAuditPage });
};
