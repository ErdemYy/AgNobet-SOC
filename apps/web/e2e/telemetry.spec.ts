import { expect, test, type Page } from "@playwright/test";

import { apiFetch, signIn, VIEWPORTS } from "./helpers";

/**
 * Telemetry page against the REAL API and REAL database rows (offline Suricata +
 * Zeek analysis of the synthetic lab PCAP), signed in as the random e2e ADMIN
 * (admins see every sensor's observations). Only the disconnected-state test
 * intercepts network calls, mirroring smoke.spec.ts.
 */

test.beforeEach(async ({ page }) => {
  await signIn(page, "admin");
});

async function openReady(page: Page) {
  await page.goto("/telemetry");
  await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  await expect(page.getByTestId("event-row").first()).toBeVisible({ timeout: 20_000 });
}

async function overflow(page: Page) {
  return page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
}

test("renders the Turkish telemetry page with real data and provenance", async ({ page }) => {
  await page.goto("/telemetry");
  await expect(page.locator("html")).toHaveAttribute("lang", "tr");
  await expect(page).toHaveTitle(/Telemetri/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Telemetri");
  await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });

  await expect(page.getByTestId("provenance-badge")).toHaveText("Laboratuvar / PCAP Kaydı");
  await expect(page.getByTestId("provenance-note")).toContainText("gerçek Suricata ve Zeek");

  const source = page.getByTestId("source-status");
  await expect(source).toBeVisible();
  await expect(source).toHaveAttribute("data-state", "connected");
  await expect(page.getByTestId("source-mode")).toHaveText("Çevrimdışı PCAP analizi");

  // The newest analysis run in the database (the lab fixture, or a later lab
  // scenario such as the Phase 2B detection PCAP): exactly what the API reports.
  const summary = (await apiFetch(page, "/api/v1/telemetry/summary")).body as { last_run: { pcap_name: string } | null };
  expect(summary.last_run?.pcap_name).toMatch(/\.pcap$/);
  const run = page.getByTestId("last-run");
  await expect(run).toContainText(summary.last_run!.pcap_name);
  await expect(run).toContainText("Suricata");
  await expect(run).toContainText("Zeek");

  // Never presented as a live feed.
  await expect(page.getByText(/canlı bir ağ akışı değildir/i).first()).toBeVisible();
});

test("totals shown match the real API summary", async ({ page }) => {
  const summary = (await apiFetch(page, "/api/v1/telemetry/summary")).body as {
    total_events: number;
    by_engine: Record<string, number>;
  };
  await openReady(page);
  const shown = (await page.getByTestId("total-observations-value").innerText()).replace(/\D/g, "");
  expect(Number(shown)).toBe(summary.total_events);
  // The page formats counts for its locale (Turkish default: 1.199).
  await expect(page.getByTestId("count-suricata")).toContainText((summary.by_engine.suricata ?? 0).toLocaleString("tr"));
  await expect(page.getByTestId("count-zeek")).toContainText((summary.by_engine.zeek ?? 0).toLocaleString("tr"));
});

test("lists real event rows from the database", async ({ page }) => {
  const events = (await apiFetch(page, "/api/v1/telemetry/events?limit=200")).body as { items: unknown[] };
  await openReady(page);
  const rows = page.getByTestId("event-row");
  expect(await rows.count()).toBe(Math.min(50, events.items.length));
  await expect(page.getByTestId("events-table")).toBeVisible();
  await expect(page.getByTestId("event-provenance").first()).toHaveText("Laboratuvar / PCAP Kaydı");
});

