import { api, command, expect, idle, ORIGIN, run, settled, snapshot, test } from "./kit";

test.describe("around the pages", () => {
  test("old addresses, a deep link after sign-in, back and forward", async ({ page }) => {
    for (const [from, to] of [["/live#traffic", /\/live\/traffic$/], ["/live#detectors", /\/live\/traffic#detectors$/], ["/live#alerts", /\/threats$/], ["/live#lab", /\/live\/lab$/]] as const) {
      await page.goto("/welcome");
      await page.goto(from);
      await expect(page).toHaveURL(to);
    }
    await page.goto("/detections#coverage");
    await expect(page.getByTestId("tab-coverage")).toHaveAttribute("aria-selected", "true");
    await page.goto("/devices");
    await page.getByTestId("nav-threats").click();
    await expect(page).toHaveURL(/\/threats$/);
    await page.goBack();
    await expect(page).toHaveURL(/\/devices$/);
    await page.goForward();
    await expect(page).toHaveURL(/\/threats$/);
  });

  test("the language is chosen in the menu and stays", async ({ page }) => {
    await page.goto("/threats");
    await page.getByTestId("nav-more").click();
    await page.getByRole("button", { name: /English/ }).first().click();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page).toHaveURL(/\/threats$/);
  });

  test("keyboard: skip link, places in order, visible focus, menu opens and gives the focus back", async ({ page }) => {
    await page.goto("/live");
    await settled(page);
    await expect(page.getByTestId("monitor-action")).toBeEnabled();
    const at = () => page.evaluate(() => { const e = document.activeElement as HTMLElement, s = getComputedStyle(e.querySelector(".ak-disc") ?? e); return { id: e.dataset.testid ?? e.className, outline: s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 2 }; });
    await page.keyboard.press("Tab");
    expect((await at()).id).toContain("soc-skip");
    const order: string[] = [];
    for (let i = 0; i < 16; i += 1) { await page.keyboard.press("Tab"); const now = await at(); order.push(now.id); expect(now.outline, `focus is visible on ${now.id}`).toBe(true); if (now.id === "monitor-action") break; }
    const places = order.filter(id => /^nav-/.test(id));
    expect(places).toEqual(["nav-live", "nav-devices", "nav-threats", "nav-status", "nav-analysis", "nav-admin", "nav-more"]);
    expect(order.at(-1)).toBe("monitor-action");
    await page.getByTestId("nav-more").focus();
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("nav-more")).toHaveAttribute("aria-expanded", "true");
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("nav-more")).toBeFocused();
  });

  test("the sections are in the bar with their pages as tabs, and in the menu where the bar has no room", async ({ page }) => {
    const sections = { "nav-status": ["commandCenter", "telemetry", "orbital", "overviewV1"], "nav-analysis": ["sensors", "mlCenter", "modelLab"], "nav-admin": ["users", "audit", "tablet"] };
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/live");
    for (const [id, pages] of Object.entries(sections)) {
      await page.getByTestId(id).click();
      const tabs = page.getByTestId("place-views").getByRole("link");
      await expect(tabs).toHaveCount(pages.length);
      for (const name of pages) {
        await page.getByTestId(`view-${name}`).click();
        await expect(page.getByTestId(`view-${name}`)).toHaveAttribute("aria-current", "page");
        await expect(page.getByTestId(id)).toHaveAttribute("aria-current", /page|true/);
        await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      }
    }
    await page.getByTestId("nav-more").click();
    const menu = page.getByTestId("app-navigation");
    await expect(menu.getByTestId("nav-telemetry")).toBeHidden();
    await expect(menu.getByTestId("nav-demo")).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    for (const name of ["nav-command-center", "nav-telemetry", "nav-sensors", "nav-users", "nav-tablet"]) await expect(menu.getByTestId(name)).toBeVisible();
    await expect(page.locator(".ak-bottom li")).toHaveCount(4);
    await menu.getByTestId("nav-telemetry").click();
    await expect(page).toHaveURL(/\/telemetry$/);
    await expect(page.getByTestId("place-views")).toBeVisible();
  });

  test("motion: runs, can be paused without touching the session, and follows the system setting", async ({ page, browser }) => {
    await page.goto("/live");
    await run(page);
    const picture = (p = page) => p.getByTestId("flow-ring").evaluate(e => (e.matches("canvas") ? e as HTMLCanvasElement : e.querySelector("canvas")!).toDataURL());
    const moves = async (p = page) => { const a = await picture(p); await p.waitForTimeout(500); return a !== await picture(p); };
    await expect(page.getByTestId("monitor")).toHaveAttribute("data-phase", "test");
    await expect.poll(() => moves()).toBe(true);
    await page.getByRole("button", { name: /[Aa]nimasyon/ }).first().click();
    await expect(page.locator("html")).toHaveAttribute("data-motion", "off");
    await page.waitForTimeout(1500);
    expect(await moves()).toBe(false);
    expect((await snapshot(page)).session.state).toBe("running");
    const cx = await browser.newContext({ baseURL: ORIGIN, storageState: `${process.env.E2E_DIR}/admin.json`, reducedMotion: "reduce" }), still = await cx.newPage();
    await still.goto("/live");
    await expect(still.getByTestId("monitor")).toHaveAttribute("data-phase", "test");
    await still.waitForTimeout(1500);
    expect(await moves(still)).toBe(false);
    await cx.close();
  });

  test("closing the application is in the menu, asks first, and going back sends nothing", async ({ page, seen }) => {
    await page.goto("/live");
    await settled(page);
    await page.getByTestId("nav-more").click();
    await page.getByTestId("quit").click();
    const question = page.getByTestId("quit-dialog");
    await expect(question).toContainText("AğNöbet kapatılsın mı?");
    await page.getByTestId("quit-cancel").click();
    await expect(question).toHaveCount(0);
    await expect(page.getByTestId("nav-more")).toBeFocused();
    expect(seen.posts).toEqual([]);
  });

  test("only this computer's own address is answered", async ({ request }) => {
    for (const url of ["/login", "/live", "/api/v1/live/snapshot", "/icon.svg"]) {
      expect((await request.get(url, { headers: { Host: "evil.example" }, maxRedirects: 0 })).status(), url).toBeGreaterThanOrEqual(400);
    }
    expect((await request.get("/login")).status()).toBe(200);
  });
});

