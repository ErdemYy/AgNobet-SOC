import { mkdirSync } from "node:fs";
import path from "node:path";

import type { Page } from "@playwright/test";

import { type Replays } from "../src/lib/model-replay";
import type { Trials } from "../src/lib/model-trials";
import { api, expect, idle, ORIGIN, settled, test, untouched } from "./kit";

/** MASTER-14D: the real models play the real sample recordings in the server's own process. Nothing here is constructed. */
const URL = "/api/v1/ml/replay", SHOTS = process.env.E2E_SHOTS, LABEL = "Kayıtlı trafik · Gerçek model analizi";
const read = async (page: Page) => (await api<Replays>(page, URL)).body;
const shot = async (page: Page, name: string) => {
  if (!SHOTS) return;
  mkdirSync(SHOTS, { recursive: true });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
};
const state = (page: Page, s: string | RegExp) => expect(page.getByTestId("replay")).toHaveAttribute("data-state", s, { timeout: 30_000 });
const come = (page: Page, at: number) => expect.poll(async () => Number(await page.getByTestId("replay-position").getAttribute("data-at")), { timeout: 30_000 }).toBeGreaterThanOrEqual(at);
const open = async (page: Page) => {
  await page.goto("/ml#recorded");
  await settled(page);
  await expect(page.getByTestId("replay")).toBeVisible();
};
const start = async (page: Page, recording: string) => {
  if (await page.getByTestId("replay-other").count()) await page.getByTestId("replay-other").click();
  await page.getByTestId(`replay-recording-${recording}`).click();
  await page.getByTestId("replay-start").click();
  await expect(page.getByTestId("replay-recording")).toBeVisible();
  await state(page, "playing");
};
const jump = async (page: Page, share: number) => {
  const track = page.getByTestId("replay-timeline"), box = (await track.boundingBox())!;
  await track.click({ position: { x: box.width * share, y: box.height / 2 } });
};
const fits = async (page: Page) => expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);

test.describe.configure({ mode: "serial" });
test.beforeEach(async ({ page }) => {
  await open(page);
  test.skip(!(await read(page)).models.every(m => m.ready), "the files are not on this computer: python -m research.ai.trials prepare");
});

test("a recording plays, is steered, and nothing live changes", async ({ page, seen }) => {
  await idle(page);
  const before = await untouched(page);
  expect(seen.posts.filter(p => p.startsWith(URL))).toEqual([]);   // reading started nothing
  await expect(page.getByTestId("ai-origin")).toContainText(LABEL);
  await shot(page, "replay-choose");
  await start(page, "mixed-hide-and-seek");
  await page.getByTestId("replay-speed-10").click();
  await expect(page.getByTestId("replay-speed-10")).toHaveAttribute("aria-pressed", "true");
  await come(page, 30);
  await page.getByTestId("replay-toggle").click();
  await state(page, "paused");
  const still = (await read(page)).replay!;
  await page.waitForTimeout(900);
  expect((await read(page)).replay!.at).toBe(still.at);
  await expect(page.getByTestId("replay-toggle")).toHaveText("Oynat");

  await jump(page, 0.4);   // 18:00, three minutes into the malware
  await come(page, 1070);
  await state(page, "paused");   // a jump does not start what was paused
  const there = (await read(page)).replay!;
  expect(there.windows.every(w => w.at + 10 <= there.at)).toBe(true);
  for (const id of ["isolation-forest", "autoencoder", "lightgbm"]) {
    const seenBefore = seen.posts.length;
    await page.getByTestId(`replay-model-${id}`).click();
    const box = page.getByTestId("replay-analysis"), m = there.models[id]!, now = there.now!.models[id]!;
    await expect(box).toHaveAttribute("data-model", id);
    await expect(page.getByTestId("replay-now")).toHaveAttribute("data-score", String(now.score));
    for (const k of ["both", "onlyModel", "onlyRules"] as const) await expect(page.getByTestId(`replay-${k}`)).toHaveText(String(m.comparison![k]));
    await expect(page.getByTestId("trial-chart")).toHaveAttribute("data-points", String(there.windows.length));
    expect(seen.posts.length).toBe(seenBefore);   // another model is another view, not another run
  }
  const posts = seen.posts.length;
  await page.getByTestId("replay-model-together").click();   // MASTER-15: the three on one time axis
  for (const id of ["isolation-forest", "autoencoder", "lightgbm"]) {
    await expect(page.getByTestId(`row-score-${id}`)).toHaveAttribute("data-score", String(there.now!.models[id]!.score));
    await expect(page.getByTestId(`row-${id}`)).toHaveAttribute("data-points", String(there.windows.length));
  }
  await expect(page.getByTestId("rows-rules")).toHaveAttribute("data-count", String(there.rules!.periods.length));
  await expect(page.getByTestId("ai-origin")).toContainText(LABEL);
  await shot(page, "replay-together");
  for (const width of [820, 390, 360]) { await page.setViewportSize({ width, height: 844 }); await fits(page); }
  await shot(page, "replay-together-360");
  await page.setViewportSize({ width: 1280, height: 720 });
  expect(seen.posts.length).toBe(posts);
  await page.getByTestId("replay-model-lightgbm").click();
  await expect(page.getByTestId("replay-now")).toHaveAttribute("data-state", "over");
  await expect(page.getByTestId("replay-said")).toContainText("tek başına saldırı olduğunu kanıtlamaz");
  await expect(page.getByTestId("ai-origin")).toBeInViewport();
  await shot(page, "replay-paused");
  await page.getByTestId("replay-toggle").click();
  await state(page, "playing");
  await come(page, there.at + 20);
  await page.getByTestId("replay-stop").click();
  await state(page, "stopped");
  await expect(page.getByTestId("replay-toggle")).toHaveCount(0);
  await page.getByTestId("replay-restart").click();
  await state(page, "playing");
  expect((await read(page)).replay!.at).toBeLessThan(60);
  expect(await untouched(page)).toBe(before);
});

