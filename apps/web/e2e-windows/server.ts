import { spawn } from "node:child_process";
import { appendFileSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";

import { request } from "@playwright/test";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");

/** Starts the API on a new profile, signs both roles in once, and removes the profile at the end. Passwords stay in memory. */
export default async function setup() {
  const dir = mkdtempSync(path.join(tmpdir(), "agnobet-e2e-")), control = path.join(dir, "control.txt");
  const api = spawn(process.env.AGNOBET_PYTHON!, ["-B", path.join(ROOT, "scripts/lab_session/source_server.py"), path.join(dir, "profile"), control],
    { stdio: ["ignore", "pipe", "ignore"], windowsHide: true });
  const line = await new Promise<string>((done, fail) => {
    api.once("exit", code => fail(new Error(`The API ended with ${code}; is the application open?`)));
    createInterface({ input: api.stdout }).once("line", done);
  });
  const secrets = JSON.parse(line) as Record<"admin" | "analyst", string>;
  for (const role of ["admin", "analyst"] as const) {
    const cx = await request.newContext({ baseURL: "http://127.0.0.1:47631", extraHTTPHeaders: { Origin: "http://127.0.0.1:47631" } });
    const res = await cx.post("/api/v1/auth/login", { data: { username: role, password: secrets[role] } });
    if (!res.ok()) throw new Error(`sign-in failed: HTTP ${res.status()}`);
    await cx.storageState({ path: path.join(dir, `${role}.json`) });
    await cx.dispose();
  }
  Object.assign(process.env, { E2E_DIR: dir, E2E_ADMIN: secrets.admin, E2E_ANALYST: secrets.analyst });
  return async () => {
    const ended = new Promise(done => api.once("exit", done));
    appendFileSync(control, "quit\n");
    await Promise.race([ended, new Promise(done => setTimeout(done, 15_000))]);
    if (api.exitCode === null) api.kill();
    rmSync(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 300 });
  };
}
