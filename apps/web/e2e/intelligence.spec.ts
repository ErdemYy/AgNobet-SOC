import { expect, test, type Page } from "@playwright/test";

import { apiFetch, overflow, signIn, VIEWPORTS, watchCsp } from "./helpers";

/**
 * Threat Intelligence Center against the REAL stack. Provider status, counts
 * and rows are compared with the API for the same session; nothing is assumed
 * beyond what README → Threat intelligence sets up (real Feodo/KEV refreshes and
 * the synthetic lab providers in the isolated test database).
 */

interface Provider {
  id: string;
  status: string;
  enabled: boolean;
  configured: boolean;
  url: string | null;
}
interface Summary {
  indicators_active: number;
  matches_total: number;
  vulnerabilities: number;
}

async function tab(page: Page, id: string) {
  await page.getByTestId(`intel-tab-${id}`).click();
  await expect(page.getByTestId(`intel-tab-${id}`)).toHaveAttribute("aria-selected", "true");
}

test("anonymous visitors are sent to sign-in and the API refuses them", async ({ page }) => {
  await page.goto("/intelligence");
  await expect(page).toHaveURL(/\/login\?next=%2Fintelligence$/);
  expect((await page.request.get("/api/v1/intelligence/summary")).status()).toBe(401);
  expect((await page.request.post("/api/v1/intelligence/providers/cisa-kev/refresh")).status()).toBe(403); // CSRF origin first
});

test("overview shows the API's real counts and the not-proof notice", async ({ page }) => {
  const violations = watchCsp(page);
  await signIn(page, "analyst", "/intelligence");
  const s = (await apiFetch(page, "/api/v1/intelligence/summary")).body as Summary;
  await expect(page.getByTestId("intel-not-proof")).toBeVisible();
  await expect(page.getByTestId("summary-active-indicators")).toContainText(String(s.indicators_active));
  await expect(page.getByTestId("summary-vulns")).toContainText(String(s.vulnerabilities));
  await expect(page.getByTestId("summary-matches")).toContainText(String(s.matches_total));
  await expect(page.locator("body")).not.toContainText(/contained|engellendi|blocked/i);
  expect(violations, violations.join("\n")).toEqual([]);
});

test("providers report observed status; analysts get no refresh control or configuration", async ({ page }) => {
  await signIn(page, "analyst", "/intelligence");
  const providers = ((await apiFetch(page, "/api/v1/intelligence/providers")).body as { items: Provider[] }).items;
  await tab(page, "providers");
  await expect(page.getByTestId("provider-row")).toHaveCount(providers.length);
  for (const p of providers) {
    await expect(page.locator(`[data-testid=provider-row][data-id="${p.id}"]`)).toHaveAttribute("data-status", p.status);
    expect(p.url).toBeNull();
  }
  const keyed = providers.find((p) => !p.configured);
  if (keyed) await expect(page.locator(`[data-testid=provider-row][data-id="${keyed.id}"]`).getByTestId("provider-hint")).toBeVisible();
  await expect(page.getByTestId("provider-refresh")).toHaveCount(0);
  await expect(page.getByTestId("providers-admin-note")).toBeVisible();
  const body = await page.content();
  expect(body).not.toMatch(/X-OTX-API-KEY|Auth-Key:/);
});

test("admin queues a refresh (never pretends it ran) and sees the refresh history", async ({ page }) => {
  await signIn(page, "admin", "/intelligence");
  await tab(page, "providers");
  const row = page.locator('[data-testid=provider-row][data-id="cisa-kev"]');
  await row.getByTestId("provider-refresh").click();
  const result = page.getByTestId("refresh-result");
  await expect(result).toBeVisible();
  // First run: queued; a later run while the job still waits: in progress. Never "done".
  await expect(result).toContainText(/kuyru|queued|devam|progress/i);
  const toggle = row.getByTestId("provider-history-toggle");
  if ((await toggle.getAttribute("aria-expanded")) !== "true") await toggle.click(); // refresh may open it already
  await expect(page.getByTestId("refresh-row").first()).toBeVisible();
});

