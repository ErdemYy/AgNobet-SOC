import { expect, test, type Page } from "@playwright/test";

import { apiFetch, overflow, signIn, VIEWPORTS, watchCsp } from "./helpers";

/**
 * Incident case management against the REAL stack (production build + API +
 * PostgreSQL). Incidents come from the real correlator (README → Correlation
 * lab scenario). Every number shown is compared with the API for the same
 * session; with no incidents the empty state is tested and the rest skipped.
 * Mutating tests leave an append-only trail (history, notes) on lab incidents;
 * they always start from the incident's current server state.
 */

interface Summary {
  total: number;
  open: number;
  by_origin: { derived: number; lab_simulation: number };
}
interface Item {
  id: string;
  status: string;
  version: number;
  assignee: { id: string } | null;
  signal_count: number;
}
interface Page_ {
  items: Item[];
  total: number;
}

const XSS = `<img src=x onerror="window.__xss=1"><script>window.__xss=2</script> e2e-${Date.now()}`;

async function summary(page: Page): Promise<Summary> {
  return (await apiFetch(page, "/api/v1/incidents/summary")).body as Summary;
}

async function csrf(page: Page): Promise<string> {
  return ((await apiFetch(page, "/api/v1/auth/session")).body as { csrf_token: string }).csrf_token;
}

/** Same-origin POST with the session's CSRF token (what the app does). */
async function post(page: Page, path: string, body: unknown) {
  const token = await csrf(page);
  return page.evaluate(
    async ({ path, body, token }) => {
      const r = await fetch(path, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": token },
        body: JSON.stringify(body),
      });
      return { status: r.status, body: (await r.json()) as Record<string, unknown> };
    },
    { path, body, token },
  );
}

/**
 * An open incident for a mutating test. `slot` keeps the two mutating tests on
 * different incidents (stable order by id), and they also run serially.
 */
async function openIncident(page: Page, slot: 0 | 1): Promise<Item | null> {
  const list = (await apiFetch(page, "/api/v1/incidents?status=new&status=triaged&status=investigating&limit=100&sort=created_at&order=asc")).body as Page_;
  const ordered = [...list.items].sort((a, b) => a.id.localeCompare(b.id));
  return ordered[slot] ?? ordered[0] ?? null;
}

test("anonymous visitors are sent to sign-in and the API refuses them", async ({ page }) => {
  await page.goto("/incidents");
  await expect(page).toHaveURL(/\/login\?next=%2Fincidents$/);
  expect((await page.request.get("/api/v1/incidents")).status()).toBe(401);
  expect((await page.request.post("/api/v1/incidents/00000000-0000-4000-8000-000000000000/notes", { data: {} })).status()).toBe(403);
});

test("overview and list show the API's real counts, lab labelling and the no-compromise notice", async ({ page }) => {
  const violations = watchCsp(page);
  await signIn(page, "admin", "/incidents");
  const s = await summary(page);
  await expect(page.getByTestId("incidents-not-compromise")).toBeVisible();
  await expect(page.getByTestId("summary-total")).toHaveText(String(s.total));
  if (s.total === 0) {
    await expect(page.getByTestId("incidents-state")).toHaveAttribute("data-state", "ready");
    return;
  }
  await expect(page.getByTestId("summary-open")).toHaveText(String(s.open));
  await expect(page.getByTestId("summary-lab")).toHaveText(String(s.by_origin.lab_simulation));
  if (s.by_origin.lab_simulation > 0) await expect(page.getByTestId("incidents-lab-note")).toBeVisible();
  const list = (await apiFetch(page, "/api/v1/incidents?limit=25")).body as Page_;
  await expect(page.getByTestId("incident-row")).toHaveCount(list.items.length);
  await expect(page.getByTestId("incidents-page-summary")).toContainText(String(list.total));
  // No containment state exists anywhere in the UI.
  await expect(page.locator("body")).not.toContainText(/contained|izole edildi|engellendi/i);
  expect(violations, violations.join("\n")).toEqual([]);
});

