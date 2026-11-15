import path from "node:path";
import { fileURLToPath } from "node:url";

import { defineConfig, devices } from "@playwright/test";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "../..");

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
      reuseExistingServer: true,
      timeout: 60_000,
      env: { AGNOBET_ENV: "test" },
    },
    {
      command: "pnpm start",
      cwd: here,
      url: "http://127.0.0.1:3000",
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
});
