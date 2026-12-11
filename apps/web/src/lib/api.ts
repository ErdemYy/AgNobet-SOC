/**
 * Same-origin JSON client for the AğNöbet API (BFF design).
 *
 * The browser only talks to the Next origin: every URL here is relative
 * (`/api/v1/...`) and `next.config.ts` rewrites it to the API. The session lives
 * in an HttpOnly cookie that JavaScript can never read, so authentication is
 * implicit (`credentials: "same-origin"`); the only secret this code handles is
 * the per-session CSRF token, which must accompany every unsafe request.
 */
export type ApiFailure =
  | { kind: "network" }
  | { kind: "api"; status: number; code: string; retryAfter: number | null; fields: string[] }
  | { kind: "malformed" };

export type ApiResult<T> = { ok: true; data: T } | { ok: false; failure: ApiFailure };

export const CSRF_HEADER = "X-CSRF-Token";
const UNSAFE = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export interface ApiRequestOptions<T> {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  /** JSON-encoded, except a Blob, which is sent as-is with its own type (binary uploads such as a PCAP). */
  body?: unknown;
  /** Display name for a Blob upload, sent percent-encoded in a header (never in the URL). */
  uploadName?: string | undefined;
  /** Required by the API for authenticated unsafe requests; attached automatically. */
  csrfToken?: string | null | undefined;
  /** Validates the decoded JSON body (or `null` for 204). Return null to reject it as malformed. */
  parse: (value: unknown) => T | null;
  signal?: AbortSignal | undefined;
  timeoutMs?: number | undefined;
  fetchImpl?: typeof fetch | undefined;
}

export function parseRetryAfter(value: string | null): number | null {
  if (value === null) return null;
  const seconds = Number(value.trim());
  return Number.isInteger(seconds) && seconds > 0 && seconds < 86_400 ? seconds : null;
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions<T>): Promise<ApiResult<T>> {
  const { method = "GET", body, csrfToken, parse, timeoutMs = 10_000, fetchImpl = fetch, uploadName } = options;
  const binary = typeof Blob !== "undefined" && body instanceof Blob;
  const signals = [AbortSignal.timeout(timeoutMs)];
  if (options.signal) signals.push(options.signal);

  const headers: Record<string, string> = { Accept: "application/json" };
  if (binary) {
    headers["Content-Type"] = (body as Blob).type || "application/octet-stream";
    if (uploadName) headers["X-Upload-Name"] = encodeURIComponent(uploadName);
  } else if (body !== undefined) headers["Content-Type"] = "application/json";
  if (UNSAFE.has(method) && csrfToken) headers[CSRF_HEADER] = csrfToken;

  let response: Response;
  try {
    response = await fetchImpl(path, {
      method,
      cache: "no-store",
      credentials: "same-origin",
      headers,
      body: binary ? (body as Blob) : body === undefined ? null : JSON.stringify(body),
      signal: AbortSignal.any(signals),
    });
  } catch {
    return { ok: false, failure: { kind: "network" } };
  }

  let json: unknown = null;
  if (response.status !== 204) {
    try {
      json = await response.json();
    } catch {
      json = undefined;
    }
  }

  if (!response.ok) {
    const rec = typeof json === "object" && json !== null ? (json as Record<string, unknown>) : {};
    const code = typeof rec.error === "string" && rec.error ? rec.error : `http_${response.status}`;
    const fields = Array.isArray(rec.fields) ? rec.fields.filter((f): f is string => typeof f === "string") : [];
    return {
      ok: false,
      failure: { kind: "api", status: response.status, code, retryAfter: parseRetryAfter(response.headers.get("Retry-After")), fields },
    };
  }

  if (response.status === 204) {
    const empty = parse(null);
    return empty === null ? { ok: true, data: undefined as T } : { ok: true, data: empty };
  }
  const data = json === undefined ? null : parse(json);
  return data === null ? { ok: false, failure: { kind: "malformed" } } : { ok: true, data };
}

/** One call through the session-aware request function (CSRF + 401 handling are added for you). */
export interface ApiCall<T> {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  uploadName?: string;
  timeoutMs?: number;
  parse: (value: unknown) => T | null;
  signal?: AbortSignal;
}

/** The authenticated request function exposed by the session context. */
export type RequestFn = <T>(path: string, init: ApiCall<T>) => Promise<ApiResult<T>>;

export const isUnauthorized = (f: ApiFailure): boolean => f.kind === "api" && f.status === 401;
export const isForbidden = (f: ApiFailure): boolean => f.kind === "api" && f.status === 403 && f.code !== "csrf_origin" && f.code !== "csrf_failed";

export function apiFailureCode(f: ApiFailure): string {
  if (f.kind === "api") return f.code;
  return f.kind === "network" ? "network_error" : "malformed_response";
}

/** `parse` for endpoints that return no body (204) or whose body is not needed. */
export const ignoreBody = (): true => true;
