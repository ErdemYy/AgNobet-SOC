import { randomBytes } from "node:crypto";

import { expect, type Page } from "@playwright/test";

import { account, type E2ERole } from "./accounts";

export const VIEWPORTS = [
  { name: "mobile", width: 375, height: 812 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "desktop", width: 1440, height: 900 },
] as const;

/** Unique, clearly test-owned names (they persist in the dev database; that is acceptable). */
export const uniqueName = (prefix: string) => `e2e-${prefix}-${randomBytes(4).toString("hex")}`;

/** A policy-compliant random password that never appears in logs or reports. */
export const randomPassword = () => `E2e-${randomBytes(18).toString("base64url")}`;

/** Signs in through the real login form and waits for the post-login page. */
export async function signIn(page: Page, role: E2ERole, next = "/telemetry") {
  const creds = account(role);
  await page.goto(`/login?next=${encodeURIComponent(next)}`);
  await page.getByTestId("login-username").fill(creds.username);
  await page.getByTestId("login-password").fill(creds.password);
  await page.getByTestId("login-submit").click();
  await expect(page).toHaveURL(new RegExp(`${next.replace(/[/]/g, "\\/")}$`), { timeout: 20_000 });
}

/** The one menu of the application: opened from the top bar, or from the bottom bar on a phone. */
export async function openMenu(page: Page) {
  const more = page.locator("[data-testid=nav-more]:visible, [data-testid=nav-more-bottom]:visible").first();
  if (await more.getAttribute("aria-expanded") !== "true") await more.click();
  await expect(page.getByTestId("app-navigation")).toBeVisible();
  return more;
}

/** Inside the application the language is chosen in the menu. */
export async function switchToEnglish(page: Page) {
  const more = await openMenu(page);
  await page.getByRole("button", { name: "English (EN)" }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  if (await more.getAttribute("aria-expanded") === "true") await page.keyboard.press("Escape");
  await expect(page.getByTestId("app-navigation")).toBeHidden();
}

/** Collects Content-Security-Policy violations reported to the console / as page errors. */
export function watchCsp(page: Page): string[] {
  const violations: string[] = [];
  const check = (text: string) => {
    if (/content security policy|refused to (apply|load|execute|connect|frame)/i.test(text)) violations.push(text);
  };
  page.on("console", (msg) => check(msg.text()));
  page.on("pageerror", (err) => check(err.message));
  return violations;
}

/** Same-origin API call made from inside the page (exactly what the app's own code can do). */
export async function apiFetch(page: Page, path: string, init?: { method?: string; body?: unknown }) {
  return page.evaluate(
    async ({ path, init }) => {
      const res = await fetch(path, {
        method: init?.method ?? "GET",
        credentials: "same-origin",
        headers: init?.body === undefined ? {} : { "Content-Type": "application/json" },
        body: init?.body === undefined ? null : JSON.stringify(init.body),
      });
      let body: unknown = null;
      try {
        body = await res.json();
      } catch {
        body = null;
      }
      return { status: res.status, body };
    },
    { path, init },
  );
}

export const overflow = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);

/** SOC tables adapt to the usable content container, including the sidebar. */
export async function expectRecordLayout(page: Page) {
  const width = await page.locator(".soc-page").evaluate(e => e.clientWidth - parseFloat(getComputedStyle(e).paddingLeft) - parseFloat(getComputedStyle(e).paddingRight));
  const header = page.locator('[role="columnheader"]').first();
  if (width > 800) await expect(header).toBeVisible();
  else {
    await expect(header).toBeHidden();
    const cell = page.locator('[role="cell"][data-label]').first();
    await expect(cell).toBeVisible();
    const label = await cell.getAttribute("data-label");
    expect(await cell.evaluate(e => getComputedStyle(e,"::before").content)).toContain(label);
    expect(await cell.evaluate(e => getComputedStyle(e).display)).toBe("flex");
  }
}
