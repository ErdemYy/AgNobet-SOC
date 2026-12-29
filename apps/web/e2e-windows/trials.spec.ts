import { mkdirSync } from "node:fs";
import path from "node:path";

import { clock, type Trials, type TrialResult } from "../src/lib/model-trials";
import { api, expect, idle, ORIGIN, settled, test, untouched } from "./kit";

/** MASTER-13: the real model files on the real sample recordings, in the server's own process. Nothing here is constructed. */
const URL = "/api/v1/ml/trials", SHOTS = process.env.E2E_SHOTS;
const read = async (page: Parameters<typeof api>[0]) => (await api<Trials>(page, URL)).body;
const shot = async (page: Parameters<typeof api>[0], name: string) => {
  if (!SHOTS) return;
  mkdirSync(SHOTS, { recursive: true });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
};

test.describe.configure({ mode: "serial" });
test.beforeEach(async ({ page }) => {
  await page.goto("/model-lab");
  await settled(page);
  test.skip(!(await read(page)).models.every(m => m.ready), "the files are not on this computer: python -m research.ai.trials prepare");
});

const run = async (page: Parameters<typeof api>[0], model: string, recording: string) => {
  await page.getByTestId(`trial-recording-${recording}`).click();
  await page.getByTestId(`trial-model-${model}`).click();
  await page.getByTestId("trial-start").click();
  await expect(page.getByTestId("trial-running")).toBeVisible();
  await expect(page.getByTestId("trial-result")).toHaveAttribute("data-recording", recording, { timeout: 40_000 });
  await expect(page.getByTestId("trial-result")).toHaveAttribute("data-model", model);
  const trial = (await read(page)).trial!;
  expect(trial).toMatchObject({ model, recording, state: "completed", reason: null });
  return trial.result!;
};
const same = async (page: Parameters<typeof api>[0], r: TrialResult) => {
  const box = page.getByTestId("trial-result");
  await expect(box).toHaveAttribute("data-found", String(r.unusual.length));
  for (const k of ["both", "onlyModel", "onlyRules"] as const) await expect(page.getByTestId(`trial-${k}`)).toHaveText(String(r.comparison[k]));
  for (const p of r.unusual) await expect(page.getByTestId("trial-parts")).toContainText(`${clock(p.from)}–${clock(p.to)}`);
  const chart = page.getByTestId("trial-chart");
  await expect(chart).toHaveAttribute("data-points", String(r.windows));
  await expect(chart).toHaveAttribute("data-missing", String(r.windows - r.scored));
  await expect(chart.locator("[data-lane=model] i")).toHaveCount(r.unusual.length);
  await expect(chart.locator("[data-lane=rules] i")).toHaveCount(r.rules.periods.length);
};

test("two recordings give two answers, and nothing live changes", async ({ page, seen }) => {
  await idle(page);
  const before = await untouched(page);
  expect(seen.posts.filter(p => p.startsWith(URL))).toEqual([]);   // reading started nothing
  await shot(page, "choose");
  const clean = await run(page, "isolation-forest", "normal-2");
  await same(page, clean);
  await expect(page.getByTestId("trial-about")).toContainText("Buradaki her işaret yanlış işarettir");
  await shot(page, "clean");
  const mixed = await run(page, "lightgbm", "mixed-hide-and-seek");
  await same(page, mixed);
  await expect(page.getByTestId("trial-about")).toContainText("yapay bir karışımdır");
  await expect(page.getByTestId("trial-about")).toContainText("eğitimde görmedi");
  expect(mixed.series).not.toEqual(clean.series);
  expect(mixed.marked).toBeGreaterThan(clean.marked);
  await shot(page, "mixed");
  expect(await untouched(page)).toBe(before);
});

