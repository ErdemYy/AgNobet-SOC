import path from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

import { defineConfig, devices } from "@playwright/test";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "../..");
// Explicit resources are validated before any server or account can be created.
execFileSync("uv", ["run", "python", "scripts/e2e_resources.py"], {
  cwd: repoRoot, stdio: ["ignore", "ignore", "inherit"],
});
const isolated: Record<string, string> = {
  AGNOBET_DATABASE_URL: process.env.AGNOBET_E2E_DATABASE_URL!,
  AGNOBET_REDIS_URL: process.env.AGNOBET_E2E_REDIS_URL!,
  AGNOBET_ENV: "test",
};
Object.assign(process.env, isolated);
const manifest = JSON.parse(readFileSync(path.join(here, ".next/routes-manifest.json"), "utf8")) as {
  rewrites: { afterFiles: {source: string; destination: string}[] };
};
for (const prefix of ["api", "health"]) {
  if (!manifest.rewrites.afterFiles.some(r => r.source === `/${prefix}/:path*` && r.destination === `http://127.0.0.1:8000/${prefix}/:path*`)) {
    throw new Error("Rebuild the production web app against the local test API (:8000) before E2E.");
  }
}
isolated.AGNOBET_API_PORT = "8000";
isolated.AGNOBET_API_INTERNAL_URL = "http://127.0.0.1:8000";

/**
 * End-to-end tests against the real stack: production web build + real API
 * (which in turn needs `docker compose up -d` and migrations applied).
 * Run `pnpm build` first. The browser only talks to the Next origin (:3000);
 * `/api/*` and `/health/*` are rewritten to the API (BFF).
 */
export default defineConfig({
  testDir: "./e2e",
  // Real accounts (random admin + analyst) are created before and removed after the run.
  globalSetup: "./e2e/global-setup.ts",
  globalTeardown: "./e2e/global-teardown.ts",
  // Per-test artifacts live in a sub-folder so the (git-ignored) credentials file
  // and the screenshots in test-results/ are never cleaned by Playwright.
  outputDir: "test-results/artifacts",
  fullyParallel: true,
  // Every sign-in costs one Argon2id hash (64 MiB, CPU-hard) and the API runs
  // at most 4 at once. Locally the default (half the logical CPUs) starts more
  // browsers than a developer machine can feed alongside the stack; CI keeps
  // its default. Override with PW_WORKERS.
  ...(process.env.PW_WORKERS ? { workers: Number(process.env.PW_WORKERS) } : process.env.CI ? {} : { workers: 4 }),
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:3000",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], ...(process.env.PW_CHANNEL ? { channel: process.env.PW_CHANNEL } : {}) },
    },
  ],
  webServer: [
    {
      command: "uv run agnobet-api",
      cwd: repoRoot,
      url: "http://127.0.0.1:8000/health/live",
      reuseExistingServer: false,
      timeout: 60_000,
      env: isolated,
    },
    {
      command: "pnpm start",
      cwd: here,
      url: "http://127.0.0.1:3000",
      reuseExistingServer: false,
      timeout: 60_000,
      env: isolated,
    },
  ],
});
