import path from "node:path";
import { fileURLToPath } from "node:url";

import { defineConfig, devices } from "@playwright/test";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "../..");

/**
 * Smoke tests against the real stack: production web build + real API
 * (which in turn needs `docker compose up -d` and migrations applied).
 * Run `pnpm build` first.
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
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