test("at the end the player and the one-shot trial have the same numbers", async ({ page }) => {
  await start(page, "mixed-hakai");
  await page.getByTestId("replay-timeline").focus();
  await page.keyboard.press("PageUp");
  await come(page, 60);
  await page.keyboard.press("End");
  await state(page, "completed");
  const r = (await read(page)).replay!;
  await expect(page.getByTestId("replay-headline")).toContainText("olağan dışı bölüm");
  await shot(page, "replay-end");
  await page.getByTestId("replay-once").locator("summary").first().click();
  await page.getByTestId("trial-recording-mixed-hakai").click();
  await page.getByTestId("trial-model-lightgbm").click();
  await page.getByTestId("trial-start").click();
  await expect(page.getByTestId("trial-result")).toHaveAttribute("data-recording", "mixed-hakai", { timeout: 40_000 });
  const t = (await api<Trials>(page, "/api/v1/ml/trials")).body.trial!.result!, m = r.models.lightgbm!;
  expect(r.windows.map(w => ({ at: w.at, ...w.models.lightgbm }))).toEqual(t.series);
  expect(m.changed.map(p => [p.from, p.to, p.peak, p.contributions])).toEqual(t.unusual.map(p => [p.from, p.to, p.peak, p.contributions]));
  expect([m.comparison, m.marked, r.rules, r.seconds]).toEqual([t.comparison, t.marked, t.rules, t.seconds]);
});

for (const [name, width, height] of [["small", 360, 740], ["phone", 390, 844], ["tablet", 820, 1180], ["desk", 1440, 900]] as const)
  test(`no sideways scrolling and nothing cut off: ${name}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await fits(page);
    await start(page, "mixed-hide-and-seek");
    await jump(page, 0.4);
    await come(page, 1070);
    await page.getByTestId("replay-toggle").click();
    await state(page, "paused");
    await page.getByTestId("replay-model-isolation-forest").click();
    await fits(page);
    for (const b of await page.locator(".pb-controls button, .pb-models button").all()) {
      const box = (await b.boundingBox())!;
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width).toBeLessThanOrEqual(width);
    }
    await shot(page, `replay-${name}`);
    await page.getByTestId("replay-detail").locator("summary").click();
    await fits(page);
    if (name === "phone" || name === "desk") await shot(page, `replay-${name}-detail`);
  });

test.describe("with a finger, and with less movement", () => {
  test.use({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 } });
  test("every control is large enough", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await start(page, "normal-2");
    for (const b of await page.locator(".pb-controls button, .pb-models button, .pb-title button, .pb-track").all()) expect((await b.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    expect(await page.locator(".pb-played").evaluate(e => getComputedStyle(e).transitionDuration)).toMatch(/^(0s|0\.0+1s|1e-0?5s|0\.01ms)/);
  });
});

test.describe("English, as an analyst", () => {
  test.use({ role: "analyst", lang: "en" });
  test("somebody else's playback is not shown, and this one waits for it", async ({ page }) => {
    const v = await read(page);
    expect(v.replay).toBeNull();
    expect(v.busy).toBe(true);
    await expect(page.getByTestId("replay-start")).toBeDisabled();
    await expect(page.getByTestId("ai-origin")).toContainText("Recorded traffic · Real model analysis");
    await shot(page, "replay-english");
  });
});

test("a playback ends with its sign-in", async ({ browser, page }) => {
  await page.getByTestId("replay-stop").click();
  await state(page, "stopped");
  const context = await browser.newContext({ baseURL: ORIGIN, storageState: { cookies: [], origins: [] } });
  const login = async () => expect((await context.request.post("/api/v1/auth/login", { headers: { Origin: ORIGIN }, data: { username: "analyst", password: process.env.E2E_ANALYST! } })).ok()).toBe(true);
  await login();
  const other = await context.newPage();
  await open(other);
  await start(other, "normal-1");
  expect((await read(page)).busy).toBe(true);
  const csrf = (await api<{ csrf_token: string }>(other, "/api/v1/auth/session")).body.csrf_token;
  await context.request.post("/api/v1/auth/logout", { headers: { Origin: ORIGIN, "X-CSRF-Token": csrf }, data: {} });
  await expect.poll(async () => (await read(page)).busy, { timeout: 5_000 }).toBe(false);
  await login();   // one sign-in per user: this test ended the one that the other specs share, so it leaves a new one
  await context.storageState({ path: path.join(process.env.E2E_DIR!, "analyst.json") });
  await context.close();
});
