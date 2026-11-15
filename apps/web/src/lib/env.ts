/**
 * Public (browser-visible) configuration. Only NEXT_PUBLIC_* values may live
 * here, and they must never contain secrets.
 *
 * The browser no longer needs an API address: it talks to its own origin and
 * `next.config.ts` rewrites `/api/*` and `/health/*` to the API, whose
 * server-only address is `AGNOBET_API_INTERNAL_URL` (see `lib/api-origin.ts`).
 * `NEXT_PUBLIC_AGNOBET_API_URL` is deprecated and ignored.
 */
export const publicEnv = {
  version: "0.1.0",
} as const;