test("indicator explorer and detail: provenance, limitations, hostile metadata stays text", async ({ page }) => {
  await signIn(page, "analyst", "/intelligence");
  await tab(page, "indicators");
  await page.getByTestId("filter-q").fill("203.0.113.21");
  await page.getByTestId("filter-apply").click();
  const rows = page.getByTestId("indicator-row");
  const api = (await apiFetch(page, "/api/v1/intelligence/indicators?q=203.0.113.21")).body as { total: number };
  await expect(rows).toHaveCount(api.total);
  if (api.total === 0) return;
  await expect(rows.first()).toContainText("<img src=x onerror=alert(1)>");
  expect(await page.locator("[data-testid=indicators-table] img").count()).toBe(0);
  await rows.first().getByTestId("indicator-open").click();
  await expect(page.getByTestId("indicator-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  await expect(page.getByTestId("source-row").first()).toBeVisible();
  await expect(page.getByTestId("indicator-limitations")).toBeVisible();
  await expect(page.getByTestId("indicator-not-proof")).toBeVisible();
  expect(await page.locator("main img").count()).toBe(0);
});

test("match explorer shows method and observation provenance", async ({ page }) => {
  await signIn(page, "analyst", "/intelligence");
  await tab(page, "matches");
  const api = (await apiFetch(page, "/api/v1/intelligence/matches?limit=25")).body as { total: number; items: { method: string }[] };
  if (api.total === 0) {
    await expect(page.getByTestId("matches-empty")).toBeVisible();
    return;
  }
  await expect(page.getByTestId("match-row")).toHaveCount(api.items.length);
  await expect(page.getByTestId("match-provenance").first()).toContainText(/(conn\.log|eve\.json|dns\.log|http\.log|ssl\.log):\d+/);
});

test("KEV is shown as a vulnerability catalog with search", async ({ page }) => {
  await signIn(page, "analyst", "/intelligence");
  await tab(page, "vulnerabilities");
  await expect(page.getByTestId("vulns-note")).toBeVisible();
  const api = (await apiFetch(page, "/api/v1/intelligence/vulnerabilities?limit=1")).body as { total: number; items: { cve_id: string }[] };
  if (api.total === 0) return;
  const cve = api.items[0]!.cve_id;
  await page.getByTestId("vulns-section").getByTestId("filter-q").fill(cve);
  await page.getByTestId("vulns-section").getByTestId("filter-apply").click();
  await expect(page.getByTestId("vuln-row")).toHaveCount(1);
  await expect(page.getByTestId("vuln-cve").first()).toHaveText(cve);
});

test("navigation offers intelligence in TR and EN; malformed ids are not found", async ({ page }) => {
  await signIn(page, "analyst", "/intelligence");
  await expect(page.getByTestId("nav-intelligence").first()).toHaveText(/Bilinen tehditler/);
  await page.context().addCookies([{ name: "agnobet-locale", value: "en", url: new URL(page.url()).origin }]);
  await page.reload();
  await expect(page.getByTestId("nav-intelligence").first()).toHaveText(/Known threats/);
  await page.goto("/intelligence/indicators/not-a-uuid");
  await expect(page.getByTestId("indicator-state")).toHaveAttribute("data-state", "not_found");
});

for (const vp of VIEWPORTS) {
  test(`no horizontal overflow at ${vp.width}px`, async ({ page }) => {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await signIn(page, "admin", "/intelligence");
    await expect(page.getByTestId("intel-summary")).toBeVisible({ timeout: 20_000 });
    for (const id of ["overview", "providers", "indicators", "matches", "vulnerabilities"]) {
      await tab(page, id);
      await page.waitForLoadState("networkidle");
      await expect(page.getByTestId("intel-panel")).not.toContainText(/Yükleniyor|Loading/); // measure loaded content
      expect(await overflow(page), id).toBeLessThanOrEqual(0);
    }
  });
}
