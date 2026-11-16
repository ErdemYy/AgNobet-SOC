import { expect, test } from "@playwright/test";

import { overflow, signIn, watchCsp } from "./helpers";

/**
 * Phase 4A public landing page: structure, navigation, accessibility
 * mechanics, motion fallbacks, CSP and truthful content. Runs anonymously
 * unless a test signs in.
 */

const SECTIONS = ["platform", "tespit", "kanit", "istihbarat", "ml", "onizleme", "guven", "baslangic", "sss", "son"];
const WIDTHS = [
  { width: 375, height: 812 },
  { width: 768, height: 1024 },
  { width: 1024, height: 768 },
  { width: 1440, height: 900 },
  { width: 1920, height: 1080 },
];

test("renders every section once, in order, without CSP violations or console errors", async ({ page }) => {
  const violations = watchCsp(page);
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto("/");
  await page.waitForLoadState("networkidle");
  const ids = await page.locator("main > section[id]").evaluateAll((els) => els.map((e) => e.id));
  expect(ids).toEqual(SECTIONS);
  for (const id of SECTIONS.slice(0, -1)) {
    await expect(page.locator(`#${id} h2`)).toHaveCount(1);
  }
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  expect(violations, violations.join("\n")).toEqual([]);
  expect(errors, errors.join("\n")).toEqual([]);
});

test("every in-page link points to an existing target and every route link resolves", async ({ page, request }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const hrefs = await page.locator("a[href]").evaluateAll((as) => [...new Set(as.map((a) => a.getAttribute("href") ?? ""))]);
  for (const href of hrefs) {
    if (href.startsWith("#")) {
      await expect(page.locator(href), href).toHaveCount(1);
    } else if (href.startsWith("/")) {
      const r = await request.get(href, { maxRedirects: 0 });
      expect([200, 307, 308], href).toContain(r.status());
    } else {
      throw new Error(`unexpected external link on the landing page: ${href}`);
    }
  }
});

test("the intro plays once per session, never blocks input, and keeps no percentage", async ({ page }) => {
  await page.goto("/", { waitUntil: "commit" });
  const pre = page.getByTestId("preloader");
  await expect(pre).toHaveCSS("pointer-events", "none");
  await expect(pre).toHaveAttribute("aria-hidden", "true");
  await expect(pre).not.toContainText("%");
  await expect(pre).toBeHidden({ timeout: 4_000 });
  await page.reload();
  await expect(page.getByTestId("preloader")).toHaveCount(0);
});

test("desktop navigation marks the section being read", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.getByTestId("landing-nav-guven").click();
  await expect(page.getByTestId("landing-nav-guven")).toHaveAttribute("aria-current", "location");
  await expect(page.getByTestId("landing-nav-platform")).not.toHaveAttribute("aria-current", "location");
});

test("mobile menu: dialog semantics, focus management, focus trap, Escape and scroll lock", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  const open = page.getByRole("button", { name: "Menüyü aç" });
  await open.click();
  const dialog = page.getByRole("dialog", { name: "Menü" });
  await expect(dialog).toBeVisible();
  const box = await dialog.boundingBox();
  expect(box?.height).toBeGreaterThanOrEqual(800); // full screen, not clipped by the header
  await expect(page.getByRole("button", { name: "Menüyü kapat" })).toBeFocused();
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).overflow)).toBe("hidden");
  for (let i = 0; i < 12; i++) await page.keyboard.press("Tab");
  expect(await dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true);
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(open).toBeFocused();
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).overflow)).not.toBe("hidden");
  // A menu link navigates and closes the menu.
  await open.click();
  await page.getByRole("dialog").getByRole("link", { name: "Güvenlik" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page).toHaveURL(/#guven$/);
});

test("detector explorer is a keyboard-operable tablist", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/#tespit");
  const first = page.getByTestId("detector-tab-port_scan");
  await first.focus();
  await expect(first).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("ArrowDown");
  const ssh = page.getByTestId("detector-tab-ssh");
  await expect(ssh).toBeFocused();
  await expect(ssh).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("detector-panel")).toContainText("T1110");
  await page.keyboard.press("End");
  await expect(page.getByTestId("detector-tab-outbound")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("detector-panel")).toContainText("T1048");
  await expect(page.getByTestId("detector-panel")).toContainText("Gösterge — doğrulanmış saldırı değildir.");
});

