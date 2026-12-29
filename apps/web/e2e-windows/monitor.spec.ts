import { api, command, expect, idle, phase, run, snapshot, test } from "./kit";

test.describe("monitoring", () => {
  test("off: one button, plain words, and opening the page or the steps starts nothing", async ({ page, seen }) => {
    await page.goto("/live");
    await idle(page);
    await expect(phase(page)).toHaveAttribute("data-phase", "off");
    // A new profile has not permitted the real network yet, and the page says so instead of a plain "off".
    await expect(page.getByTestId("monitor-status")).toHaveText("Yetki gerekiyor");
    await expect(phase(page)).toContainText("İnternet bağlantınız devam ediyor.");
    await page.getByTestId("monitor-action").click();
    await expect(page.getByTestId("start-dialog")).toBeVisible();
    await expect(page.locator(".ak-step")).toHaveCount(4);
    for (const box of await page.getByTestId("start-dialog").locator("input[type=checkbox]").all()) await expect(box).not.toBeChecked();
    await expect(page.getByTestId("start-physical")).toHaveCount(0);
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("start-dialog")).toHaveCount(0);
    await expect(page.getByTestId("monitor-action")).toBeFocused();
    expect(seen.posts).toEqual([]);
    expect((await snapshot(page)).session.packets).toBe(0);
  });

  test("the setting for the real network opens only after both statements are ticked", async ({ page, seen }) => {
    await page.goto("/live#capture");
    await expect(page.getByTestId("start-dialog")).toBeVisible();
    await expect(page.getByTestId("physical-setting")).toHaveAttribute("data-enabled", "false");
    const open = page.getByTestId("physical-enable");
    await expect(open).toBeDisabled();
    const boxes = page.getByTestId("physical-setting").locator("input[type=checkbox]");
    await boxes.first().check();
    if (await boxes.count() > 1) await expect(open).toBeDisabled();
    // The list of connections is read by a click only; this server refuses it, and the refusal is said in words.
    await page.getByTestId("refresh-adapters").click();
    await expect(page.getByTestId("no-adapter")).toHaveAttribute("data-dependency", /.+/);
    await expect(page.getByTestId("no-adapter")).toHaveText("Bağlantılar okunamadı. Yeniden deneyin.");
    expect(seen.posts).toEqual(["/api/v1/live/adapters/refresh"]);
  });

  test("on: other pages, a reload and a second tab show the same session and start none", async ({ page, context, seen }) => {
    await page.goto("/live");
    await run(page);
    await expect(phase(page)).toHaveAttribute("data-phase", "test");
    await expect(page.getByTestId("monitor-timer")).toHaveText(/00:0\d:\d\d/);
    await expect(page.getByTestId("monitor-in")).toContainText(/\d/);
    await page.getByTestId("monitor-details").click();
    await expect(page).toHaveURL(/\/live\/traffic$/);
    await expect(page.getByTestId("mode-badge")).toHaveText("Güvenli deneme sürüyor");
    await page.goBack();
    await expect(phase(page)).toHaveAttribute("data-phase", "test");
    await page.reload();
    await expect(phase(page)).toHaveAttribute("data-phase", "test");
    const other = await context.newPage();
    await other.setViewportSize({ width: 820, height: 1180 });                       // the bar of a running session belongs to small screens
    await other.goto("/devices");
    await expect(other.getByTestId("devices")).toHaveAttribute("data-state", "ready", { timeout: 15_000 });
    await expect(other.getByTestId("session-bar")).toBeVisible();
    await other.close();
    expect((await snapshot(page)).session.state).toBe("running");
    expect(seen.posts).toEqual([]);
  });

  test("one event stream for one tab, whatever page is open", async ({ page }) => {
    const open = new Set<string>();
    let most = 0;
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Network.enable");
    cdp.on("Network.requestWillBeSent", e => { if (e.request.headers.Accept?.includes("event-stream") || e.type === "EventSource") { open.add(e.requestId); most = Math.max(most, open.size); } });
    cdp.on("Network.loadingFailed", e => open.delete(e.requestId));
    cdp.on("Network.loadingFinished", e => open.delete(e.requestId));
    await page.goto("/live");
    await run(page);
    for (const name of ["nav-devices", "nav-threats", "nav-live"]) { await page.getByTestId(name).click(); await page.waitForTimeout(700); }
    expect(most).toBe(1);
  });

  test("a lost connection claims nothing, offers no new session, and recovers", async ({ page }) => {
    await page.goto("/live");
    await run(page);
    await expect(phase(page)).toHaveAttribute("data-phase", "test");
    await page.route("**/api/v1/live/**", r => r.abort("connectionrefused"));
    await page.reload();
    await expect(phase(page)).toHaveAttribute("data-phase", "lost", { timeout: 30_000 });
    await expect(phase(page)).toContainText("İzlemenin durup durmadığını doğrulayamıyoruz.");
    await expect(page.getByTestId("monitor-timer")).toContainText("--:--:--");
    await expect(page.getByTestId("monitor-action")).toBeDisabled();
    await page.unroute("**/api/v1/live/**");
    await expect(phase(page)).toHaveAttribute("data-phase", "test", { timeout: 40_000 });
  });

  test("a refused stop is said and monitoring stays on", async ({ page }) => {
    await page.goto("/live");
    await run(page);
    await expect(phase(page)).toHaveAttribute("data-phase", "test");
    await page.route("**/api/v1/live/session/stop", r => r.fulfill({ status: 409, json: { error: "guard_unavailable" } }));
    await page.getByTestId("monitor-action").click();
    await expect(page.getByTestId("monitor-stop-note")).toHaveAttribute("data-phase", "refused");
    await expect(page.getByTestId("monitor-stop-note")).toContainText("İzleme sürüyor olabilir");
    await expect(phase(page)).toHaveAttribute("data-phase", "test");
    expect((await snapshot(page)).session.state).toBe("running");
  });

  test("a late answer: the page waits, one request leaves, and off is said after the server said it", async ({ page, seen }) => {
    await page.goto("/live");
    await run(page);
    await expect(phase(page)).toHaveAttribute("data-phase", "test");
    await page.route("**/api/v1/live/session/stop", async r => { await new Promise(done => setTimeout(done, 1500)); await r.continue(); });
    const button = page.getByTestId("monitor-action");
    await button.dblclick();
    await expect(phase(page)).toHaveAttribute("data-phase", "stopping");
    await expect(page.getByTestId("monitor-status")).toHaveText("Durduruluyor…");
    expect((await snapshot(page)).session.state).toBe("running");
    await expect(button).toBeDisabled();
    await expect(phase(page)).toHaveAttribute("data-phase", "off", { timeout: 15_000 });
    expect((await snapshot(page)).session.state).toBe("stopped");
    expect(seen.posts).toEqual(["/api/v1/live/session/stop"]);
    await expect(page.getByTestId("home-traffic")).toContainText("Son oturum");
    await expect(page.getByTestId("home-traffic").getByTestId("end-reason")).toHaveCount(1);
  });

  test("a stop on another page ends the session here too, and its bar leaves", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/devices");
    await run(page);
    await expect(page.getByTestId("session-bar")).toBeVisible({ timeout: 15_000 });
    await page.getByTestId("session-bar-stop").click();
    await expect(page.getByTestId("devices")).toHaveAttribute("data-state", "idle", { timeout: 25_000 });
    await expect(page.getByTestId("session-bar")).toHaveCount(0, { timeout: 15_000 });
    expect((await snapshot(page)).session.state).toBe("stopped");
  });
});

test.describe("an analyst", () => {
  test.use({ role: "analyst" });
  test("reads the state; the button is off and the server refuses as well", async ({ page }) => {
    await page.goto("/live");
    await expect(phase(page)).toHaveAttribute("data-phase", "off");
    await expect(page.getByTestId("monitor-action")).toBeDisabled();
    await expect(phase(page)).toContainText("yalnız yönetici");
    expect((await api(page, "/api/v1/live/session/stop", {})).status).toBe(403);
    command("normal");
    await expect(phase(page)).toHaveAttribute("data-phase", "test", { timeout: 15_000 });
    await expect(page.getByTestId("monitor-action")).toBeDisabled();
    await page.goto("/devices");
    await expect(page.getByTestId("devices-restricted")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("device-source-switch")).toHaveCount(0);
    await expect(page.getByTestId("quit")).toHaveCount(0);
    for (const path of ["/admin/users", "/admin/audit", "/admin/tablet"]) { await page.goto(path); await expect(page.getByTestId("forbidden")).toBeVisible(); }
  });
});
