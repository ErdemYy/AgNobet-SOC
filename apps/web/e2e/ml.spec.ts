import { expect, test, type Page } from "@playwright/test";

import { apiFetch, overflow, signIn, VIEWPORTS, watchCsp } from "./helpers";

/**
 * Machine-learning section against the REAL stack. Values are compared with the
 * API for the same session; nothing is assumed beyond what the isolated test
 * database holds (possibly no registered model at all: the empty states are
 * then what is asserted).
 */

interface Model {
  id: string;
  status: string;
  version_lock: number;
}
interface Health {
  research_inference_rows: number;
  abstained_rows: number;
  operational_inference: string;
  signals_from_ml: string;
}

async function tab(page: Page, id: string) {
  await page.getByTestId(`ml-tab-${id}`).click();
  await expect(page.getByTestId(`ml-tab-${id}`)).toHaveAttribute("aria-selected", "true");
}

test("anonymous visitors are sent to sign-in and the API refuses them", async ({ page }) => {
  await page.goto("/ml");
  await expect(page).toHaveURL(/\/login\?next=%2Fml$/);
  expect((await page.request.get("/api/v1/ml/health")).status()).toBe(401);
  expect((await page.request.post("/api/v1/ml/models/x-model/activate")).status()).toBe(403); // CSRF origin first
});

test("overview shows the research-only banner and the API's real counts", async ({ page }) => {
  const violations = watchCsp(page);
  await signIn(page, "analyst", "/ml");
  const h = (await apiFetch(page, "/api/v1/ml/health")).body as Health;
  await expect(page.getByTestId("ml-research-banner")).toBeVisible();
  await expect(page.getByTestId("ml-research-banner")).toContainText(/araştırma\/gölge|Research\/shadow/);
  await expect(page.getByTestId("summary-research-rows")).toHaveText(String(h.research_inference_rows));
  await expect(page.getByTestId("summary-abstained")).toHaveText(String(h.abstained_rows));
  await expect(page.getByTestId("summary-signals")).toContainText(/Uygulanmadı|Not implemented/);
  expect(h.signals_from_ml).toBe("not_implemented");
  await expect(page.getByTestId("ml-limitation").first()).toBeVisible();
  await expect(page.locator("body")).not.toContainText(/contained|engellendi|blocked by/i);
  expect(violations, violations.join("\n")).toEqual([]);
});

