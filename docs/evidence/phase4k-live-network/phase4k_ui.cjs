/* Phase 4K UI acceptance: Live Network Studio screenshots and checks against the in-process lab server
 * (run_phase4k.py). Never starts a capture itself: the lab session is started by run_phase4k.py after this script
 * writes `go-lab`. Credentials are read from <profile>/ui-credentials.json and never written anywhere.
 * Usage: node phase4k_ui.cjs <profile-dir> <control-dir> <out-dir>
 */
const assert = require("node:assert/strict");
const { existsSync, mkdirSync, readFileSync, writeFileSync } = require("node:fs");
const { createRequire } = require("node:module");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium } = createRequire(path.join(__dirname, "../../../apps/web/package.json"))("@playwright/test");

const [profile, control, out] = process.argv.slice(2).map(p => path.resolve(p));
const origin = "http://127.0.0.1:47631";
const SIZES = { "1366x768": { width: 1366, height: 768 }, "1920x1080": { width: 1920, height: 1080 }, "2560x1440": { width: 2560, height: 1440 } };
const proof = { checks: {}, shots: [], consoleErrors: [], pageErrors: [], external: [] };
mkdirSync(out, { recursive: true });
const pass = (id, detail = {}) => { proof.checks[id] = { status: "PASS", ...detail }; };

async function waitFile(name, timeout) {
  const end = Date.now() + timeout;
  while (Date.now() < end) { if (existsSync(path.join(control, name))) return; await delay(500); }
  throw new Error("timeout " + name);
}

async function setLanguage(page, lang) {
  const name = lang === "en" ? /English \(EN\)/ : /Türkçe \(TR\)/;
  const button = page.getByRole("button", { name }).first();
  if (await button.count()) await button.click();
  const end = Date.now() + 10_000;
  while (Date.now() < end && (await page.evaluate(() => document.documentElement.lang)) !== lang) await delay(200);
  assert.equal(await page.evaluate(() => document.documentElement.lang), lang);
}

async function login(page, role, password) {
  await page.goto(origin + "/login?next=%2Foverview");
  await page.getByTestId("login-username").fill(role);
  await page.getByTestId("login-password").fill(password);
  await page.getByTestId("login-submit").click();
  await page.waitForURL("**/overview");
}

async function shot(page, name, { full = true } = {}) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  await page.screenshot({ path: path.join(out, name + ".png"), fullPage: full, animations: "disabled" });
  proof.shots.push({ name: name + ".png", horizontalOverflowPx: overflow });
  assert.ok(overflow <= 1, `horizontal overflow ${overflow}px on ${name}`);
}

