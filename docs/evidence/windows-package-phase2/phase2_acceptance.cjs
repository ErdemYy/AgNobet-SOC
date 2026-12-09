/* Phase 2 supplementary acceptance on a clean-extracted Windows package.
 * Read-only towards the network: no capture is started, no scan, no flood. Only the bundled offline
 * PortScan PCAP is replayed through the IDS pipeline (source offline_replay).
 * Usage: node phase2_acceptance.cjs <install-dir> <log-dir>
 */
const assert = require("node:assert/strict");
const { spawn, execFileSync } = require("node:child_process");
const { mkdirSync, writeFileSync, readFileSync, existsSync } = require("node:fs");
const { createRequire } = require("node:module");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium } = createRequire(path.join(__dirname, "../../../apps/web/package.json"))("@playwright/test");

const install = path.resolve(process.argv[2]);
const log = path.resolve(process.argv[3]);
const origin = "http://127.0.0.1:47631";
const api = origin + "/api/v1";
const PS = "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe";
const proof = { checks: {}, memory: {}, routes: [], consoleErrors: [], pageErrors: [], apiErrors: [], external: [] };
const children = [];
const launcherErrors = [];  // stderr only: stdout carries the one-time passwords
mkdirSync(log, { recursive: true });
const pass = (id, detail) => { proof.checks[id] = detail === undefined ? "PASS" : { status: "PASS", ...detail }; };

async function until(check, message, timeout = 20_000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const value = await check();
    if (value) return value;
    await delay(200);
  }
  throw new Error("Timed out: " + message);
}

function memory() {
  const script = "$os=Get-CimInstance Win32_OperatingSystem; $rows=Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.ToLower().StartsWith('" +
    install.toLowerCase().replace(/'/g, "''") + "') } | ForEach-Object { $p=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue; if($p){ @{id=$_.ProcessId;name=$_.Name;ws=$p.WorkingSet64;priv=$p.PrivateMemorySize64} } };" +
    " @{freeRamMiB=[int]($os.FreePhysicalMemory/1024);freeCommitMiB=[int]($os.FreeVirtualMemory/1024);processes=@($rows)} | ConvertTo-Json -Depth 4 -Compress";
  const data = JSON.parse(execFileSync(PS, ["-NoProfile", "-NonInteractive", "-Command", script], { encoding: "utf8", windowsHide: true }));
  const procs = (Array.isArray(data.processes) ? data.processes : [data.processes]).filter(Boolean);
  const mib = (n) => Math.round(n / 1048576);
  return {
    freeRamMiB: data.freeRamMiB, freeCommitMiB: data.freeCommitMiB,
    processes: procs.map(p => ({ name: p.name, workingSetMiB: mib(p.ws), privateMiB: mib(p.priv) })),
    totalWorkingSetMiB: mib(procs.reduce((s, p) => s + p.ws, 0)),
    totalPrivateMiB: mib(procs.reduce((s, p) => s + p.priv, 0)),
  };
}

async function launch(profile) {
  const started = Date.now();
  const child = spawn(PS, ["-NoProfile", "-NonInteractive", "-Command",
    "& .\\Agnobet-Professional-SOC.cmd --no-browser --profile " + profile + "; exit $LASTEXITCODE"], { cwd: install, windowsHide: true });
  children.push(child);
  let output = "", errors = "";
  launcherErrors.push(() => errors);
  child.stdout.on("data", t => { output += t; });
  child.stderr.on("data", t => { errors += t; });
  const creds = await until(() => {
    if (child.exitCode !== null) throw new Error("Launcher exit " + child.exitCode + " " + errors.slice(-1500));
    const admin = output.match(/^admin: ([\w-]+)\s*$/m)?.[1];
    const analyst = output.match(/^analyst: ([\w-]+)\s*$/m)?.[1];
    return admin && analyst && { admin, analyst };
  }, "launcher readiness", 40_000);
  return { ...creds, child, startupMs: Date.now() - started, stderr: () => errors };
}

