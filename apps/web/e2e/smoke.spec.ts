import { expect, test } from "@playwright/test";

const VIEWPORTS = [
  { name: "mobile", width: 375, height: 812 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "desktop", width: 1440, height: 900 },
] as const;

test("renders the Turkish home page by default", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("lang", "tr");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Ağını izle.");
  await expect(page).toHaveTitle(/AğNöbet/);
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
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Watch your network.");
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
    if (vp.width < 768) {
      await expect(menuButton).toBeVisible();
      await menuButton.click();
      await expect(page.getByRole("link", { name: "Yol haritası" }).last()).toBeVisible();
    } else {
      await expect(menuButton).toBeHidden();
      await expect(page.getByRole("navigation").first().getByRole("link", { name: "Platform" })).toBeVisible();
    }

    await page.screenshot({ path: `test-results/screens/home-${vp.width}.png`, fullPage: true });
  });
}
