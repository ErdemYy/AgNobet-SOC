import { expect, test, type Page } from "@playwright/test";
import { randomUUID } from "node:crypto";

import { account } from "./accounts";
import { overflow, signIn } from "./helpers";

type Observation = { id: string; engine: string; observed_at: string; record_sha256: string };

async function get<T>(page: Page, path: string): Promise<T> {
  const response = await page.request.get(`/api/v1${path}`);
  expect(response.status()).toBe(200);
  return response.json() as Promise<T>;
}

for (const [slot, width] of [1440, 390].entries()) {
  const scenario = test.extend({
    timezoneId: slot === 0 ? "Europe/Istanbul" : "America/New_York",
  });
  scenario(`analyst follows persisted evidence end to end at ${width}px`, async ({ page, browser }) => {
    test.setTimeout(90_000);
    await page.setViewportSize({ width, height: 900 });
    await signIn(page, "analyst", "/overview");
    const cases = await get<{ items: { id: string; is_synthetic: boolean; risk_score: number }[] }>(page, "/incidents?status=new&status=triaged&status=investigating");
    const item = cases.items.filter(row => row.is_synthetic).sort((a, b) => a.id.localeCompare(b.id))[slot];
    test.skip(!item, "Requires the isolated correlation fixture with at least two open synthetic cases.");
    if (!item) return;
    const evidence = await get<{ signals: { id: string; observations: Observation[] }[] }>(page, `/incidents/${item.id}/evidence`);
    const member = evidence.signals.find(row => row.observations.length > 0);
    expect(member).toBeDefined();
    if (!member) return;
    const event = member.observations[0]!;
    const tally = await get<{ total_events: number }>(page, "/telemetry/summary");
    await expect(page.getByTestId("overview-observations")).toContainText(tally.total_events.toLocaleString("tr"));
    await expect(page.getByTestId("overview-incidents-link")).toHaveAttribute("href", "/incidents?status=open");
    await page.getByTestId("overview-observations-link").click();
    await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready");

    const start = new Date(Date.parse(event.observed_at) - 2000).toISOString().slice(0, 19);
    await page.getByTestId("filter-engine").selectOption(event.engine);
    await page.getByTestId("filter-since").fill(start);
    const end = new Date(Date.parse(event.observed_at) + 2000).toISOString().slice(0, 19);
    await page.getByTestId("filter-until").fill(end);
    await expect(page).toHaveURL(/engine=/);
    expect(new URL(page.url()).searchParams.get("since")).toBe(`${start}.000Z`);
    await page.reload();
    await expect(page.getByTestId("filter-engine")).toHaveValue(event.engine);
    if (slot === 0) {
      const other = await browser.newContext({
        storageState: await page.context().storageState(),
        timezoneId: "America/New_York",
      });
      try {
        const shared = await other.newPage();
        await shared.goto(page.url());
        await expect(shared.getByText(/America\/New_York/).first()).toBeVisible();
        const rows = (target: Page) => target.getByTestId("event-row")
          .evaluateAll(elements => elements.map(element => element.getAttribute("data-event-id")));
        await expect(page.getByTestId("event-row").first()).toBeVisible();
        const expected = await rows(page);
        await expect.poll(() => rows(shared)).toEqual(expected);
      } finally {
        await other.close();
      }
    }
    const row = page.locator(`[data-event-id="${event.id}"]`);
    for (let n = 0; n < 12 && await row.count() === 0; n++) {
      await expect(page.getByTestId("event-row").first()).toBeVisible();
      if (await row.count() || !await page.getByTestId("events-load-more").isVisible()) break;
      const length = await page.getByTestId("event-row").count();
      await page.getByTestId("events-load-more").click();
      await expect.poll(() => page.getByTestId("event-row").count()).toBeGreaterThan(length);
    }
    await row.getByTestId("event-open").click();
    const detail = page.getByTestId("event-detail");
    await expect(detail).toHaveAttribute("data-state", "ready");
    await expect(detail.getByTestId("detail-provenance")).toBeVisible();
    const matches = await get<{ items: { id: string }[] }>(page, `/detections/signals?event_id=${event.id}`);
    expect(matches.items.some(signal => signal.id === member.id)).toBe(true);
    await detail.locator(`[data-testid="event-signal-link"][href="/detections?signal=${member.id}"]`).click();
    await expect(page.getByTestId("detail-explanation")).toBeVisible();
    await expect(page.getByTestId("signal-evidence-link").first()).toHaveAttribute("href", /\/telemetry\?event=/);
    await page.locator(`[data-testid="signal-case-link"][href="/incidents/${item.id}"]`).click();
    await expect.poll(async () => Number((await page.getByTestId("incident-risk").textContent())?.trim().split(" ")[0]?.replace(",", "."))).toBe(item.risk_score);
    await expect(page.getByTestId("incident-not-compromise")).toBeVisible();
    await expect(page.getByTestId("risk-breakdown")).toBeVisible();
    await page.getByTestId("incident-evidence-link").first().click();
    await expect(page).toHaveURL(/\/telemetry\?event=/);
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-state", "ready");
    await page.goBack();

    await page.getByTestId("action-claim").click();
    await expect.poll(async () => (await get<{ assignee: { id: string } | null }>(page, `/incidents/${item.id}`)).assignee?.id).toBe(account("analyst").id);
    const note = `Investigation QA ${randomUUID()}`;
    await page.getByTestId("action-note-body").fill(note);
    await page.getByTestId("action-note-submit").click();
    await expect(page.getByTestId("timeline-note-body").filter({ hasText: note })).toHaveCount(1);
    const current = await get<{ allowed: { transitions: string[] } }>(page, `/incidents/${item.id}`);
    const nextState = current.allowed.transitions.find(value => value === "triaged" || value === "investigating");
    expect(nextState).toBeDefined();
    await page.getByTestId("action-transition-select").selectOption(nextState!);
    await page.getByTestId("action-transition-submit").click();
    await expect(page.getByTestId("incident-status")).toHaveAttribute("data-value", nextState!);
    await page.reload();
    await expect(page.getByTestId("timeline-note-body").filter({ hasText: note })).toHaveCount(1);
    await expect(page.getByTestId("incident-status")).toHaveAttribute("data-value", nextState!);

    await page.getByTestId("incident-orbital-link").click();
    await expect(page.getByTestId("orbital-view")).toHaveAttribute("data-state", "ready");
    const scope = await get<{ observations: { id: string }[] }>(page, `/visualization/observations?incident_id=${item.id}&limit=500`);
    await page.getByRole("button", { name: "Statik görünüm", exact: true }).click();
    await expect(page.getByTestId("orbital-static")).toBeVisible();
    await page.locator(".orb-access").first().locator("summary").click();
    await page.locator(".orb-node-list button").first().click();
    await page.getByTestId("orbital-evidence-jump").click();
    await expect(page.getByTestId("orbital-selection").locator("h2")).toBeFocused();
    const source = page.locator(".orb-evidence li button").first();
    const id = (await source.locator("code").textContent())?.trim();
    expect(scope.observations.some(row => row.id === id)).toBe(true);
    await source.click();
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-state", "ready");
    await page.keyboard.press("Escape");
    await page.getByTestId("orbital-case-link").click();
    await page.getByTestId("action-release").click();
    await expect.poll(async () => (await get<{ assignee: unknown }>(page, `/incidents/${item.id}`)).assignee).toBeNull();
    expect(await overflow(page)).toBe(0);
    if (width < 768) await page.locator(".soc-topbar .soc-menu-toggle").click();
    await page.getByRole("button", { name: "Çıkış yap", exact: true }).last().click();
    await expect(page).toHaveURL(/\/login$/);
    await page.goto(`/incidents/${item.id}`);
    await expect(page).toHaveURL(/\/login\?next=/);
    expect((await page.request.get(`/api/v1/incidents/${item.id}/evidence`)).status()).toBe(401);
  });
}
