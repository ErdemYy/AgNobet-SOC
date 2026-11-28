import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

export const WEB_ROOT = path.resolve(here, "..");
export const REPO_ROOT = path.resolve(WEB_ROOT, "../..");
/** Git-ignored (test-results/); holds the random credentials created by scripts/e2e_accounts.py. */
export const ACCOUNTS_FILE = process.env.PW_ACCOUNTS_FILE??path.join(WEB_ROOT, "test-results", ".e2e-accounts.json");

export type E2ERole = "admin" | "analyst";

export interface E2EAccount {
  id: string;
  username: string;
  password: string;
}

export function account(role: E2ERole): E2EAccount {
  const state = JSON.parse(readFileSync(ACCOUNTS_FILE, "utf-8")) as { accounts: Record<E2ERole, E2EAccount> };
  return state.accounts[role];
}
