import { expect, test } from "@playwright/test";

import { apiFetch, overflow, signIn, VIEWPORTS, watchCsp } from "./helpers";

/**
 * Detections against the REAL stack (production build + API + PostgreSQL).
 * Every number on the page is compared with what the API returns for the same
 * session; nothing is assumed about the data. Run the lab scenario first
 * (README → Detection) to have signals; with none, the empty state is tested.
 */

interface SummaryBody {
  total: number;
  synthetic: number;
  by_detector: Record<string, number>;
}

test("anonymous visitors are sent to sign-in", async ({ page }) => {
  await page.goto("/detections");
  await expect(page).toHaveURL(/\/login\?next=%2Fdetections$/);
  const r = await page.request.get("/api/v1/detections/signals");
  expect(r.status()).toBe(401);
});

test("admin sees the persisted signals with real counts, lab labelling and explainable detail", async ({ page }) => {
  const violations = watchCsp(page);
  await signIn(page, "admin", "/detections");
  const summary = (await apiFetch(page, "/api/v1/detections/summary")).body as SummaryBody;
  await expect(page.getByTestId("detections-not-incident")).toBeVisible();

  if (summary.total === 0) {
    await expect(page.getByTestId("detections-empty")).toBeVisible();
    await expect(page.getByTestId("summary-total")).toHaveText("0");
    return;
  }
  await expect(page.getByTestId("signal-row").first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("summary-total")).toHaveText(String(summary.total));
  await expect(page.getByTestId("signals-summary")).toContainText(`/ ${summary.total}`);
  if (summary.synthetic > 0) {
    await expect(page.getByTestId("detections-lab-note")).toBeVisible();
    await expect(page.locator("[data-testid=signal-row][data-origin=lab_simulation]").first().getByTestId("signal-lab")).toBeVisible();
  }
  await expect(page.getByTestId("signal-confidence").first()).toContainText("sezgisel");

  await page.getByTestId("signal-open").first().click();
  const dialog = page.getByTestId("signal-detail");
  await expect(dialog.getByTestId("signal-detail-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  await expect(dialog.getByTestId("detail-explanation")).not.toBeEmpty();
  await expect(dialog.getByTestId("detail-condition").first()).toHaveAttribute("data-met", "true");
  await expect(dialog.getByTestId("detail-evidence-row").first()).toContainText(/(?:[\w.-]+\.log|eve\.json):[1-9]\d*/);
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();

  await expect(page.getByTestId("detector-card")).toHaveCount(6);
  await expect(page.getByTestId("detector-config").first()).toBeAttached(); // admins see thresholds
  expect(violations, violations.join("\n")).toEqual([]);
});

test("filters are applied by the API: one detector, then an empty time range", async ({ page }) => {
  await signIn(page, "admin", "/detections");
  const summary = (await apiFetch(page, "/api/v1/detections/summary")).body as SummaryBody;
  const detector = Object.entries(summary.by_detector).find(([, n]) => n > 0)?.[0];
  test.skip(!detector, "no signals persisted yet");
  await expect(page.getByTestId("signal-row").first()).toBeVisible({ timeout: 20_000 });
  await page.getByTestId("filter-detector").selectOption(detector!);
  await page.getByTestId("filter-apply").click();
  await expect(page.locator(`[data-testid=signal-row]:not([data-detector=${detector}])`)).toHaveCount(0);
  await expect(page.getByTestId("signals-summary")).toContainText(`/ ${summary.by_detector[detector!]}`);

  await page.getByTestId("filter-more").locator("summary").click();
  await page.getByTestId("filter-since").fill("2001-01-01T00:00");
  await page.getByTestId("filter-until").fill("2001-01-02T00:00");
  await page.getByTestId("filter-apply").click();
  await expect(page.getByTestId("detections-no-match")).toBeVisible();

  await page.getByTestId("filter-source").fill("not-an-ip");
  await page.getByTestId("filter-apply").click();
  await expect(page.getByText("Geçerli bir IPv4 veya IPv6 adresi girin.")).toBeVisible();
});

test("analysts see detections read-only, without detector thresholds", async ({ page }) => {
  await signIn(page, "analyst", "/detections");
  await expect(page.getByTestId("nav-detections").first()).toBeVisible();
  await expect(page.getByTestId("detector-card")).toHaveCount(6, { timeout: 20_000 });
  await expect(page.getByTestId("detector-config")).toHaveCount(0);
  const catalog = (await apiFetch(page, "/api/v1/detections/detectors")).body as { detectors: { config: unknown }[] };
  expect(catalog.detectors.every((d) => d.config === null)).toBe(true);
  // There is no write endpoint at all (the trusted-origin gate passes, routing refuses).
  expect((await apiFetch(page, "/api/v1/detections/signals", { method: "POST", body: {} })).status).toBe(405);
});

test("switches to English", async ({ page }) => {
  await signIn(page, "admin", "/detections");
  await page.getByRole("button", { name: "English" }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Detection signals");
  await expect(page.getByTestId("detections-not-incident")).toContainText("A signal is not a confirmed incident");
});

for (const vp of VIEWPORTS) {
  test(`detections layout holds at ${vp.width}px`, async ({ page }) => {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await signIn(page, "admin", "/detections");
    await expect(page.getByTestId("detector-card").first()).toBeVisible({ timeout: 20_000 });
    expect(await overflow(page)).toBeLessThanOrEqual(0);
    await page.screenshot({ path: `test-results/screens/detections-${vp.width}.png`, fullPage: true });
    if (await page.getByTestId("signal-open").count()) {
      await page.getByTestId("signal-open").first().click();
      await expect(page.getByTestId("signal-detail-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
      expect(await overflow(page)).toBeLessThanOrEqual(0);
      await page.screenshot({ path: `test-results/screens/detections-detail-${vp.width}.png` });
    }
  });
}
