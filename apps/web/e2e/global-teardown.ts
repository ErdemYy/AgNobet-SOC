import { execFileSync } from "node:child_process";

import { ACCOUNTS_FILE, REPO_ROOT } from "./accounts";

/** Deletes exactly what global setup created (and the credentials file). */
export default function globalTeardown() {
  execFileSync("uv", ["run", "python", "scripts/e2e_accounts.py", "teardown", "--state", ACCOUNTS_FILE], {
    cwd: REPO_ROOT,
    stdio: ["ignore", "ignore", "inherit"],
  });
}
