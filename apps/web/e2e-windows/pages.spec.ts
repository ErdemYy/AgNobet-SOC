import { expect, PAGES, settled, test, type Lang } from "./kit";

// Read only, so these may run side by side: `… test pages.spec.ts --workers=2` (the API answers 16 connections at a time).
test.describe.configure({ mode: "parallel" });

/** What no page may show: codes, empty values, raw failures, and promises nobody can keep. */
const NEVER = /\b(null|undefined|NaN|Infinity)\b|\[object |research_shadow_only|HTTP [45]\d\d|\bTypeError\b|\{[a-z]+\}|Güvendesiniz|You are safe|Tüm saldırılar engellendi|All attacks (are|were) blocked|Ağda başka cihaz yok/;
/** Words with underscores are codes; the names of files, checks and contracts that belong to technical records are not prose. */
const CODE = /\b[a-z]+(?:_[a-z0-9]+){1,}\b/;
const VIEWPORTS = [[360, 800], [390, 844], [820, 1180], [1180, 820], [1366, 768], [1440, 900]] as const;

for (const lang of ["tr", "en"] as Lang[]) test.describe(`language ${lang}`, () => {
  test.use({ lang });
  for (const [width, height] of VIEWPORTS) test(`every page at ${width}×${height}: nothing beside the screen, one heading, no code, no promise`, async ({ page, seen }) => {
    await page.setViewportSize({ width, height });
    const wrong: string[] = [];
    for (const path of PAGES) {
      await page.goto(path);
      await settled(page);
      await expect(page.locator("html")).toHaveAttribute("lang", lang);
      const found = await page.evaluate(() => {
        const main = document.querySelector("main") ?? document.body;
        const small = [...document.querySelectorAll<HTMLElement>(".ak-top a, .ak-top button, .ak-bottom a, .ak-bottom button, .ak-power, .ak-disc")]
          .filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== "hidden").map(e => ({ e: e.className + e.dataset.testid, r: e.getBoundingClientRect() })).filter(x => x.r.height < 40 || x.r.width < 24).map(x => `${x.e} ${Math.round(x.r.width)}×${Math.round(x.r.height)}`);
        return { over: document.documentElement.scrollWidth - innerWidth, h1: document.querySelectorAll("h1").length, text: main.innerText, small };
      });
      if (found.over > 0) wrong.push(`${path}: ${found.over}px beside the screen`);
      if (found.h1 !== 1) wrong.push(`${path}: ${found.h1} main headings`);
      const bad = NEVER.exec(found.text);
      if (bad) wrong.push(`${path}: says “${bad[0]}”`);
      if (["/live", "/live/traffic", "/live/lab", "/devices", "/threats", "/ml", "/command-center"].includes(path)) {
        const code = CODE.exec(found.text);
        if (code) wrong.push(`${path}: code “${code[0]}”`);
      }
      if (width < 1200 && found.small.length) wrong.push(`${path}: small targets ${found.small.join(", ")}`);
    }
    expect(wrong).toEqual([]);
    expect(seen.posts).toEqual([]);
  });

  test("the same page at 200 % zoom keeps its action in reach", async ({ page }) => {
    await page.setViewportSize({ width: 720, height: 450 });                    // 1440×900 at 200 %
    for (const path of PAGES) {
      await page.goto(path);
      await settled(page);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), path).toBeLessThanOrEqual(0);
    }
    await page.goto("/live");
    const action = page.getByTestId("monitor-action");
    await action.scrollIntoViewIfNeeded();
    const covered = await action.evaluate(e => { const r = e.querySelector(".ak-disc")!.getBoundingClientRect(); const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !e.contains(top); });
    expect(covered).toBe(false);
  });
});
