import path from "node:path";
import { fileURLToPath } from "node:url";

import { loadEnvConfig } from "@next/env";
import type { NextConfig } from "next";

import { resolveApiOrigin } from "./src/lib/api-origin";
import { assertProfileOrigin } from "./src/lib/data-profile";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "../..");

// The monorepo keeps a single `.env` at the repository root.
loadEnvConfig(repoRoot);

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  // The nonce-based Content-Security-Policy is added per request by src/proxy.ts.
];

// BFF: the browser only talks to this origin; `/api/*` and `/health/*` are
// forwarded to the API (server-only address, never NEXT_PUBLIC_*).
const apiOrigin = resolveApiOrigin(process.env.AGNOBET_API_INTERNAL_URL);
// DEMO fixtures and real data never share a build (fails the build/start when mixed).
assertProfileOrigin(process.env.NEXT_PUBLIC_AGNOBET_DATA_PROFILE, apiOrigin);
const distDir=process.env.AGNOBET_WEB_DIST_DIR??".next";
if(!/^\.next(?:-phase5c-[a-f0-9]{12})?$/.test(distDir))throw new Error("Dedicated Next build directory required");
const windowsLive = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1";

const nextConfig: NextConfig = {
  distDir,
  // Windows package (Phase 4J): the install folder must stay read-only at run time. Next would otherwise write its
  // ISR/route cache (server/route-cache, e.g. the icon.svg metadata route) and the image optimizer cache
  // (cache/images) under distDir. Keep the route cache in memory only and serve images as shipped (local files).
  ...(windowsLive ? { output: "standalone", experimental: { isrFlushToDisk: false }, images: { unoptimized: true } } : {}),
  reactStrictMode: true,
  poweredByHeader: false,
  turbopack: { root: repoRoot },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${apiOrigin}/api/:path*` },
      { source: "/health/:path*", destination: `${apiOrigin}/health/:path*` },
    ];
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
