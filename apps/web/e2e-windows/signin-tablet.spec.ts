import { expect, ORIGIN, run, snapshot, test } from "./kit";

// The link listens on loopback here and Tailscale is a double (scripts/lab_session/state_server.py). The tablet application is not part
// of this test: its request with the code is made by the test, everything after it by a browser at tablet size.
const TABLET = "https://127.0.0.1:47643";

test("a tablet is added with one code, opens without a password, may act, and is gone after removing", async ({ page, browser }) => {
  test.setTimeout(100_000);
  await page.goto("/admin/tablet");
  await expect(page.getByTestId("tablet-link")).toHaveAttribute("data-state", "none", { timeout: 15_000 });
  await run(page);
  await page.getByTestId("tablet-add").click();
  await expect(page.getByTestId("tablet-code")).toBeVisible({ timeout: 30_000 });
  const digits = (await page.getByTestId("tablet-code").textContent())!;
  expect(digits).toMatch(/^\d{16}$/);

  const cx = await browser.newContext({ baseURL: TABLET, ignoreHTTPSErrors: true, viewport: { width: 1180, height: 820 }, hasTouch: true, isMobile: true, storageState: { cookies: [], origins: [] } });
  const tablet = await cx.newPage();
  const unknown = await cx.request.get("/live");
  expect([unknown.status(), (await unknown.json()).error]).toEqual([401, "tablet_not_paired"]);
  expect((await cx.request.post("/__tablet/pair", { form: { code: digits.slice(7, 15) }, maxRedirects: 0 })).status()).toBe(303);
  await expect(page.getByTestId("tablet-done")).toBeVisible({ timeout: 10_000 });
  await expect(page.getByTestId("tablet-list").getByRole("listitem")).toHaveCount(1);

  await tablet.goto("/");
  await expect(tablet).toHaveURL(/\/live$/);
  await expect(tablet.getByTestId("monitor")).toHaveAttribute("data-phase", "test", { timeout: 15_000 });
  await tablet.getByTestId("nav-more").or(tablet.getByTestId("nav-more-bottom")).filter({ visible: true }).first().tap();
  await expect(tablet.getByTestId("user-name")).toBeVisible();
  for (const id of ["quit", "nav-users", "nav-tablet", "logout-button"]) await expect(tablet.getByTestId(id), id).toHaveCount(0);
  await tablet.keyboard.press("Escape");
  for (const path of ["/live/traffic", "/devices", "/threats", "/ml", "/command-center", "/admin/audit"]) {
    await tablet.goto(path);
    await expect(tablet.locator("h1").first()).toBeAttached();
    expect(await tablet.evaluate(() => document.documentElement.scrollWidth - innerWidth), path).toBeLessThanOrEqual(0);
  }
  await tablet.goto("/admin/tablet");
  await expect(tablet.getByTestId("tablet-on-pc")).toBeVisible();

  const refused = await tablet.evaluate(async () => {
    const { csrf_token } = await (await fetch("/api/v1/auth/session")).json(), out: string[] = [];
    for (const url of ["/api/v1/auth/login", "/api/v1/auth/logout", "/api/v1/admin/tablet/remove", "/api/v1/windows/shutdown", "/api/v1/admin/users"])
      out.push((await (await fetch(url, { method: "POST", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf_token }, body: "{}" })).json()).error);
    return out;
  });
  expect(refused).toEqual(Array(5).fill("computer_only"));

  // The administrator ends monitoring from the tablet, and both stay signed in.
  expect((await snapshot(page)).session.state).toBe("running");
  await tablet.goto("/live");
  await tablet.getByTestId("monitor-action").tap();
  await expect(tablet.getByTestId("monitor")).toHaveAttribute("data-phase", "off", { timeout: 20_000 });
  expect((await snapshot(page)).session.state).not.toBe("running");

  await page.getByTestId("tablet-remove").click();
  await expect(page.getByTestId("tablet-link")).toHaveAttribute("data-state", "none", { timeout: 15_000 });
  await expect.poll(() => tablet.goto("/live").then(r => r?.status() ?? 0, () => 0), { timeout: 15_000 }).not.toBe(200);
  await cx.close();
  expect(page.url().startsWith(ORIGIN)).toBe(true);
});