test("model registry matches the API and the detail page shows real metrics or dashes", async ({ page }) => {
  await signIn(page, "analyst", "/ml");
  const models = ((await apiFetch(page, "/api/v1/ml/models")).body as { items: Model[] }).items;
  await tab(page, "models");
  if (models.length === 0) {
    await expect(page.getByTestId("models-empty")).toBeVisible();
    await page.goto("/ml/models/does-not-exist");
    await expect(page.getByTestId("model-state")).toHaveAttribute("data-state", "not_found");
    return;
  }
  await expect(page.getByTestId("model-row")).toHaveCount(models.length);
  for (const m of models) await expect(page.locator(`[data-testid=model-row][data-id="${m.id}"]`)).toHaveAttribute("data-status", m.status);
  await page.locator(`[data-testid=model-row][data-id="${models[0]!.id}"]`).getByTestId("model-open").click();
  await expect(page.getByTestId("model-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  await expect(page.getByTestId("model-metrics")).toBeVisible();
  await expect(page.getByTestId("metric-pr-auc-value")).toHaveText(/^(\d\.\d{4}|—)$/);
  await expect(page.getByTestId("model-blockers")).toBeVisible();
  await expect(page.getByTestId("model-events")).toBeVisible();
  // Analysts never get status controls.
  await expect(page.getByTestId("model-actions")).toHaveCount(0);
  await expect(page.getByTestId("action-activate")).toHaveCount(0);
  await expect(page.getByTestId("action-retire")).toHaveCount(0);
});

test("admins see the status form with the expected version of the model", async ({ page }) => {
  await signIn(page, "admin", "/ml");
  const models = ((await apiFetch(page, "/api/v1/ml/models")).body as { items: Model[] }).items;
  if (models.length === 0) return;
  await page.goto(`/ml/models/${models[0]!.id}`);
  await expect(page.getByTestId("model-actions")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("action-expected-version")).toHaveValue(String(models[0]!.version_lock));
  // A too-short reason is rejected client-side; nothing is sent, nothing changes.
  await page.getByTestId("action-reason").fill("ab");
  await page.getByTestId("action-activate").click();
  await expect(page.getByRole("alert").filter({ hasText: /3–500/ })).toBeVisible();
  const after = ((await apiFetch(page, "/api/v1/ml/models")).body as { items: Model[] }).items;
  expect(after.find((m) => m.id === models[0]!.id)!.status).toBe(models[0]!.status);
});

test("inferences list matches the API and rows open a detail page", async ({ page }) => {
  await signIn(page, "analyst", "/ml");
  await tab(page, "inferences");
  const api = (await apiFetch(page, "/api/v1/ml/inferences?limit=25")).body as { total: number; items: { id: string; outcome: string }[] };
  if (api.total === 0) {
    await expect(page.getByTestId("inferences-empty")).toBeVisible();
    return;
  }
  await expect(page.getByTestId("inference-row")).toHaveCount(api.items.length);
  await page.getByTestId("inference-row").first().getByTestId("inference-open").click();
  await expect(page.getByTestId("inference-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  await expect(page.getByTestId("inference-not-verdict")).toBeVisible();
});

for (const width of [390, 1440]) {
  test(`research evidence round trip at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await signIn(page, "analyst", "/ml");
    const response = await apiFetch(page, "/api/v1/ml/inferences?outcome=scored&origin=lab_simulation&limit=1");
    const row = (response.body as { items: { id: string; model_id: string; observation_id: string }[] }).items[0];
    test.skip(!row, "Requires the isolated real-model laboratory fixture.");
    if (!row) return;
    const detail = (await apiFetch(page, `/api/v1/ml/inferences/${row.id}`)).body as {
      model_version: string;
      explanation: { space: string; top: { feature: string; contribution: number }[] };
    };
    await page.goto(`/telemetry?event=${row.observation_id}`);
    const inference = page.locator(`[data-testid="event-research-link"][href="/ml/inferences/${row.id}"]`);
    await inference.click();
    await expect(page.getByTestId("inference-model-version")).toHaveText(detail.model_version);
    await expect(page.getByTestId("inference-source-link")).toHaveAttribute("href", `/telemetry?event=${row.observation_id}`);
    expect(detail.explanation.space).toBe("raw_margin");
    for (const item of detail.explanation.top) {
      await expect(page.locator(`[data-testid="shap-row"][data-feature="${item.feature}"]`).getByTestId("shap-contribution"))
        .toHaveText(`${item.contribution > 0 ? "+" : ""}${item.contribution.toFixed(4)}`);
    }
    expect(await overflow(page)).toBe(0);
    await page.getByTestId("inference-model-link").click();
    await expect(page.getByTestId("model-integrity")).toContainText(/SHA-256/);
    await page.getByTestId("model-inferences-link").click();
    await expect(page.getByTestId("filter-model")).toHaveValue(row.model_id);
    await expect(page.getByTestId("inference-row").first()).toBeVisible();
  });
}

test("host anomalies state that anomalous is not malicious; drift lists statuses", async ({ page }) => {
  await signIn(page, "analyst", "/ml");
  await tab(page, "anomalies");
  await expect(page.getByTestId("anomalies-note")).toBeVisible();
  const anomalies = (await apiFetch(page, "/api/v1/ml/anomalies?limit=25")).body as { total: number; items: unknown[] };
  if (anomalies.total === 0) await expect(page.getByTestId("anomalies-empty")).toBeVisible();
  else await expect(page.getByTestId("anomaly-row")).toHaveCount(anomalies.items.length);
  await tab(page, "drift");
  const drift = (await apiFetch(page, "/api/v1/ml/drift")).body as { items: unknown[]; overall: string };
  if (drift.items.length === 0) await expect(page.getByTestId("drift-empty")).toBeVisible();
  else await expect(page.getByTestId("drift-overall")).toHaveAttribute("data-value", drift.overall);
});

test("navigation offers machine learning in TR and EN; malformed ids are not found", async ({ page }) => {
  await signIn(page, "analyst", "/ml");
  await expect(page.getByTestId("nav-ml").first()).toHaveText(/Yapay zekâ/);
  await page.context().addCookies([{ name: "agnobet-locale", value: "en", url: new URL(page.url()).origin }]);
  await page.reload();
  await expect(page.getByTestId("nav-ml").first()).toHaveText(/Artificial intelligence/);
  await expect(page.getByTestId("ml-research-banner")).toContainText("Research/shadow only — ML never creates signals, incidents or blocks.");
  await page.goto("/ml/inferences/not-a-uuid");
  await expect(page.getByTestId("inference-state")).toHaveAttribute("data-state", "not_found");
  await page.goto("/ml/models/..%2Fetc");
  await expect(page.getByTestId("model-state")).toHaveAttribute("data-state", "not_found");
});

for (const vp of VIEWPORTS) {
  test(`no horizontal overflow at ${vp.width}px`, async ({ page }) => {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await signIn(page, "admin", "/ml");
    await expect(page.getByTestId("ml-summary")).toBeVisible({ timeout: 20_000 });
    for (const id of ["overview", "models", "inferences", "anomalies", "drift"]) {
      await tab(page, id);
      await page.waitForLoadState("networkidle");
      await expect(page.getByTestId("ml-panel")).not.toContainText(/Yükleniyor|Loading/); // measure loaded content
      expect(await overflow(page), id).toBeLessThanOrEqual(0);
    }
    const models = ((await apiFetch(page, "/api/v1/ml/models")).body as { items: Model[] }).items;
    if (models.length > 0) {
      await page.goto(`/ml/models/${models[0]!.id}`);
      await expect(page.getByTestId("model-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
      await page.waitForLoadState("networkidle");
      expect(await overflow(page), "model detail").toBeLessThanOrEqual(0);
    }
  });
}