test("FAQ items open and close from the keyboard", async ({ page }) => {
  await page.goto("/#sss");
  const summary = page.locator("#sss summary").nth(3);
  await summary.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#sss details").nth(3)).toHaveAttribute("open", "");
  await expect(page.locator("#sss details").nth(3)).toContainText("otomatik müdahale yapmaz");
  await page.keyboard.press("Enter");
  await expect(page.locator("#sss details").nth(3)).not.toHaveAttribute("open", "");
});

test("platform previews are real screenshots that load, one per module", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/#onizleme");
  for (const id of ["telemetry", "detections", "incidents", "intelligence", "ml"]) {
    await page.getByTestId(`preview-tab-${id}`).click();
    const img = page.getByRole("tabpanel").getByRole("img");
    await expect(img).toHaveCount(1);
    await expect.poll(() => img.evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth)).toBeGreaterThan(0);
  }
  await expect(page.locator("#onizleme figcaption")).toHaveText("Laboratuvar ortamından arayüz görüntüsü.");
});

test("content stays truthful: no automatic response, experimental ML, unimplemented controls listed as such", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("ml-status")).toContainText("operasyonel etkinleştirme kapalı");
  await expect(page.locator("#ml")).toContainText("UNSW-NB15");
  await expect(page.getByTestId("trust-planned")).toContainText("Çok faktörlü kimlik doğrulama");
  await expect(page.getByTestId("trust-planned")).toContainText("Otomatik müdahale");
  await expect(page.getByTestId("trust-implemented")).not.toContainText("MFA");
  await expect(page.locator("#kanit")).toContainText("engelleme, izolasyon veya otomatik müdahale yapmaz");
  await expect(page.getByTestId("intel-sources")).toContainText("Anahtar yapılandırılmadıkça kapalı");
  const body = (await page.locator("body").innerText()).toLowerCase();
  for (const banned of ["fiyat", "pricing", "müşteri", "testimonial", "sertifikalı", "certified", "%99"]) {
    expect(body, banned).not.toContain(banned);
  }
});

test("reduced motion: no scroll-driven or reveal animations, content fully visible", async ({ browser }) => {
  const ctx = await browser.newContext({ reducedMotion: "reduce", viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.goto("/");
  await expect(page.getByTestId("preloader")).toBeHidden({ timeout: 2_000 });
  expect(await page.locator(".lp-stage-img").evaluate((e) => getComputedStyle(e).animationName)).toBe("none");
  const reveals = await page.locator(".lp-reveal").evaluateAll((els) => els.map((e) => [getComputedStyle(e).animationName, getComputedStyle(e).opacity]));
  expect(reveals.length).toBeGreaterThan(10);
  for (const [name, opacity] of reveals) {
    expect(name).toBe("none");
    expect(opacity).toBe("1");
  }
  await ctx.close();
});

for (const vp of WIDTHS) {
  test(`landing layout holds at ${vp.width}px`, async ({ page }) => {
    await page.setViewportSize(vp);
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(await overflow(page)).toBeLessThanOrEqual(0);
    // Touch targets of primary controls are at least 44 px high.
    for (const id of ["hero-primary", "hero-secondary"]) {
      const b = await page.getByTestId(id).boundingBox();
      expect(b?.height ?? 0, id).toBeGreaterThanOrEqual(44);
    }
    await page.screenshot({ path: `test-results/screens/landing-${vp.width}.png`, fullPage: true });
  });
}

test("English landing mirrors the structure", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.getByRole("button", { name: "English" }).first().click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("THE UNSEEN SIDE");
  await expect(page.getByTestId("ml-status")).toContainText("operational activation disabled");
  await page.getByRole("button", { name: "Türkçe" }).first().click();
  await expect(page.locator("html")).toHaveAttribute("lang", "tr");
});

test("signed-in visitors get the dashboard entry point, and no user data is rendered", async ({ page }) => {
  await signIn(page, "analyst");
  await page.goto("/");
  await expect(page.getByTestId("landing-dashboard")).toHaveAttribute("href", "/telemetry");
  await expect(page.getByTestId("landing-signin")).toHaveCount(0);
  await expect(page.getByTestId("user-menu")).toHaveCount(0);
  expect(await page.locator("body").innerText()).not.toMatch(/e2e-/);
});