const json = async (res) => {
  const r = await res;
  if (!r.ok()) throw new Error(r.status() + " " + r.url() + " " + (await r.text()).slice(0, 200));
  return r.json();
};

async function login(page, role, password) {
  await page.goto(origin + "/login?next=%2Foverview");
  await page.getByTestId("login-username").fill(role);
  await page.getByTestId("login-password").fill(password);
  await page.getByTestId("login-submit").click();
  await page.waitForURL("**/overview");
  await page.getByTestId("soc-overview").waitFor();
  return (await json(page.request.get(api + "/auth/session"))).csrf_token;
}

const post = (page, url, csrf, data = {}) => page.request.post(url, { data, headers: { Origin: origin, "X-CSRF-Token": csrf } });

async function shutdown(page, csrf, launcher) {
  assert.equal((await post(page, api + "/windows/shutdown", csrf)).status(), 204);
  await until(() => launcher.child.exitCode !== null, "shutdown", 30_000);
  return launcher.child.exitCode;
}

async function setLanguage(page, lang) {
  const name = lang === "en" ? /English \(EN\)/ : /Türkçe \(TR\)/;
  const button = page.getByRole("button", { name }).first();
  if (await button.count()) await button.click();
  await until(async () => (await page.evaluate(() => document.documentElement.lang)) === lang, "lang " + lang, 10_000);
}

// Corrupt persisted state on the same test profile. Uses an API-only request context (no browser), so
// the launcher's RAM gate is evaluated without a headless Chrome running alongside.
async function corruptProbe(profile) {
  const { request } = require(require.resolve("@playwright/test", { paths: [path.join(__dirname, "../../../apps/web")] }));
  const statePath = path.join(install, profile, "soc-state.json");
  proof.corrupt = { stateExistedBefore: existsSync(statePath) };
  writeFileSync(statePath, "{ this is not json");
  proof.memory.beforeCorruptRestart = memory();
  const restarted = await launch(profile);
  const page = { request: await request.newContext() };
  try {
    const notReady = await page.request.get(origin + "/health/ready");
    proof.corrupt.readinessStatus = notReady.status();
    proof.corrupt.readinessBody = (await notReady.json()).status;
    assert.equal(notReady.status(), 503);
    const login = await page.request.post(api + "/auth/login", { data: { username: "admin", password: restarted.admin }, headers: { Origin: origin } });
    assert.equal(login.status(), 200);
    const csrf = (await login.json()).csrf_token;
    const tel = await json(page.request.get(api + "/telemetry/summary"));
    proof.corrupt.offlineEvidenceStillServed = tel.total_events;
    const inc = (await json(page.request.get(api + "/incidents?limit=1&offset=0"))).items[0];
    const note = await post(page, api + "/incidents/" + inc.id + "/notes", csrf, { client_request_id: "phase2-corrupt-probe", body: "Phase 2 corrupt-state probe." });
    proof.corrupt.mutationStatus = note.status();
    const content = readFileSync(statePath, "utf8");
    proof.corrupt.corruptFileOverwritten = !content.startsWith("{ this is not json");
    const preserved = require("node:fs").readdirSync(path.join(install, profile)).filter(n => n.startsWith("soc-state.corrupt-"));
    proof.corrupt.corruptCopiesPreserved = preserved.length;
    assert.equal(await shutdown(page, csrf, restarted), 0);
    pass("RUNTIME-corrupt-state-detected", proof.corrupt);
  } finally {
    await page.request.dispose();
  }
}