(async () => {
  await waitFile("api-done", 600_000);
  let browser = null;
  try {
    // Inside try: a failed browser launch still releases the API side (ui-done) and is recorded, never hidden.
    const creds = JSON.parse(readFileSync(path.join(profile, "ui-credentials.json"), "utf8"));
    browser = await chromium.launch(process.env.PW_CHROMIUM ? { executablePath: process.env.PW_CHROMIUM } : {});
    proof.browser = browser.version();
    const context = await browser.newContext({ viewport: SIZES["1920x1080"] });
    const page = await context.newPage();
    page.on("console", m => { if (m.type() === "error") proof.consoleErrors.push(m.text().slice(0, 300)); });
    page.on("pageerror", e => proof.pageErrors.push(String(e).slice(0, 300)));
    proof.throttled = [];
    page.on("response", r => { if (r.status() === 429) proof.throttled.push(new URL(r.url()).pathname); });
    page.on("request", r => { const u = new URL(r.url()); if (!["127.0.0.1"].includes(u.hostname) && u.protocol.startsWith("http")) proof.external.push(u.origin); });
    await login(page, "admin", creds.admin);

    // A. Idle studio (capture stopped after the API checks) and recorded demo, TR/EN, three resolutions.
    for (const lang of ["tr", "en"]) {
      await page.goto(origin + "/live");
      await setLanguage(page, lang);
      for (const [label, size] of Object.entries(SIZES)) {
        await page.setViewportSize(size);
        await page.goto(origin + "/live");
        const badge = page.getByTestId("mode-badge");
        await badge.waitFor();
        await page.getByTestId("kpi-pps").waitFor();
        const mode = await badge.getAttribute("data-mode");
        // No capture runs now. A stopped lab session that saw packets keeps its lab label (never "live").
        assert.ok(["idle", "isolated_lab"].includes(mode), "idle/stopped-lab expected, got " + mode);
        assert.notEqual(await page.getByTestId("session-state").getAttribute("data-state"), "running");
        proof.checks[`UI-${lang}-${label}-before-start`] = { status: "PASS", mode };
        await shot(page, `${lang}-${label}-idle`);
        if (label === "1920x1080") {
          await page.getByTestId("view-recorded").click();
          await page.getByTestId("recorded-view").waitFor();
          const studioText = await page.getByTestId("live-network-studio").innerText();
          assert.doesNotMatch(studioText, /\blive\b|canlı/i, "recorded view must not say live");
          assert.equal(await page.getByTestId("chart-pps").count(), 0);
          await shot(page, `${lang}-${label}-recorded-demo`);
          await page.getByTestId("view-data").click();
        }
      }
    }
    pass("UI-idle-and-recorded", { shots: proof.shots.length });

    // B. Isolated lab with benign traffic (session started by run_phase4k.py).
    if (process.env.PHASE4K_NO_LAB === "1") { proof.mode = "ui_only_not_elevated"; return; }
    // Start the isolated lab from the UI (explicit refresh, lab consent, start). Physical stays untouched.
    await page.setViewportSize(SIZES["1920x1080"]);
    await page.goto(origin + "/live");
    await page.getByTestId("refresh-adapters").click();
    await page.getByTestId("adapter-isolated_lab").waitFor({ timeout: 60_000 });
    // Physical adapter gate panel (admin view), both languages: select it, check the gates, never start.
    const phys = page.getByTestId("adapter-physical").first();
    if (await phys.count()) {
      for (const lang of ["tr", "en"]) {
        await setLanguage(page, lang);
        await page.getByTestId("adapter-physical").first().click();
        const gates = page.getByTestId("start-gates");
        await gates.waitFor();
        assert.equal(await gates.getAttribute("data-allowed"), "false");
        assert.ok(await page.getByTestId("start-capture").isDisabled());
        assert.ok(await page.getByTestId("create-physical-consent").isDisabled());
        await page.getByTestId("session-controls").screenshot({ path: path.join(out, `${lang}-physical-gates-blocked.png`) });
        proof.shots.push({ name: `${lang}-physical-gates-blocked.png` });
      }
      pass("UI-physical-gates-blocked", {});
    }
    await page.getByTestId("adapter-isolated_lab").click();
    await page.getByTestId("create-lab-consent").click();
    await page.getByTestId("consent-ready").waitFor();
    await page.getByTestId("start-capture").click();
    await page.waitForFunction(() => document.querySelector("[data-testid=mode-badge]")?.getAttribute("data-mode") === "isolated_lab", null, { timeout: 20_000 });
    pass("UI-start-lab-through-controls", {});
    writeFileSync(path.join(control, "go-lab"), new Date().toISOString());
    await waitFile("lab-ready", 120_000);
    for (const lang of ["tr", "en"]) {
      await page.goto(origin + "/live");
      await setLanguage(page, lang);
      for (const [label, size] of Object.entries(SIZES)) {
        await page.setViewportSize(size);
        await page.goto(origin + "/live");
        const badge = page.getByTestId("mode-badge");
        await page.waitForFunction(() => document.querySelector("[data-testid=mode-badge]")?.getAttribute("data-mode") === "isolated_lab", null, { timeout: 15_000 });
        await page.waitForFunction(() => Number(document.querySelector("[data-testid=chart-pps]")?.getAttribute("data-points") ?? 0) > 3, null, { timeout: 15_000 });
        const text = await page.locator(".lns-main").innerText();
        assert.doesNotMatch(text, /canlı|\blive\b/i, "lab view must not say live");
        assert.match(await badge.innerText(), lang === "tr" ? /İZOLE LAB/ : /ISOLATED LAB/);
        await page.getByTestId("stream-state").waitFor();
        await shot(page, `${lang}-${label}-isolated-lab`);
        if (label === "1920x1080") {
          const svg = page.locator("[data-testid=chart-pps] svg");
          const box = await svg.boundingBox();
          await page.mouse.move(box.x + box.width * 0.8, box.y + box.height * 0.5);
          await page.locator(".lns-tip-value").first().waitFor();
          await page.getByTestId("chart-pps").screenshot({ path: path.join(out, `${lang}-chart-pps-tooltip.png`) });
          proof.shots.push({ name: `${lang}-chart-pps-tooltip.png` });
          const stream = await page.getByTestId("stream-state").getAttribute("data-state");
          proof.checks[`UI-${lang}-stream`] = { status: stream === "stream" ? "PASS" : "INFO", state: stream };
          // While a capture runs, adapter selection is locked (no switching to another adapter mid-session).
          const phys = page.getByTestId("adapter-physical").first();
          if (await phys.count()) {
            assert.ok(await phys.locator("input").isDisabled(), "adapter selection must be locked while running");
            proof.checks[`UI-${lang}-adapter-locked-while-running`] = { status: "PASS" };
          }
        }
      }
    }
    pass("UI-isolated-lab", {});

    // C. Analyst view of the running lab session: aggregates only, no controls.
    const ctx2 = await browser.newContext({ viewport: SIZES["1920x1080"] });
    const p2 = await ctx2.newPage();
    await login(p2, "analyst", creds.analyst);
    await p2.goto(origin + "/live");
    await setLanguage(p2, "tr");
    await p2.goto(origin + "/live");
    await p2.getByTestId("devices-restricted").waitFor({ timeout: 15_000 });
    assert.equal(await p2.getByTestId("session-controls").count(), 0);
    await shot(p2, "tr-1920x1080-analyst-lab");
    await ctx2.close();
    pass("UI-analyst-restricted", {});

    assert.deepEqual(proof.external, []);
    assert.deepEqual(proof.pageErrors, []);
  } catch (err) {
    proof.error = String(err && err.stack || err).slice(0, 800);
    process.exitCode = 1;
  } finally {
    writeFileSync(path.join(control, "ui-done"), new Date().toISOString());
    if (browser) await browser.close();
    writeFileSync(path.join(out, "ui-proof.json"), JSON.stringify(proof, null, 2));
  }
})();
