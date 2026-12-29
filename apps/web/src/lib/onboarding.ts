import type { UserOut } from "./auth";
import { DEFAULT_AFTER_LOGIN, sanitizeNext } from "./safe-redirect";

/**
 * UI-03 introduction. It only explains the product: finishing or leaving it grants nothing, starts nothing and is not
 * a network authorization. Progress is a step number and a word, kept per account id in this browser. Account ids are
 * random and belong to one profile, so accounts and profiles never share progress. No name, password or address.
 */
export const WELCOME_PATH = "/welcome";
export const STEPS = ["start", "system", "privacy", "finish"] as const;
export type StepId = (typeof STEPS)[number];
/** `open`: begun, not finished. `later`: put off by the user; it is never opened by itself again. */
export type WelcomeStatus = "open" | "later" | "done";
export interface WelcomeProgress { status: WelcomeStatus; step: number }

const key = (userId: string) => `agnobet.welcome.v1.${userId}`;
export const clampStep = (v: unknown): number => {
  const n = typeof v === "string" && /^\d$/.test(v) ? Number(v) : typeof v === "number" ? v : 1;
  return Number.isInteger(n) && n >= 1 && n <= STEPS.length ? n : 1;
};

export function readProgress(userId: string): WelcomeProgress | null {
  try {
    const v: unknown = JSON.parse(window.localStorage.getItem(key(userId)) ?? "null");
    if (typeof v !== "object" || v === null) return null;
    const { status, step } = v as Record<string, unknown>;
    return status === "open" || status === "later" || status === "done" ? { status, step: clampStep(step) } : null;
  } catch {
    return null;
  }
}

export function saveProgress(userId: string, progress: WelcomeProgress): void {
  try { window.localStorage.setItem(key(userId), JSON.stringify(progress)); } catch { /* private mode: the address keeps the step */ }
}

/** Where the introduction leads: the page the user asked for, never the introduction itself. */
export function welcomeTarget(next: string | null | undefined): string {
  const to = sanitizeNext(next);
  return to === WELCOME_PATH || to.startsWith(`${WELCOME_PATH}?`) || to.startsWith(`${WELCOME_PATH}/`) || to.startsWith(`${WELCOME_PATH}#`)
    ? DEFAULT_AFTER_LOGIN : to;
}

export function welcomeUrl(step: number, next?: string): string {
  const params = new URLSearchParams({ step: String(clampStep(step)) });
  const to = welcomeTarget(next);
  if (to !== DEFAULT_AFTER_LOGIN) params.set("next", to);
  return `${WELCOME_PATH}?${params.toString()}`;
}

/**
 * The page after a sign-in. Only an account's very first sign-in opens the introduction, and an unfinished one goes on
 * where it stopped. Everyone else goes straight to the requested page.
 */
export function afterLogin(user: Pick<UserOut, "id">, firstLogin: boolean, next: string): string {
  const to = sanitizeNext(next);
  if (to.startsWith(WELCOME_PATH)) return to;
  const known = readProgress(user.id);
  if (known?.status === "open") return welcomeUrl(known.step, to);
  if (known || !firstLogin) return to;
  saveProgress(user.id, { status: "open", step: 1 });
  return welcomeUrl(1, to);
}