test.describe("figures come from the server", () => {
  test("traffic: every selectable second shows the time and the values of the API", async ({ page }) => {
    await page.goto("/live/traffic");
    await run(page);
    const chart = page.getByTestId("chart-ways");
    await expect.poll(async () => Number(await chart.getAttribute("data-points")), { timeout: 20_000 }).toBeGreaterThan(5);
    await chart.getByRole("button", { name: "Tablo" }).click();
    const rows = await chart.locator("tbody tr").evaluateAll(all => all.map(r => ({ at: r.querySelector("time")!.dateTime, label: r.querySelector("time")!.textContent!, cells: [...r.querySelectorAll("td.num")].map(c => c.textContent!) })));
    const { body } = await api<{ snapshot: { traffic: { series: { measuredAt: string; inboundBytes: number; outboundBytes: number; bytes: number }[] } } }>(page, "/api/v1/live/snapshot?view=runtime-v2");
    const by = new Map(body.snapshot.traffic.series.map(p => [p.measuredAt, p]));
    const shown = (cell: string) => { const [, n, unit] = /^([\d.,]+)\s*(B|kB|MB)\/sn$/.exec(cell)!; return Number(n!.replaceAll(".", "").replace(",", ".")) * { B: 1, kB: 1e3, MB: 1e6 }[unit as "B"]; };
    expect(rows.length).toBeGreaterThan(5);
    let measured = 0;
    for (const row of rows.slice(1)) {                                                    // the newest second may still grow
      const p = by.get(row.at);
      // The API sends no row for a second without a packet; the page may show such a second only as zero.
      if (!p) { expect(row.cells.slice(0, 2).map(shown), `the API has no ${row.at}`).toEqual([0, 0]); continue; }
      measured += 1;
      expect(Math.abs(shown(row.cells[0]!) - p.inboundBytes)).toBeLessThanOrEqual(p.inboundBytes * 0.06 + 1);
      expect(Math.abs(shown(row.cells[1]!) - p.outboundBytes)).toBeLessThanOrEqual(p.outboundBytes * 0.06 + 1);
      expect(p.inboundBytes + p.outboundBytes).toBeLessThanOrEqual(p.bytes);
    }
    expect(measured).toBeGreaterThan(3);
    // The same second read with the keyboard on the chart.
    await chart.getByRole("button", { name: "Grafik" }).click();
    const area = chart.locator(".ts-area");
    await area.focus();
    for (let i = 0; i < 3; i += 1) await page.keyboard.press("ArrowLeft");
    const tip = await area.locator(".ts-tip").textContent(), match = rows.find(r => tip!.includes(r.label));
    if (match) for (const cell of match.cells) expect(tip).toContain(cell);
    // And by touch or mouse, over the whole width.
    const box = (await area.boundingBox())!;
    for (const share of [0.99, 0.97, 0.5]) { await page.mouse.move(box.x + box.width * share, box.y + 40); await expect(area.locator(".ts-tip")).toHaveCount(1); }
  });

  test("devices: the numbers of the API, no total without proof, sources off", async ({ page, seen }) => {
    await page.goto("/devices");
    await run(page);
    await expect(page.getByTestId("devices")).toHaveAttribute("data-state", "ready", { timeout: 15_000 });
    await expect(page.getByTestId("devices-total")).toHaveAttribute("data-known", "false");
    const { body } = await api<{ sections: Record<string, { listed: number }>; connectedClients: { total: null } }>(page, "/api/v1/network/inventory");
    expect(body.connectedClients.total).toBeNull();
    for (const [view, id] of [["devices", "networkDevices"], ["internet", "internetEndpoints"], ["other", "otherNetworks"]] as const) {
      await expect.poll(async () => { const now = (await api<typeof body>(page, "/api/v1/network/inventory")).body.sections[id]!.listed; return (await page.getByTestId(`devices-view-${view}`).textContent())!.trim().endsWith(String(now)); }, { timeout: 12_000 }).toBe(true);
    }
    await expect(page.getByTestId("source-windows_neighbors")).toHaveAttribute("data-state", /off/);
    await expect(page.getByTestId("source-router_client_list")).toHaveAttribute("data-state", /off/);
    expect(seen.posts).toEqual([]);
  });

  test("an unreadable device list is not an empty network", async ({ page }) => {
    await page.route("**/api/v1/network/inventory", r => r.fulfill({ status: 503, json: { error: "unavailable" } }));
    await page.goto("/devices");
    await expect(page.getByTestId("devices-failed")).toContainText("cihaz olmadığı anlamına gelmez", { timeout: 15_000 });
    await expect(page.getByTestId("devices-seen")).toHaveCount(0);
  });

  test("a sweep of addresses makes an alert that explains itself; a decision is shown after the server took it", async ({ page }) => {
    test.setTimeout(80_000);
    await page.goto("/threats");
    await idle(page);
    await run(page, "spread");
    const alert = page.getByTestId("ids-alert").first();
    await expect(alert).toBeVisible({ timeout: 45_000 });
    await expect(alert).toHaveAttribute("data-source", "lab_live");
    const detail = page.getByTestId("ids-alert-detail");
    if (!await detail.count()) await alert.getByRole("button").first().click();
    for (const words of ["Ne oldu, ne zaman?", "Hangi trafik?", "Neden şüpheli?", "Ne kontrol edilmeli?"]) await expect(detail).toContainText(words);
    await expect(page.getByTestId("nav-alarm")).toBeVisible();
    await page.route("**/alerts/*/*", r => r.fulfill({ status: 503, json: { error: "unavailable" } }));
    const act = detail.locator("[data-testid^=ids-alert-]").filter({ has: page.locator("xpath=self::button") }).first(), before = await alert.getAttribute("data-status");
    await act.click();
    await expect(page.getByTestId("ids-error")).toBeVisible();
    await expect(alert).toHaveAttribute("data-status", before!);
    await page.unroute("**/alerts/*/*");
    await act.click();
    await expect(alert).not.toHaveAttribute("data-status", before!, { timeout: 10_000 });
    command("stop");
  });

  test("artificial intelligence: off, with the server's reason; an older server gives none", async ({ page }) => {
    await page.goto("/ml#shadow");
    await expect(page.getByTestId("ai-now")).toHaveAttribute("data-state", /noModel|off/);
    await expect(page.getByTestId("ai-live")).toHaveText("Onaylı canlı model yok");
    const { body } = await api<Record<string, unknown>>(page, "/api/v1/ml/shadow");
    expect(body.diagnosis).toMatchObject({ scoreAvailable: false });
    delete body.diagnosis;
    await page.route("**/api/v1/ml/shadow", r => r.fulfill({ json: body }));
    await page.reload();
    await expect(page.getByTestId("ai-now")).toHaveAttribute("data-state", "old");
    await expect(page.getByTestId("ai-why")).toHaveCount(0);
  });

  test("artificial intelligence: live and recorded analysis stand apart, and without a model there is no chart", async ({ page }) => {
    await page.goto("/ml#shadow");
    await expect(page.getByTestId("ai-origin")).toHaveAttribute("data-origin", "live");
    await expect(page.getByTestId("ai-no-line")).toBeVisible();
    await expect(page.getByTestId("live-line")).toHaveCount(0);
    await expect(page.getByTestId("trial-chart")).toHaveCount(0);
    await page.getByTestId("ai-no-line").getByRole("link").click();
    await expect(page.getByTestId("tab-recorded")).toHaveAttribute("aria-selected", "true");
    await expect(page.getByTestId("ai-origin")).toHaveAttribute("data-origin", "recorded");
    await expect(page.getByTestId("replay")).toBeVisible();
    await page.getByTestId("replay-once").locator("summary").first().click();
    await expect(page.getByTestId("model-trial")).toBeVisible();
  });
});