test("filters engine=suricata + kind=ids_alert to the fixture alert, and opens its detail", async ({ page }) => {
  await openReady(page);
  await page.getByTestId("filter-engine").selectOption("suricata");
  await page.getByTestId("filter-kind").selectOption("ids_alert");

  const rows = page.getByTestId("event-row");
  await expect(rows.first()).toBeVisible({ timeout: 15_000 });
  // Once the filtered response lands, every row is a Suricata IDS alert.
  await expect(page.locator("[data-testid=event-row]:not([data-kind=ids_alert][data-engine=suricata])")).toHaveCount(0, {
    timeout: 15_000,
  });
  const fixtureAlert = rows.filter({ hasText: "AGNOBET FIXTURE canary URI" }).first();
  await expect(fixtureAlert).toBeVisible();

  await fixtureAlert.getByTestId("event-open").click();
  const detail = page.getByTestId("event-detail");
  await expect(detail).toBeVisible();
  await expect(detail).toHaveAttribute("data-state", "ready", { timeout: 15_000 });
  await expect(detail).toHaveAttribute("aria-modal", "true");
  await expect(page.getByTestId("detail-log-file")).toContainText("eve.json");
  await expect(page.getByTestId("detail-source")).toContainText("8.0.8");
  await expect(page.getByTestId("detail-attributes")).toContainText("9000001");
  await expect(page.getByTestId("detail-provenance")).toHaveText("Laboratuvar / PCAP Kaydı");

  // Focus management: focus starts on Close, Esc closes and restores focus to the opener.
  await expect(page.getByTestId("event-detail-close")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(detail).toHaveCount(0);
  await expect(fixtureAlert.getByTestId("event-open")).toBeFocused();
});

test("protocol and time-range filters work against the real API", async ({ page }) => {
  await openReady(page);

  await page.getByTestId("filter-protocol").selectOption("dns");
  await expect(page.getByTestId("event-row").first()).toBeVisible();
  const all = await page.getByTestId("event-row").count();
  expect(all).toBeGreaterThan(0);

  // A wide range keeps rows; a future-only range yields the filtered-empty message.
  await page.getByTestId("filter-since").fill("2020-01-01T00:00");
  await page.getByTestId("filter-until").fill("2100-01-01T00:00");
  await expect(page.getByTestId("event-row").first()).toBeVisible();
  await expect(page.getByTestId("event-row")).toHaveCount(all);

  await page.getByTestId("filter-since").fill("2090-01-01T00:00");
  await expect(page.getByTestId("events-empty")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready");

  await page.getByTestId("filter-reset").click();
  await expect(page.getByTestId("event-row").first()).toBeVisible();
});

test("switches to English", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await openReady(page);
  await page.getByRole("button", { name: "English" }).first().click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Telemetry");
  await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  await expect(page.getByTestId("provenance-badge")).toHaveText("Lab / PCAP Recording");
  await expect(page.getByTestId("provenance-note")).toContainText("real Suricata and Zeek engines");
  await expect(page.getByText(/not a live network feed/i).first()).toBeVisible();
});

test("shows a disconnected state when the telemetry API cannot be reached", async ({ page }) => {
  await page.route("**/api/v1/telemetry/**", (route) => route.abort("connectionrefused"));
  await page.goto("/telemetry");
  await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "disconnected", { timeout: 20_000 });
  await expect(page.getByTestId("telemetry-disconnected")).toContainText("API'ye ulaşılamıyor");
  await expect(page.getByTestId("event-row")).toHaveCount(0);
});

test("the home page links signed-in users to the dashboard (telemetry)", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(page.getByTestId("landing-signin")).toHaveCount(0);
  await page.getByTestId("landing-dashboard").click();
  await expect(page).toHaveURL(/\/telemetry$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Telemetri");
});

for (const vp of VIEWPORTS) {
  test(`telemetry layout holds at ${vp.width}px (${vp.name})`, async ({ page }) => {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await openReady(page);
    expect(await overflow(page)).toBeLessThanOrEqual(0);

    // Table header from 768px up, stacked labelled cards below.
    const header = page.getByRole("columnheader").first();
    if (vp.width >= 768) await expect(header).toBeVisible();
    else await expect(header).toBeHidden();

    await page.screenshot({ path: `test-results/screens/telemetry-${vp.width}.png`, fullPage: true });

    await page.getByTestId("event-open").first().click();
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-state", "ready", { timeout: 15_000 });
    expect(await overflow(page)).toBeLessThanOrEqual(0);
    const box = await page.getByTestId("event-detail").boundingBox();
    expect(box!.x + box!.width).toBeLessThanOrEqual(vp.width + 1);
    // The drawer must sit above the fixed site header: its close button is the
    // topmost element at its own centre (regression: header covered it at 375px).
    const close = page.getByTestId("event-detail-close");
    const cb = (await close.boundingBox())!;
    const topmost = await page.evaluate(
      ({ x, y }) => document.elementFromPoint(x, y)?.closest("[data-testid]")?.getAttribute("data-testid") ?? null,
      { x: cb.x + cb.width / 2, y: cb.y + cb.height / 2 },
    );
    expect(topmost).toBe("event-detail-close");
    await page.screenshot({ path: `test-results/screens/telemetry-detail-${vp.width}.png` });
  });
}