test("stop ends it, a second start is refused, and the stopped one leaves no result", async ({ page }) => {
  await page.getByTestId("trial-recording-mixed-hakai").click();
  await page.getByTestId("trial-start").click();
  await expect(page.getByTestId("trial-stop")).toBeVisible();
  const again = await api(page, `${URL}/run`, { model: "median", recording: "normal-1" });
  expect([again.status, again.body]).toEqual([403, expect.anything()]);   // no CSRF token: refused before anything else
  await page.getByTestId("trial-stop").click();
  await expect(page.getByTestId("trial-cancelled")).toBeVisible({ timeout: 10_000 });
  await expect(page.getByTestId("trial-result")).toHaveCount(0);
  expect((await read(page)).trial).toMatchObject({ state: "cancelled", result: null });
  await expect(page.getByTestId("trial-start")).toBeEnabled();
});

test("the three sections: live state apart from the trial, details folded", async ({ page }) => {
  await page.getByTestId("tab-live").click();
  await expect(page.getByTestId("ai-now")).toHaveAttribute("data-state", /off|noModel/);
  await expect(page.getByTestId("model-trial")).toHaveCount(0);
  await shot(page, "live");
  await page.getByTestId("tab-technical").click();
  await expect(page.getByTestId("trial-experiment").getByRole("row")).toHaveCount(5);
  await shot(page, "technical");
  await page.getByTestId("tab-trial").click();
  await expect(page.getByTestId("model-trial")).toBeVisible();
});

for (const [name, width, height] of [["phone", 390, 844], ["tablet", 820, 1180], ["wide", 1920, 1080]] as const)
  test(`no sideways scrolling and large enough targets: ${name}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await run(page, "autoencoder", "mixed-hakai");
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    if (width < 900) for (const label of await page.locator(".mt-choice label").all()) expect((await label.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    await shot(page, `answer-${name}`);
    await page.getByTestId("tab-technical").click();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    await shot(page, `technical-${name}`);
  });

test("the keyboard reads the chart; the table has every number", async ({ page }) => {
  const r = await run(page, "median", "normal-2");
  const area = page.getByTestId("trial-chart").locator(".ts-area");
  await area.focus();
  await page.keyboard.press("ArrowRight");
  await expect(area.getByRole("status")).toContainText("0:00");
  await page.getByTestId("trial-chart").getByRole("button", { name: "Tablo" }).click();
  await expect(page.getByTestId("trial-chart").locator("tbody tr")).toHaveCount(r.windows);
  await expect(page.getByTestId("trial-chart").locator("tbody tr[data-over]")).toHaveCount(r.marked);
});

test.describe("English, as an analyst", () => {
  test.use({ role: "analyst", lang: "en" });
  test("the administrator's trial is not shown; an own one works", async ({ page }) => {
    expect((await read(page)).trial).toBeNull();
    await run(page, "isolation-forest", "mixed-torii");
    await expect(page.getByTestId("trial-about")).toContainText("artificial mixture");
    await shot(page, "english");
  });
});

test("a result does not outlive its sign-in", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: ORIGIN, storageState: { cookies: [], origins: [] } });
  const login = async () => {
    const res = await context.request.post("/api/v1/auth/login", { headers: { Origin: ORIGIN }, data: { username: "analyst", password: process.env.E2E_ANALYST! } });
    expect(res.ok()).toBe(true);
  };
  await login();
  const page = await context.newPage();
  await page.goto("/model-lab");
  await settled(page);
  await run(page, "isolation-forest", "normal-2");
  const cookie = (await context.cookies()).filter(c => c.httpOnly).length;
  expect(cookie).toBeGreaterThan(0);
  await context.clearCookies();
  await login();
  await page.goto("/model-lab");
  await settled(page);
  await expect(page.getByTestId("model-trial")).toHaveAttribute("data-state", "none");
  await expect(page.getByTestId("trial-result")).toHaveCount(0);
  await context.storageState({ path: path.join(process.env.E2E_DIR!, "analyst.json") });   // one sign-in per user: the specs after this one share it
  await context.close();
});
