import { expect, test } from "@playwright/test";

import { watchCsp } from "./helpers";

const VIEWPORTS = [
  { name: "mobile", width: 375, height: 812 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "desktop", width: 1440, height: 900 },
] as const;

test("renders the Turkish home page by default, without CSP violations", async ({ page }) => {
  const violations = watchCsp(page);
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("lang", "tr");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("AĞINIZIN");
  await expect(page).toHaveTitle(/AğNöbet/);
  await page.waitForLoadState("networkidle");
  expect(violations, violations.join("\n")).toEqual([]);
});

test("the anonymous header offers sign-in and no protected modules", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(page.getByTestId("landing-signin")).toBeVisible();
  await expect(page.getByTestId("landing-signin")).toHaveAttribute("href", "/login");
  await expect(page.getByTestId("landing-dashboard")).toHaveCount(0);
  await expect(page.getByTestId("nav-telemetry")).toHaveCount(0);
  await expect(page.getByTestId("user-menu")).toHaveCount(0);
});

test("reports a real connected state from the running API", async ({ page }) => {
  await page.goto("/");
  const pill = page.getByTestId("status-pill");
  await expect(pill).toHaveAttribute("data-state", "connected", { timeout: 15_000 });
  await expect(page.getByTestId("component-database")).toHaveText("Hazır");
  await expect(page.getByTestId("component-redis")).toHaveText("Hazır");
});

test("shows a disconnected state when the API cannot be reached", async ({ page }) => {
  await page.route("**/health/ready", (route) => route.abort("connectionrefused"));
  await page.goto("/");
  await expect(page.getByTestId("status-pill")).toHaveAttribute("data-state", "disconnected", { timeout: 15_000 });
  await expect(page.getByTestId("status-panel")).toContainText("Bağlantı yok");
});

test("switches to English and remembers the choice", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.getByRole("button", { name: "English" }).first().click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("DISCOVER");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
});

for (const vp of VIEWPORTS) {
  test(`layout holds at ${vp.width}px (${vp.name})`, async ({ page }) => {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);

    const menuButton = page.getByRole("button", { name: "Menüyü aç" });
    // The inline nav needs the lg breakpoint (1024px); below it the drawer is used.
    if (vp.width < 1024) {
      await expect(menuButton).toBeVisible();
      await menuButton.click();
      const menu = page.getByTestId("landing-menu");
      await expect(menu).toBeVisible();
      await expect(menu.getByRole("link", { name: "Dokümantasyon" })).toBeVisible();
    } else {
      await expect(menuButton).toBeHidden();
      await expect(page.getByRole("navigation").first().getByRole("link", { name: "Platform" })).toBeVisible();
    }

    await page.screenshot({ path: `test-results/screens/home-${vp.width}.png`, fullPage: true });
  });
}
