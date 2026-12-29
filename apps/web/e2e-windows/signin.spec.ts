import { expect, ORIGIN, test } from "./kit";

// Last in the run: signing out ends the sign-in that the other files share.
test("signing in returns to the page that was asked for, never to another site", async ({ browser }) => {
  const cx = await browser.newContext({ baseURL: ORIGIN, storageState: { cookies: [], origins: [] } }), page = await cx.newPage();
  const enter = async () => { await page.getByTestId("login-username").fill("admin"); await page.getByTestId("login-password").fill(process.env.E2E_ADMIN!); await page.getByTestId("login-submit").click(); };
  await page.goto("/devices");
  await expect(page).toHaveURL(/\/login\?next=%2Fdevices$/, { timeout: 15_000 });
  await enter();
  await expect(page).toHaveURL(`${ORIGIN}/devices`, { timeout: 20_000 });
  await cx.clearCookies();
  await page.goto("/login?next=https%3A%2F%2Fexample.com%2F");
  await enter();
  await expect(page).toHaveURL(`${ORIGIN}/live`, { timeout: 20_000 });
  await page.getByTestId("nav-more").click();
  await page.getByTestId("logout").click();
  await expect(page).toHaveURL(/\/login|\/$/, { timeout: 15_000 });
  await cx.close();
});
