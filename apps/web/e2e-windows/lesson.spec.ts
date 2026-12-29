import { mkdirSync } from "node:fs";
import path from "node:path";

import type { Page } from "@playwright/test";

import type { Lesson } from "../src/lib/lesson";
import { api, command, expect, idle, run, settled, snapshot, test } from "./kit";

/** MASTER-15: the lesson demonstration on constructed records, with the product's own dated permission and the real model files.
 * `lesson-none` and `lesson-expired` take the permission away. Constructed traffic is no evidence of a real network. */
const URL = "/api/v1/ml/lesson", SHOTS = process.env.E2E_SHOTS, NAMES = ["isolation-forest", "lightgbm", "autoencoder"];
const read = async (page: Page) => (await api<Lesson>(page, URL)).body;
const shot = async (page: Page, name: string) => {
  if (!SHOTS) return;
  mkdirSync(SHOTS, { recursive: true });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
};
const state = (page: Page, s: string) => expect(page.getByTestId("lesson")).toHaveAttribute("data-state", s, { timeout: 25_000 });
const open = async (page: Page) => { await page.goto("/ml"); await settled(page); await expect(page.getByTestId("lesson-header")).toBeVisible(); };
const start = async (page: Page) => {
  await expect(page.getByTestId("lesson-may")).toHaveCount(0, { timeout: 15_000 });
  await page.getByTestId("lesson-agree").check();
  await page.getByTestId("lesson-start").click();
  await state(page, "running");
};
const windows = (page: Page, n: number) => expect.poll(async () => (await read(page)).run?.counts.windows ?? 0, { timeout: 45_000 }).toBeGreaterThanOrEqual(n);
const fits = async (page: Page) => expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);

test.describe.configure({ mode: "serial" });
test.setTimeout(240_000);   // a first score needs about 100 seconds of traffic
test.afterAll(() => { command("lesson-usual"); command("stop"); });

test("closed by default: three models are permitted until a day, and without monitoring nothing starts", async ({ page, seen }) => {
  await open(page);
  await idle(page);
  await expect(page.getByTestId("tab-lesson")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("lesson-header")).toHaveText("Deneysel canlı analiz · Modeller alarm üretmez");
  for (const m of (await read(page)).models) await expect(page.locator(`[data-testid=lesson-models] [data-model=${m.id}]`)).toHaveAttribute("data-reason", m.installed ? "" : "not_prepared");
  if ((await read(page)).models.some(m => m.installed)) await expect(page.getByTestId("lesson-until")).toContainText("7 Ocak 2027 23:59");
  await expect(page.getByTestId("lesson-may")).toHaveAttribute("data-code", "monitoring_not_running", { timeout: 15_000 });
  await page.getByTestId("lesson-agree").check();
  await expect(page.getByTestId("lesson-start")).toBeDisabled();
  expect((await api(page, `${URL}/start`, { minutes: 15, acknowledged: true })).status).toBe(403);   // without the sign-in's own token
  expect(seen.posts.filter(p => p.startsWith(URL))).toEqual([`${URL}/start`]);
  await shot(page, "lesson-closed");
});

test("after the permission has ended the live traffic is still measured, and stopping leaves monitoring alone", async ({ page }) => {
  command("lesson-expired");
  await open(page);
  await idle(page);
  await run(page);
  await expect(page.getByTestId("lesson-start")).toHaveText("Yalnız canlı ölçümü başlat");
  await expect(page.locator("[data-testid=lesson-models] [data-reason=model_expired]")).toHaveCount(3);
  await expect(page.getByTestId("lesson-until")).toHaveCount(0);
  await page.getByTestId("lesson-models").getByRole("link").first().click();   // what can be seen instead
  await expect(page.getByTestId("ai-origin")).toHaveAttribute("data-origin", "recorded");
  await page.getByTestId("tab-lesson").click();
  await start(page);
  await windows(page, 1);
  await expect(page.getByTestId("row-traffic")).not.toHaveAttribute("data-scored", "0", { timeout: 25_000 });   // a window cut by the start has no value
  for (const id of NAMES) await expect(page.getByTestId(`row-state-${id}`)).toHaveText("Canlı kullanılamaz");
  await expect(page.locator("[data-testid^=row-score-]")).toHaveCount(1);   // the traffic
  const left = await page.getByTestId("lesson-left").textContent();
  await expect(page.getByTestId("lesson-left")).not.toHaveText(left!, { timeout: 3_000 });
  await page.getByTestId("tab-recorded").click();   // leaving the view neither ends it nor mixes the two
  await expect(page.getByTestId("lesson")).toHaveCount(0);
  await page.getByTestId("tab-lesson").click();
  await state(page, "running");
  await shot(page, "lesson-traffic-only");
  await page.getByTestId("lesson-stop").click();
  await state(page, "closed");
  await expect(page.getByTestId("lesson-last")).toHaveAttribute("data-code", "stopped");
  await expect(page.getByTestId("model-rows")).toHaveCount(0);
  expect((await snapshot(page)).session.state).toBe("running");
  command("lesson-usual");
});

