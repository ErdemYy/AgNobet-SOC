import path from "node:path";
import { fileURLToPath } from "node:url";

import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests of the Windows interface against the real local API of this checkout, on a new temporary profile.
 * The API reads constructed records (scripts/lab_session/source_server.py): no capture, no adapter, no lab, no network.
 *
 *   AGNOBET_WEB_DIST_DIR=.next-phase5c-<12 hex>   the production build of the Windows interface (see WINDOWS_E2E.md)
 *   AGNOBET_PYTHON                                 the project's own Python
 *   PW_CHANNEL=msedge                              optional: an installed browser
 *
 * The addresses are the product's own (47631 and 47632), so the installed application must be closed; an answer from it
 * would be a different server, and `reuseExistingServer: false` stops the run.
 */
const here = path.dirname(fileURLToPath(import.meta.url));
const dist = process.env.AGNOBET_WEB_DIST_DIR ?? "";
if (!/^\.next-phase5c-[a-f0-9]{12}$/.test(dist) || !process.env.AGNOBET_PYTHON) throw new Error("Set AGNOBET_WEB_DIST_DIR (a Windows build) and AGNOBET_PYTHON.");

export default defineConfig({
  testDir: "./e2e-windows",
  globalSetup: "./e2e-windows/server.ts",
  outputDir: "test-results/windows",
  // The API answers at most 16 connections at a time: two browsers fit, four do not.
  workers: 2,
  // One server and one session. Only the pages, which change nothing, are read side by side; what ends a sign-in comes last.
  projects: [
    { name: "flows", testMatch: /(monitor|replay|screens|trials)\.spec\.ts$/, workers: 1 },
    { name: "lesson", testMatch: /lesson\.spec\.ts$/, workers: 1, dependencies: ["flows"] },   // it monitors; the flows begin with none
    { name: "pages", testMatch: /pages\.spec\.ts$/, dependencies: ["lesson"] },
    { name: "sign-in", testMatch: /signin.*\.spec\.ts$/, workers: 1, dependencies: ["pages"] },
  ],
  forbidOnly: !!process.env.CI,
  retries: 0,
  timeout: 45_000,
  reporter: [["list"], ["json", { outputFile: "test-results/windows.json" }]],
  use: { ...devices["Desktop Chrome"], baseURL: "http://127.0.0.1:47631", ...(process.env.PW_CHANNEL ? { channel: process.env.PW_CHANNEL } : {}), trace: "off", video: "off" },
  webServer: {
    command: "node server.js", cwd: path.join(here, dist, "standalone/apps/web"), url: "http://127.0.0.1:47631/icon.svg", reuseExistingServer: false, timeout: 30_000,
    env: { HOSTNAME: "127.0.0.1", PORT: "47631", NEXT_TELEMETRY_DISABLED: "1", AGNOBET_API_INTERNAL_URL: "http://127.0.0.1:47632" },
  },
});
