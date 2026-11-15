import { execFileSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import path from "node:path";

import { ACCOUNTS_FILE, REPO_ROOT } from "./accounts";

/**
 * Creates one random ADMIN and one random ANALYST (plus the two offline
 * sensors if missing) in the real database. Credentials land in a git-ignored
 * file and are never printed.
 */
export default function globalSetup() {
  mkdirSync(path.dirname(ACCOUNTS_FILE), { recursive: true });
  execFileSync("uv", ["run", "python", "scripts/e2e_accounts.py", "setup", "--state", ACCOUNTS_FILE], {
    cwd: REPO_ROOT,
    stdio: ["ignore", "ignore", "inherit"],
  });
}
