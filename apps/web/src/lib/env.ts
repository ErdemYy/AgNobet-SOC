/**
 * Public (browser-visible) configuration. Only NEXT_PUBLIC_* values may live
 * here, and they must never contain secrets.
 */
const DEFAULT_API_URL = "http://127.0.0.1:8000";

function validateUrl(raw: string | undefined): string {
  if (!raw) return DEFAULT_API_URL;
  try {
    const url = new URL(raw);
    if (url.protocol !== "http:" && url.protocol !== "https:") return DEFAULT_API_URL;
    return url.origin;
  } catch {
    return DEFAULT_API_URL;
  }
}

export const publicEnv = {
  apiUrl: validateUrl(process.env.NEXT_PUBLIC_AGNOBET_API_URL),
  version: "0.1.0",
} as const;
