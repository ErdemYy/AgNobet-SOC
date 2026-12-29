/**
 * Open-redirect guard for the `next` login parameter. Only same-site relative
 * paths are accepted: a single leading `/`, no scheme, no protocol-relative
 * `//host`, no backslashes (browsers treat `\` as `/`), no control characters.
 */

/** Name of the session cookie set by the API (`__Host-` prefix: Secure, Path=/, no Domain). */
export const SESSION_COOKIE = "__Host-agnobet_session";

export const DEFAULT_AFTER_LOGIN = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1" ? "/live" : "/command-center";

/** Routes that require a session (the proxy redirects anonymous visitors from these). */
export const PROTECTED_PREFIXES = ["/command-center", "/welcome", "/orbital", "/overview", "/telemetry", "/detections", "/incidents", "/intelligence", "/ml", "/sensors", "/admin", "/live", "/devices", "/threats", "/model-lab", "/demo"] as const;

export function isProtectedPath(pathname: string): boolean {
  return PROTECTED_PREFIXES.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

// Backslash, ASCII control characters, space and DEL can be reinterpreted by browsers / URL parsers.
const UNSAFE_RAW = /[\\\x00-\x20\x7f]/;
const UNSAFE_DECODED = /[\\\x00-\x1f\x7f]/;

export function sanitizeNext(value: string | null | undefined, fallback: string = DEFAULT_AFTER_LOGIN): string {
  if (typeof value !== "string" || value === "" || value.length > 512) return fallback;
  if (!value.startsWith("/") || value.startsWith("//")) return fallback;
  if (UNSAFE_RAW.test(value)) return fallback;
  let decoded: string;
  try {
    decoded = decodeURIComponent(value);
  } catch {
    return fallback;
  }
  if (decoded.startsWith("//") || UNSAFE_DECODED.test(decoded) || /^\/*[a-z][a-z0-9+.-]*:/i.test(decoded)) {
    return fallback;
  }
  // Final check: resolving against a dummy origin must stay on that origin.
  try {
    const base = "http://agnobet.invalid";
    const url = new URL(value, base);
    if (url.origin !== base) return fallback;
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return fallback;
  }
}

/** Builds `/login?next=…[&reason=…]` for a (sanitized) destination. */
export function loginUrl(next: string, reason?: "expired"): string {
  const params = new URLSearchParams({ next: sanitizeNext(next) });
  if (reason) params.set("reason", reason);
  return `/login?${params.toString()}`;
}