test("three real model files on one time axis: every line moves, the page shows the server's numbers, and the end deletes them", async ({ page, seen }) => {
  await open(page);
  test.skip(!(await read(page)).models.every(m => m.installed), "the files are not on this computer: python -m research.ai.trials prepare");
  await idle(page);
  command("lesson-usual");
  await run(page);
  await expect(page.locator("[data-testid=lesson-models] [data-reason='']")).toHaveCount(3, { timeout: 15_000 });
  await start(page);
  await expect.poll(async () => (await read(page)).run?.addresses[0]?.lines.map(l => l.scored >= 2), { timeout: 160_000 }).toEqual([true, true, true]);
  await expect.poll(async () => {   // the same newest window on the page and from the server
    const l = (await read(page)).run!.addresses[0]!.lines, own = await Promise.all(NAMES.map(id => page.getByTestId(`row-score-${id}`).getAttribute("data-score")));
    return NAMES.map((id, i) => String(l.find(x => x.id === id)!.points.at(-1)!.score) === own[i]);
  }, { timeout: 15_000 }).toEqual([true, true, true]);
  for (const id of NAMES) await expect(page.getByTestId(`row-state-${id}`)).toHaveText(/^Canlı · eşiğin/);
  await expect(page.getByTestId("lesson-now")).toBeVisible();
  await page.getByTestId("rows-axis").focus();
  await page.keyboard.press("End");
  await expect(page.getByTestId("rows-read")).toContainText("LightGBM");
  await page.getByTestId("rows-table").focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".mr-table").getByRole("columnheader")).toHaveCount(5);
  await page.keyboard.press("Enter");
  await page.getByTestId("lesson-detail").locator("summary").click();
  await expect(page.locator("[data-testid=lesson-detail] [data-fact=driver] dd")).toHaveText("Şu an ölçülemiyor");
  await page.getByTestId("lesson-detail").locator("summary").click();
  await expect(page.locator("[data-testid=lesson-measured] tbody tr")).toHaveCount(8);
  await expect(page.locator("[data-testid=compare-rules] tbody tr")).toHaveCount(8);
  await expect(page.locator("[data-testid=compare-models] tbody tr")).toHaveCount(3);
  await page.getByTestId("lesson-check").locator("summary").click();
  const check = (id: string) => page.locator(`[data-testid=check-table] [data-check=${id}]`);
  await expect(check("source")).toHaveAttribute("data-state", "failed");   // constructed records never pass for a real network
  await expect(check("driver")).toHaveAttribute("data-state", "waiting");
  await expect(check("queue")).toHaveAttribute("data-state", "ok");
  for (const id of NAMES) await expect(check(id)).toHaveAttribute("data-state", "waiting");
  for (const [w, h] of [[1440, 900], [820, 1180], [390, 844], [360, 800]] as const) {
    await page.setViewportSize({ width: w, height: h });
    await fits(page);
    expect(await page.locator(".ls-table").evaluateAll(all => all.filter(t => t.scrollWidth > t.clientWidth + 1).map(t => t.getAttribute("data-testid"))), `no table is cut at ${w}`).toEqual([]);
    await expect(page.getByTestId("lesson-stop")).toBeInViewport();
    await shot(page, `lesson-three-${w}`);
  }
  await page.evaluate(() => window.scrollTo(0, 700));
  await expect(page.getByTestId("lesson-header")).toBeInViewport();   // the fixed words stay in sight
  await expect(page.getByTestId("lesson-stop")).toBeInViewport();
  const alerts = JSON.stringify(await api(page, "/api/v1/windows/ids/alerts?limit=200"));
  for (const id of NAMES) expect(alerts).not.toContain(id);
  command("ending");   // monitoring is over by its own time, and the driver has said what it lost
  await state(page, "closed");
  await expect(page.getByTestId("lesson-last")).toHaveAttribute("data-code", "monitoring_ended");
  await expect(check("driver")).toHaveAttribute("data-state", "ok", { timeout: 15_000 });
  for (const id of NAMES) await expect(check(id)).toHaveAttribute("data-state", "failed");
  await shot(page, "lesson-check-after");
  await expect(page.getByTestId("model-rows")).toHaveCount(0);
  await expect(page.locator("[data-testid=lesson-last] [data-enough=false]")).toHaveCount(3);   // a minute is not enough, and it says so
  await expect(page.getByTestId("lesson-last")).toContainText("yetersiz gözlem");
  expect(await page.evaluate(() => JSON.stringify([{ ...localStorage }, { ...sessionStorage }]))).not.toMatch(/score|isolation|lightgbm|autoencoder/i);
  expect([...new Set(seen.posts.filter(p => p.startsWith("/api/v1/ml/")))]).toEqual([`${URL}/start`]);
  command("lesson-usual");
});