async function run() {
  const only = process.argv.find(v => v.startsWith("--corrupt-only="));
  if (only) { await corruptProbe(only.split("=")[1]); return; }
  const profile = "qa2-" + Date.now();
  const before = memory();
  proof.memory.beforeLaunch = before;
  const launcher = await launch(profile);
  proof.memory.startup = { startupMs: launcher.startupMs, ...memory() };
  pass("RUNTIME-startup", { startupMs: launcher.startupMs });

  const browser = await chromium.launch({ channel: "chrome", headless: true,
    args: ["--disable-background-networking", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
  try {
    const context = await browser.newContext({ viewport: { width: 1366, height: 768 } });
    await context.route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.origin === origin) return route.continue();
      proof.external.push(url.origin);
      return route.abort();
    });
    const page = await context.newPage();
    let currentRoute = "";
    page.on("pageerror", e => proof.pageErrors.push({ route: currentRoute, message: e.message }));
    page.on("console", m => { if (m.type() === "error") proof.consoleErrors.push({ route: currentRoute, text: m.text().slice(0, 300) }); });
    page.on("response", r => {
      if (r.url().startsWith(api) && r.status() >= 400) proof.apiErrors.push({ route: currentRoute, status: r.status(), path: new URL(r.url()).pathname });
    });

    // Unauthenticated surface and Windows health
    assert.equal((await page.request.get(api + "/auth/session")).status(), 401);
    assert.equal((await page.request.get(api + "/telemetry/summary")).status(), 401);
    const ready = await page.request.get(origin + "/health/ready");
    const readyBody = await ready.json();
    assert.equal(ready.status(), 200);
    assert.equal(readyBody.status, "ready");
    proof.readiness = readyBody;
    pass("RUNTIME-health-ready", { mode: readyBody.mode });
    pass("AUTH-unauthenticated-401");

    // Login / logout / session
    let csrf = await login(page, "admin", launcher.admin);
    await page.getByTestId("logout").first().click();
    await page.waitForURL(/\/(login|$)/, { timeout: 15_000 });
    assert.equal((await page.request.get(api + "/auth/session")).status(), 401);
    pass("AUTH-logout-invalidates-session");
    const wrong = await page.request.post(api + "/auth/login", { data: { username: "admin", password: "wrong-password-xyz" }, headers: { Origin: origin } });
    assert.ok([401, 403].includes(wrong.status()));
    pass("AUTH-wrong-password-rejected", { status: wrong.status() });
    csrf = await login(page, "admin", launcher.admin);
    pass("AUTH-login-admin");

    // Idle memory after the first UI load
    await delay(20_000);
    proof.memory.idle = memory();

    // Live IDS gates and source separation
    const ids = await json(page.request.get(api + "/windows/ids"));
    const liveAlertOn = ids.detectors.filter(d => d.liveAlert).map(d => d.id);
    assert.deepEqual(liveAlertOn, ["portscan_behavior"]);
    const gates = Object.fromEntries(ids.detectors.map(d => [d.id, d.gate]));
    assert.equal(gates.ddos_relative_window, "shadow_ready");
    assert.equal(gates.ctu13_botnet_model, "blocked");
    assert.equal(ids.engines.suricata, "blocked");
    assert.equal(ids.engines.zeek, "blocked");
    assert.equal(ids.liveCapture.state, "idle");
    proof.idsGates = gates;
    pass("IDS-gates", { liveAlert: liveAlertOn });

    const incidentsBefore = await json(page.request.get(api + "/incidents?limit=100&offset=0"));
    // Offline replay of the bundled PortScan PCAP (no network traffic)
    proof.memory.beforeIdsReplay = memory();
    const replay = await json(post(page, api + "/windows/ids/replay", csrf, { case: "portscan" }));
    proof.memory.afterIdsReplay = memory();
    assert.equal(replay.source, "offline_replay");
    assert.equal(replay.liveCounted, false);
    const after = await json(page.request.get(api + "/windows/ids"));
    assert.equal(after.engine.alerts.live.total, 0);
    assert.equal(after.engine.alerts.lab_live.total, 0);
    const liveAlerts = await json(page.request.get(api + "/windows/ids/alerts?source=live&limit=100"));
    const replayAlerts = await json(page.request.get(api + "/windows/ids/alerts?source=offline_replay&limit=100"));
    const items = (x) => Array.isArray(x) ? x : x.items;
    assert.equal(items(liveAlerts).length, 0);
    assert.ok(items(replayAlerts).every(a => a.source === "offline_replay"));
    const incidentsAfter = await json(page.request.get(api + "/incidents?limit=100&offset=0"));
    assert.equal(incidentsAfter.items.filter(i => i.origin === "live").length, 0);
    proof.idsReplay = { case: replay.case, signals: replay.signals, decisions: replay.decisions,
      alerts: replay.alertIds.length, incidents: replay.incidentIds.length, elapsedMs: replay.elapsedMs,
      liveAlertsAfter: 0, labLiveAlertsAfter: 0, offlineReplayAlertsAfter: items(replayAlerts).length,
      incidentsBefore: incidentsBefore.total, incidentsAfter: incidentsAfter.total };
    pass("IDS-offline-replay-not-live", proof.idsReplay);

    // ML surfaces fixed in Phase 1
    assert.deepEqual(await json(page.request.get(api + "/ml/drift")), { items: [], overall: "insufficient_data" });
    const mlHealth = await json(page.request.get(api + "/ml/health"));
    assert.equal(mlHealth.operational_inference, "disabled");
    assert.ok(mlHealth.limitations.tr.some(l => l.includes("CTU-13") && l.includes("engelli")));
    pass("ML-drift-and-ctu13-labels");

    // Model Lab memory during a cold worker inference (only if the RAM gate allows it)
    const lab = memory();
    proof.memory.beforeModelLab = lab;
    if (lab.freeRamMiB >= 2048 + 256 && lab.freeCommitMiB >= 1024 + 256) {
      const sampler = [];
      const timer = setInterval(() => { try { sampler.push(memory()); } catch {} }, 700);
      const outcome = await json(post(page, api + "/windows/models/infer", csrf,
        { model: "flow-bro-2026.11.1", schema: "agnobet-flow-v1", sample: "http_exchange" }));
      clearInterval(timer);
      sampler.push(memory());
      assert.equal(outcome.validation.passed, true);
      const peak = sampler.reduce((a, b) => (b.totalWorkingSetMiB > a.totalWorkingSetMiB ? b : a));
      proof.memory.modelLabPeak = peak;
      pass("MODEL-LAB-inference-memory", { peakTotalWorkingSetMiB: peak.totalWorkingSetMiB, workerMs: outcome.workerMs });
    } else {
      proof.checks["MODEL-LAB-inference-memory"] = { status: "BLOCKED", reason: "RAM gate", lab };
    }

    // Browser: every SOC screen in TR and EN, desktop and mobile
    const firstIncident = (await json(page.request.get(api + "/incidents?limit=1&offset=0"))).items[0].id;
    const routes = ["/overview", "/live", "/telemetry", "/detections", "/incidents", `/incidents/${firstIncident}`,
      "/sensors", "/admin/users", "/admin/audit", "/orbital", "/model-lab", "/ml", "/intelligence"];
    for (const lang of ["tr", "en"]) {
      await page.goto(origin + "/overview");
      await setLanguage(page, lang);
      for (const [vp, size] of [["desktop", { width: 1366, height: 768 }], ["mobile", { width: 375, height: 812 }]]) {
        await page.setViewportSize(size);
        for (const route of routes) {
          currentRoute = `${lang}:${vp}:${route}`;
          await page.goto(origin + route);
          await page.getByRole("heading", { level: 1 }).first().waitFor({ timeout: 20_000 });
          await page.waitForLoadState("networkidle").catch(() => {});
          const info = await page.evaluate(() => ({
            lang: document.documentElement.lang,
            overflow: document.documentElement.scrollWidth - innerWidth,
            h1: document.querySelector("h1")?.textContent?.trim().slice(0, 80),
            errorStates: document.querySelectorAll('[data-state="error"]').length,
          }));
          const name = `${lang}-${vp}-${route.replace(/^\//, "").replace(/\//g, "_").replace(/[0-9a-f-]{36}/, "detail")}`;
          await page.screenshot({ path: path.join(log, name + ".png"), animations: "disabled" });
          proof.routes.push({ lang, vp, route: route.startsWith("/incidents/") ? "/incidents/[id]" : route, ...info, screenshot: name + ".png" });
          assert.equal(info.lang, lang, currentRoute);
          assert.ok(info.overflow <= 0, currentRoute + " overflow " + info.overflow);
        }
      }
    }
    pass("UI-routes-tr-en-desktop-mobile", { screens: proof.routes.length });

    // Live Network IDS source tabs and replay badge
    currentRoute = "tr:desktop:/live#ids";
    await page.setViewportSize({ width: 1366, height: 768 });
    await page.goto(origin + "/overview");
    await setLanguage(page, "tr");
    await page.goto(origin + "/live");
    await page.getByTestId("live-ids").waitFor();
    const tabs = page.getByTestId("live-ids").getByRole("tab");
    proof.liveIdsTabs = await tabs.allInnerTexts();
    assert.equal(proof.liveIdsTabs.length, 3);
    await tabs.nth(2).click();
    if (proof.idsReplay.offlineReplayAlertsAfter > 0) {
      await page.getByTestId("ids-alert").first().waitFor();
      const sources = await page.getByTestId("ids-alert").evaluateAll(n => n.map(e => e.dataset.source));
      assert.ok(sources.every(s => s === "offline_replay"));
      // The first badge names the source; the detector gate is a labelled detail field, not a badge.
      const card = page.getByTestId("ids-alert").first();
      proof.replayCard = {
        sourceBadge: (await card.getByTestId("ids-alert-source").textContent()).trim(),
        gateField: (await card.getByTestId("ids-alert-gate").textContent()).trim(),
        gateTag: await card.getByTestId("ids-alert-gate").evaluate(e => e.tagName),
        badgeRow: (await card.getByTestId("ids-alert-source").evaluate(e => e.parentElement.textContent)).trim(),
      };
      assert.equal(proof.replayCard.sourceBadge, "Offline replay · canlı sayılmaz");
      assert.equal(proof.replayCard.gateField, "Canlı aday");
      assert.equal(proof.replayCard.gateTag, "DD");
      assert.ok(!proof.replayCard.badgeRow.includes("Canlı aday"), proof.replayCard.badgeRow);
    }
    await page.getByTestId("live-ids").screenshot({ path: path.join(log, "tr-live-ids-offline-replay-tab.png") });
    await tabs.nth(0).click();
    await page.getByTestId("live-ids").screenshot({ path: path.join(log, "tr-live-ids-live-tab.png") });
    pass("UI-live-ids-source-tabs", { tabs: proof.liveIdsTabs });

    // Incident detail evidence chain
    currentRoute = "tr:desktop:/incidents/[id]#evidence";
    await page.goto(origin + "/incidents/" + firstIncident);
    await page.locator('[data-testid="incident-state"][data-state="ready"]').waitFor();
    const evidence = await json(page.request.get(api + "/incidents/" + firstIncident + "/evidence"));
    assert.ok(evidence.runs.length >= 1 && evidence.signals.length >= 1);
    await page.screenshot({ path: path.join(log, "tr-incident-detail-full.png"), fullPage: true });
    pass("UI-incident-evidence-chain", { runs: evidence.runs.length, signals: evidence.signals.length });

    // Graceful shutdown
    assert.equal(await shutdown(page, csrf, launcher), 0);
    pass("RUNTIME-shutdown-exit-0");

    proof.profile = profile;  // corrupt-state probe runs separately: --corrupt-only=<profile>
    assert.deepEqual(proof.pageErrors, []);
    assert.deepEqual(proof.external, []);
  } finally {
    await browser.close();
  }
  proof.memory.afterExit = memory();
}

run().catch(error => {
  proof.error = String(error && error.stack || error);
  console.error(proof.error);
  process.exitCode = 1;
}).finally(() => {
  proof.launcherStderr = launcherErrors.map(get => get().slice(-2000));
  writeFileSync(path.join(log, process.argv.some(v => v.startsWith("--corrupt-only=")) ? "phase2-corrupt.json" : "phase2-acceptance.json"), JSON.stringify(proof, null, 2));
  for (const child of children) if (child.exitCode === null) {
    try { execFileSync("C:/Windows/System32/taskkill.exe", ["/PID", String(child.pid), "/T", "/F"], { stdio: "ignore" }); }
    catch { child.kill(); }
  }
});
