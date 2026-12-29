import { expect, test, type Page } from "@playwright/test";

import { apiFetch, openMenu, overflow, randomPassword, signIn, uniqueName, watchCsp } from "./helpers";

/** UI-03 introduction against the real stack: only a new account's first sign-in opens it, and it only reads. */
async function enter(page: Page, username: string, password: string, next: string) {
  await page.goto(`/login?next=${encodeURIComponent(next)}`);
  await page.getByTestId("login-username").fill(username);
  await page.getByTestId("login-password").fill(password);
  await page.getByTestId("login-submit").click();
}

test("a new account sees the introduction once and keeps its deep link", async ({ page, browser, baseURL }) => {
  test.slow(); // four sign-ins and a user creation: five Argon2id hashes
  const username = uniqueName("welcome"), password = randomPassword();
  await signIn(page, "admin", "/admin/users");
  await expect(page.getByTestId("users-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  await page.getByTestId("new-username").fill(username);
  await page.getByTestId("new-display-name").fill("E2E Welcome");
  await page.getByTestId("new-role").selectOption("analyst");
  await page.getByTestId("new-password").fill(password);
  await page.getByTestId("create-user-submit").click();
  await expect(page.getByTestId("create-user-success")).toContainText(username);

  const ctx = await browser.newContext({ baseURL: baseURL! }), p = await ctx.newPage();
  const violations = watchCsp(p), writes: string[] = [];
  p.on("request", r => { if (r.method() !== "GET" && r.url().includes("/api/") && !/auth\/(login|logout)$/.test(r.url())) writes.push(r.url()); });
  await enter(p, username, password, "/sensors?x=1");
  await expect(p).toHaveURL(/\/welcome\?step=1&next=%2Fsensors%3Fx%3D1$/, { timeout: 20_000 });
  await expect(p.getByTestId("welcome-role")).toContainText("Analist");
  await p.getByTestId("welcome-next").click();
  await expect(p).toHaveURL(/step=2/);
  // The server edition says that it has no packet capture instead of calling it missing.
  await expect(p.getByTestId("ready-capture")).toHaveAttribute("data-state", "unsupported");
  await expect(p.getByTestId("ready-service")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  await p.reload();
  await expect(p.getByTestId("welcome")).toHaveAttribute("data-step", "2");
  await p.setViewportSize({ width: 390, height: 844 });
  expect(await overflow(p)).toBeLessThanOrEqual(0);
  await p.setViewportSize({ width: 1440, height: 900 });

  // Interrupted by a sign-out: it goes on at the same step.
  await openMenu(p);
  await p.getByRole("button", { name: "Çıkış yap" }).click();
  await expect(p).toHaveURL(/\/login$/, { timeout: 20_000 });
  await enter(p, username, password, "/sensors");
  await expect(p).toHaveURL(/\/welcome\?step=2&next=%2Fsensors$/, { timeout: 20_000 });
  await p.getByTestId("welcome-next").click();
  // Step 2 has no such link either: without this wait the next click could still land on step 2.
  await expect(p.getByTestId("welcome")).toHaveAttribute("data-step", "3");
  await expect(p.getByTestId("welcome-editable").getByRole("link")).toHaveCount(0);
  await p.getByTestId("welcome-next").click();
  await expect(p.getByTestId("welcome")).toHaveAttribute("data-step", "4");
  await p.getByTestId("welcome-finish").click();
  await expect(p).toHaveURL(/\/sensors$/);

  // Another browser knows nothing about the progress, but this is no first sign-in any more.
  const other = await browser.newContext({ baseURL: baseURL! }), q = await other.newPage();
  await enter(q, username, password, "/sensors");
  await expect(q).toHaveURL(/\/sensors$/, { timeout: 20_000 });
  expect(violations).toEqual([]);
  expect(writes).toEqual([]);
  await ctx.close();
  await other.close();
});

test("existing users are not interrupted and can open the introduction from settings", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page, "analyst", "/command-center");
  await openMenu(page);
  await page.getByTestId("nav-welcome").click();
  await expect(page.getByTestId("welcome")).toHaveAttribute("data-step", "1");
  await page.getByTestId("welcome-later").click();
  await expect(page).toHaveURL(/\/command-center$/);
  expect((await apiFetch(page, "/api/v1/auth/session")).status).toBe(200);
});

test("an unknown address gives a 404 page in both languages, with or without a session", async ({ page }) => {
  const res = await page.goto("/no-such-page");
  expect(res?.status()).toBe(404);
  await expect(page.getByTestId("not-found")).toContainText("Bu sayfa bulunamadı");
  await page.getByRole("button", { name: "English (EN)" }).click();
  await expect(page.getByTestId("not-found")).toContainText("This page was not found");
  await signIn(page, "analyst");
  expect((await page.goto("/no-such-page"))?.status()).toBe(404);
});