for (const [line, code] of [["lesson-crash", "processor_failed"], ["lesson-network", "network_changed"]] as const)
  test(`${line}: it closes by itself, monitoring goes on, and it does not come back`, async ({ page }) => {
    await open(page);
    await idle(page);
    if (line === "lesson-crash") command(line);
    await run(page);
    await start(page);
    if (line === "lesson-network") { await windows(page, 1); command(line); }
    await expect(page.getByTestId("lesson-last")).toHaveAttribute("data-code", code, { timeout: 60_000 });
    const before = (await snapshot(page)).session.packets;
    await expect.poll(async () => (await snapshot(page)).session.packets, { timeout: 10_000 }).toBeGreaterThan(before);
    await page.reload();
    await state(page, "closed");
    command("lesson-usual");
  });

test.describe("in English and by touch", () => {
  test.use({ lang: "en", hasTouch: true, viewport: { width: 390, height: 844 } });
  test("the same page, and every control is large enough", async ({ page }) => {
    await open(page);
    await run(page);
    await expect(page.getByTestId("lesson-header")).toHaveText("Experimental live analysis · The models raise no alarm");
    await page.getByTestId("lesson").getByText("I understand that this is an experiment").tap();
    await page.getByTestId("lesson-start").tap();
    await state(page, "running");
    await windows(page, 1);
    const small = await page.getByTestId("lesson").evaluate(root => [...root.querySelectorAll("button, summary, input, a, [role=slider]")].filter(e => { const b = (e.closest("label") ?? e).getBoundingClientRect(); return b.height > 0 && b.height < 43.5; }).map(e => e.textContent));
    expect(small).toEqual([]);
    const area = page.getByTestId("row-traffic").locator(".mr-area"), box = (await area.boundingBox())!;
    await area.tap({ position: { x: 4, y: box.height / 2 } });
    await expect(page.getByTestId("rows-read")).toContainText("Traffic");
    await fits(page);
    await shot(page, "lesson-en-390");
    await page.getByTestId("lesson-stop").tap();
    await state(page, "closed");
  });
});

test.describe("an analyst", () => {
  test.use({ role: "analyst" });
  test("has no such section and gets no answer from the server", async ({ page }) => {
    await page.goto("/ml");
    await expect(page.getByTestId("ai-now")).toBeVisible();
    await expect(page.getByTestId("tab-lesson")).toHaveCount(0);
    expect((await api(page, URL)).status).toBe(403);
  });
});
