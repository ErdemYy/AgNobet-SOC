/**
 * Server-side address of the AğNöbet API. The browser never sees it: it only
 * talks to the Next origin, and `next.config.ts` rewrites `/api/*` and
 * `/health/*` to this origin (BFF / same-origin design).
 *
 * Read from the server-only `AGNOBET_API_INTERNAL_URL` (never `NEXT_PUBLIC_*`).
 */
export const DEFAULT_API_ORIGIN = "http://127.0.0.1:8000";

/**
 * Validates an API origin: absolute http(s) URL with a host, no credentials,
 * no path / query / fragment. Throws on anything else so a mistyped value fails
 * the build/start instead of silently proxying somewhere unexpected.
 */
export function resolveApiOrigin(raw: string | undefined | null): string {
  const value = raw?.trim();
  if (!value) return DEFAULT_API_ORIGIN;
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    throw new Error("AGNOBET_API_INTERNAL_URL is not a valid URL");
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("AGNOBET_API_INTERNAL_URL must use http: or https:");
  }
  if (url.username || url.password) throw new Error("AGNOBET_API_INTERNAL_URL must not contain credentials");
  if ((url.pathname !== "/" && url.pathname !== "") || url.search || url.hash) {
    throw new Error("AGNOBET_API_INTERNAL_URL must be an origin without path, query or fragment");
  }
  return url.origin;
}

/** The validated internal API origin for server-side code. */
export function apiOrigin(): string {
  return resolveApiOrigin(process.env.AGNOBET_API_INTERNAL_URL);
}