test("filters are applied by the API", async ({ page }) => {
  await signIn(page, "admin", "/incidents");
  if ((await summary(page)).total === 0) test.skip();
  await page.getByTestId("filter-status").selectOption("closed");
  await page.getByTestId("filter-apply").click();
  const closed = (await apiFetch(page, "/api/v1/incidents?status=closed&limit=25")).body as Page_;
  if (closed.total === 0) await expect(page.getByTestId("incidents-state")).toHaveAttribute("data-state", "ready");
  await expect(page.getByTestId("incident-row")).toHaveCount(closed.items.length);
  for (const row of await page.getByTestId("incident-row").all()) await expect(row).toHaveAttribute("data-status", "closed");
  await page.getByTestId("filter-reset").click();
  await expect(page.getByTestId("incident-row").first()).toBeVisible();
});

test("detail explains the case: score breakdown, signals, timeline time bases and evidence provenance", async ({ page }) => {
  const violations = watchCsp(page);
  await signIn(page, "analyst", "/incidents");
  const list = (await apiFetch(page, "/api/v1/incidents?limit=1&sort=risk_score")).body as Page_;
  const top = list.items[0];
  if (!top) test.skip();
  await page.goto(`/incidents/${top!.id}`);
  await expect(page.getByTestId("incident-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  await expect(page.getByTestId("risk-component")).toHaveCount(7);
  await expect(page.getByTestId("risk-heuristic-note")).toBeVisible();
  const detail = (await apiFetch(page, `/api/v1/incidents/${top!.id}`)).body as { signals: unknown[] };
  await expect(page.getByTestId("incident-signal-row")).toHaveCount(detail.signals.length);
  await expect(page.locator("[data-testid=timeline-entry][data-basis=event]").first()).toBeVisible();
  await expect(page.locator("[data-testid=timeline-entry][data-basis=processing]").first()).toBeVisible();
  await expect(page.getByTestId("evidence-chain")).toBeVisible();
  await expect(page.getByTestId("evidence-source").first()).toContainText(/(conn\.log|eve\.json|dns\.log|ssh\.log|http\.log):\d+/, { timeout: 20_000 });
  await expect(page.getByTestId("incident-not-compromise")).toBeVisible();
  expect(violations, violations.join("\n")).toEqual([]);
});

test.describe.serial("mutations", () => {
test("analyst workflow: claim, note (stored XSS stays text), status change, release", async ({ page }) => {
  let dialogs = 0;
  page.on("dialog", (d) => {
    dialogs += 1;
    void d.dismiss();
  });
  await signIn(page, "admin", "/incidents");
  const target = await openIncident(page, 0);
  if (!target) test.skip();
  if (target!.assignee !== null) {
    const r = await post(page, `/api/v1/incidents/${target!.id}/assign`, { expected_version: target!.version, assignee_id: null });
    expect(r.status).toBe(200);
  }
  await page.context().clearCookies();
  await signIn(page, "analyst", `/incidents/${target!.id}`);
  await expect(page.getByTestId("incident-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });

  await page.getByTestId("action-claim").click();
  await expect(page.getByTestId("action-release")).toBeVisible();

  await page.getByTestId("action-note-body").fill(XSS);
  await page.getByTestId("action-note-submit").click();
  await expect(page.getByTestId("timeline-note-body").filter({ hasText: XSS })).toHaveCount(1);
  expect(await page.evaluate(() => (window as unknown as { __xss?: number }).__xss)).toBeUndefined();
  expect(dialogs).toBe(0);

  const state = (await apiFetch(page, `/api/v1/incidents/${target!.id}`)).body as { status: string; allowed: { transitions: string[] } };
  const to = state.allowed.transitions.find((t) => t === "investigating" || t === "triaged");
  expect(to).toBeTruthy();
  await page.getByTestId("action-transition-select").selectOption(to!);
  await page.getByTestId("action-transition-submit").click();
  await expect(page.getByTestId("incident-status")).toHaveAttribute("data-value", to!);
  await expect(page.locator(`[data-testid=timeline-entry][data-kind=status_changed]`).last()).toBeVisible();

  // Resolving needs a disposition (analyst decision) and a reason first.
  const after = (await apiFetch(page, `/api/v1/incidents/${target!.id}`)).body as { allowed: { resolve_requires_disposition: boolean } };
  expect(after.allowed.resolve_requires_disposition).toBe(true);

  await page.getByTestId("action-release").click();
  await expect(page.getByTestId("action-claim")).toBeVisible();
});

test("a concurrent change shows the conflict notice instead of overwriting", async ({ page }) => {
  await signIn(page, "admin", "/incidents");
  const target = await openIncident(page, 1);
  if (!target) test.skip();
  await page.goto(`/incidents/${target!.id}`);
  await expect(page.getByTestId("incident-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  const shown = Number(await page.getByTestId("incident-state").getAttribute("data-version"));
  // Someone else changes the incident behind this page's back.
  const me = ((await apiFetch(page, "/api/v1/auth/session")).body as { user: { id: string } }).user.id;
  const current = (await apiFetch(page, `/api/v1/incidents/${target!.id}`)).body as Item;
  const other = current.assignee?.id === me ? null : me;
  const r = await post(page, `/api/v1/incidents/${target!.id}/assign`, { expected_version: shown, assignee_id: other });
  expect(r.status).toBe(200);
  // This (stale) page now tries its own change.
  await page.getByTestId("action-note-body").fill("conflict probe");
  const select = page.getByTestId("action-severity-select");
  const currentSeverity = await select.inputValue();
  const values = await select.locator("option").evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value));
  await select.selectOption(values.find((v) => v !== currentSeverity)!); // a real change, so Save is enabled
  await page.getByTestId("action-severity-reason").fill("e2e conflict probe");
  await page.getByTestId("action-severity-submit").click();
  await expect(page.getByTestId("incident-conflict")).toBeVisible();
  await page.getByTestId("incident-conflict-reload").click();
  await expect(page.getByTestId("incident-state")).toHaveAttribute("data-version", String(shown + 1));
  // Clean up: release again.
  const fresh = (await apiFetch(page, `/api/v1/incidents/${target!.id}`)).body as Item;
  if (fresh.assignee) await post(page, `/api/v1/incidents/${target!.id}/assign`, { expected_version: fresh.version, assignee_id: null });
});
});

test("unknown or malformed ids look exactly like hidden incidents", async ({ page }) => {
  await signIn(page, "analyst", "/incidents");
  await page.goto("/incidents/6f1c0a52-9e1b-4d55-8f6b-2c9f0e7b1a33");
  await expect(page.getByTestId("incident-state")).toHaveAttribute("data-state", "not_found", { timeout: 20_000 });
  await page.goto("/incidents/not-a-uuid");
  await expect(page.getByTestId("incident-state")).toHaveAttribute("data-state", "not_found");
  const r = await apiFetch(page, "/api/v1/incidents/6f1c0a52-9e1b-4d55-8f6b-2c9f0e7b1a33/timeline");
  expect(r).toEqual({ status: 404, body: { error: "not_found" } });
});

test("navigation offers incidents to both roles in TR and EN", async ({ page }) => {
  await signIn(page, "analyst", "/incidents");
  await expect(page.getByTestId("nav-incidents").first()).toBeAttached();
  await expect(page.getByTestId("nav-incidents").first()).toHaveText(/Olaylar/);
  await page.context().addCookies([{ name: "agnobet-locale", value: "en", url: new URL(page.url()).origin }]);
  await page.reload();
  await expect(page.getByTestId("nav-incidents").first()).toHaveText(/Incidents/);
});

for (const vp of VIEWPORTS) {
  test(`no horizontal overflow at ${vp.width}px (list and detail)`, async ({ page }) => {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await signIn(page, "admin", "/incidents");
    await expect(page.getByTestId("incidents-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    expect(await overflow(page)).toBeLessThanOrEqual(0);
    const first = ((await apiFetch(page, "/api/v1/incidents?limit=1")).body as Page_).items[0];
    if (!first) return;
    await page.goto(`/incidents/${first.id}`);
    await expect(page.getByTestId("incident-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    await expect(page.getByTestId("evidence-source").first()).toBeVisible({ timeout: 20_000 });
    expect(await overflow(page)).toBeLessThanOrEqual(0);
  });
}
