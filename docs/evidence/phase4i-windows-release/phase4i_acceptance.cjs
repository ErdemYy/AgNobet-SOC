/* Phase 4I clean-extraction acceptance of a Windows release ZIP.
 * Runs the packaged launcher (Agnobet-Professional-SOC.cmd) from a clean extraction, with a NEW profile path.
 * Never: capture, scan, flood, PCAP upload, Suricata/Zeek analysis, WSL/Docker. Only read-only engine health is
 * queried, plus the Python offline replay of the bundled PortScan PCAP (source offline_replay). A process watcher
 * records any suricata/zeek/wsl/dumpcap/tshark/docker process that appears while the app runs.
 * One-time passwords are read from the launcher's stdout and never written anywhere.
 * Usage: node phase4i_acceptance.cjs <install-dir> <profile-dir (must not exist)> <log-dir>
 */
const assert = require("node:assert/strict");
const { spawn, execFileSync } = require("node:child_process");
const { mkdirSync, writeFileSync, existsSync } = require("node:fs");
const { createRequire } = require("node:module");
const os = require("node:os");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium } = createRequire(path.join(__dirname, "../../../apps/web/package.json"))("@playwright/test");

const install = path.resolve(process.argv[2]);
const profile = path.resolve(process.argv[3]);
const log = path.resolve(process.argv[4]);
const origin = "http://127.0.0.1:47631";
const api = origin + "/api/v1";
const PS = "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe";
const WATCHED = ["suricata", "zeek", "wsl", "wslhost", "wslservice", "dumpcap", "tshark", "docker", "com.docker.backend", "vmmem"];
const proof = { checks: {}, memory: {}, routes: [], consoleErrors: [], pageErrors: [], apiErrors: [], external: [],
  engineProcessesStarted: [], skipped: {} };
const children = [];
const launcherErrors = [];
mkdirSync(log, { recursive: true });
const pass = (id, detail) => { proof.checks[id] = detail === undefined ? "PASS" : { status: "PASS", ...detail }; };
const redact = (s) => String(s).split(os.homedir()).join("<home>");

async function until(check, message, timeout = 20_000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const value = await check();
    if (value) return value;
    await delay(200);
  }
  throw new Error("Timed out: " + message);
}

function ps(script) {
  return execFileSync(PS, ["-NoProfile", "-NonInteractive", "-Command", script], { encoding: "utf8", windowsHide: true });
}

function watchedProcesses() {
  const names = WATCHED.map(n => `'${n}'`).join(",");
  // Command lines are recorded so read-only interface discovery (tshark -D, dumpcap -i X -L) can be told apart
  // from a capture. Process names are compared with ToLowerInvariant (Turkish culture lowercases I to dotless ı).
  const out = ps(`@(Get-CimInstance Win32_Process | Where-Object { @(${names}) -contains [IO.Path]::GetFileNameWithoutExtension($_.Name).ToLowerInvariant() } | ForEach-Object { @{id=$_.ProcessId;name=$_.Name;args=([string]$_.CommandLine -replace '^"[^"]*"\\s*|^\\S+\\s*','')} }) | ConvertTo-Json -Compress`);
  const data = out.trim() ? JSON.parse(out) : [];
  return (Array.isArray(data) ? data : [data]).filter(Boolean);
}

function installProcesses() {
  const out = ps("@(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.ToLowerInvariant().StartsWith('" +
    install.toLowerCase().replace(/'/g, "''") + "') } | ForEach-Object { @{id=$_.ProcessId;name=$_.Name} }) | ConvertTo-Json -Compress");
  const data = out.trim() ? JSON.parse(out) : [];
  return (Array.isArray(data) ? data : [data]).filter(Boolean);
}

function listening() {
  return ps("@(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in 47631,47632 } | ForEach-Object { $_.LocalPort }) | ConvertTo-Json -Compress").trim();
}

function memory() {
  const script = "$os=Get-CimInstance Win32_OperatingSystem; $rows=Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.ToLowerInvariant().StartsWith('" +
    install.toLowerCase().replace(/'/g, "''") + "') } | ForEach-Object { $p=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue; if($p){ @{name=$_.Name;ws=$p.WorkingSet64} } };" +
    " @{freeRamMiB=[int]($os.FreePhysicalMemory/1024);freeCommitMiB=[int]($os.FreeVirtualMemory/1024);processes=@($rows)} | ConvertTo-Json -Depth 4 -Compress";
  const data = JSON.parse(ps(script));
  const procs = (Array.isArray(data.processes) ? data.processes : [data.processes]).filter(Boolean);
  const mib = (n) => Math.round(n / 1048576);
  return { freeRamMiB: data.freeRamMiB, freeCommitMiB: data.freeCommitMiB,
    processes: procs.map(p => ({ name: p.name, workingSetMiB: mib(p.ws) })),
    totalWorkingSetMiB: mib(procs.reduce((s, p) => s + p.ws, 0)) };
}

async function launch() {
  const started = Date.now();
  const child = spawn(PS, ["-NoProfile", "-NonInteractive", "-Command",
    "& .\\Agnobet-Professional-SOC.cmd --no-browser --profile '" + profile.replace(/'/g, "''") + "'; exit $LASTEXITCODE"],
    { cwd: install, windowsHide: true });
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
  }, "launcher readiness", 60_000);
  return { ...creds, child, startupMs: Date.now() - started };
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

async function setLanguage(page, lang) {
  const name = lang === "en" ? /English \(EN\)/ : /Türkçe \(TR\)/;
  const button = page.getByRole("button", { name }).first();
  if (await button.count()) await button.click();
  await until(async () => (await page.evaluate(() => document.documentElement.lang)) === lang, "lang " + lang, 10_000);
}

function packagedPython(code) {
  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !["PYTHONPATH", "PYTHONHOME"].includes(k)));
  return JSON.parse(execFileSync(path.join(install, "app", "python", "python.exe"), ["-I", "-B", "-c", code, path.join(install, "app"), profile],
    { encoding: "utf8", windowsHide: true, env }));
}

async function run() {
  assert.ok(!existsSync(profile), "profile must be new");
  const baselineWatched = new Set(watchedProcesses().map(p => p.id));
  proof.watchBaseline = watchedProcesses().map(p => p.name);
  let watching = true;
  const watcher = (async () => {
    while (watching) {
      try {
        for (const p of watchedProcesses()) {
          if (!baselineWatched.has(p.id) && !proof.engineProcessesStarted.some(q => q.id === p.id)) proof.engineProcessesStarted.push(p);
        }
      } catch {}
      await delay(1000);
    }
  })();

  proof.memory.beforeLaunch = memory();
  const launcher = await launch();
  proof.memory.startup = { startupMs: launcher.startupMs, ...memory() };
  pass("RUNTIME-launcher-cmd-startup", { startupMs: launcher.startupMs });

  // New profile: created by the product with the protected AgNobet DACL (secure_profile, Phase 4G-R).
  proof.profileSecurity = packagedPython(
    "import sys,json,os; sys.path.insert(0,sys.argv[1]); import secure_profile as s; from pathlib import Path; " +
    "a=s.assess(Path(sys.argv[2])); print(json.dumps({'policy':a.get('policy'),'state':a.get('state')," +
    "'problems':a.get('problems'),'trustees':a.get('trustees')}, default=str))");
  assert.equal(proof.profileSecurity.state, "secure");
  assert.deepEqual(proof.profileSecurity.problems, []);
  pass("PROFILE-new-secure-acl", proof.profileSecurity);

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

    // Readiness: ready, Npcap preflight up, no security warning on a new secure profile.
    const ready = await page.request.get(origin + "/health/ready");
    const readyBody = await ready.json();
    proof.readiness = readyBody;
    assert.equal(ready.status(), 200);
    assert.equal(readyBody.status, "ready");
    assert.equal(readyBody.checks.npcap.status, "up");
    assert.equal(readyBody.warnings, undefined);
    pass("RUNTIME-health-ready-no-warnings", { mode: readyBody.mode, npcap: readyBody.checks.npcap.status });

    // Unauthenticated surface
    assert.equal((await page.request.get(api + "/auth/session")).status(), 401);
    assert.equal((await page.request.get(api + "/telemetry/summary")).status(), 401);
    assert.equal((await page.request.get(api + "/demo/catalog")).status(), 401);
    pass("AUTH-unauthenticated-401");

    let csrf = await login(page, "admin", launcher.admin);
    await page.getByTestId("logout").first().click();
    await page.waitForURL(/\/(login|$)/, { timeout: 15_000 });
    assert.equal((await page.request.get(api + "/auth/session")).status(), 401);
    const wrong = await page.request.post(api + "/auth/login", { data: { username: "admin", password: "wrong-password-xyz" }, headers: { Origin: origin } });
    assert.ok([401, 403].includes(wrong.status()));
    csrf = await login(page, "admin", launcher.admin);
    pass("AUTH-login-logout-wrong-password", { wrongStatus: wrong.status() });

    await delay(10_000);
    proof.memory.idle = memory();

    // Detector gates and lab switches as served by the packaged API.
    const ids = await json(page.request.get(api + "/windows/ids"));
    const liveAlertOn = ids.detectors.filter(d => d.liveAlert).map(d => d.id);
    assert.deepEqual(liveAlertOn, ["portscan_behavior"]);
    proof.idsGates = Object.fromEntries(ids.detectors.map(d => [d.id, d.gate]));
    for (const [id, gate] of Object.entries(proof.idsGates)) {
      if (/ddos|botnet|ctu13|dos_/.test(id)) assert.notEqual(gate, "live_candidate", id);
    }
    proof.liveCapture = ids.liveCapture;
    pass("IDS-gates-only-portscan-live", { liveAlert: liveAlertOn });

    const engines = await json(page.request.get(api + "/windows/ids/engines"));
    proof.engineHealth = Object.fromEntries(Object.entries(engines.engines).map(([n, e]) => [n, { state: e.state, reason: e.reason, live: e.live,
      binaryVerified: e.binary_verified, profileVerified: e.profile_verified }]));
    assert.equal(engines.auto_start, false);
    assert.equal(engines.engines.suricata.live, "blocked");
    assert.equal(engines.engines.zeek.live, "blocked");
    pass("IDS-engine-health-read-only", proof.engineHealth);

    const spool = await json(page.request.get(api + "/windows/ids/spool/health"));
    proof.spool = { armed: spool.armed, engineSwitch: spool.publish?.engineSwitch, socSwitch: spool.publish?.socSwitch,
      decisionAllowed: spool.publish?.decision?.allowed, reasons: spool.publish?.decision?.reasons, npcap: spool.npcap?.state };
    assert.equal(spool.publish.engineSwitch, false);
    assert.equal(spool.publish.socSwitch, false);
    assert.notEqual(spool.publish.decision.allowed, true);
    pass("LAB-switches-off-by-default", proof.spool);

    // Demo Studio: catalogue, health and hash-pinned recorded results (no analysis started).
    const catalog = await json(page.request.get(api + "/demo/catalog"));
    proof.demo = { recordings: catalog.recordings.map(r => ({ id: r.id, available: r.available, state: r.state })),
      internetRequired: catalog.internetRequired, physicalLive: catalog.scenarios ? undefined : undefined };
    const health = await json(page.request.get(api + "/demo/health"));
    proof.demo.health = health.checks.map(c => ({ id: c.id, ok: c.ok, detail: typeof c.detail === "object" ? JSON.stringify(c.detail) : c.detail }));
    proof.demo.liveLab = { startEnabled: health.liveLab.startEnabled, physicalLive: health.liveLab.physicalLive,
      failing: health.liveLab.conditions.filter(c => !c.ok).map(c => c.id) };
    assert.equal(health.liveLab.startEnabled, false);
    assert.equal(health.liveLab.physicalLive, "refused");
    assert.equal(catalog.internetRequired, false);
    const recorded = await page.request.get(api + "/demo/recorded");
    proof.demo.recordedStatus = recorded.status();
    assert.equal(recorded.status(), 200);
    assert.equal(health.checks.find(c => c.id === "recorded_results").detail, "verified");
    pass("DEMO-recorded-results-hash-verified", { recordings: proof.demo.recordings.length });
    proof.skipped["DEMO-analyze-recording"] = "Not run: starts the real Suricata/Zeek engines (forbidden in Phase 4I).";
    proof.skipped["DEMO-pcap-upload"] = "Not run: no new PCAP input in Phase 4I.";

    // Python offline replay of the bundled PortScan PCAP: no network, no Suricata/Zeek.
    const replay = await json(post(page, api + "/windows/ids/replay", csrf, { case: "portscan" }));
    assert.equal(replay.source, "offline_replay");
    assert.equal(replay.liveCounted, false);
    const after = await json(page.request.get(api + "/windows/ids"));
    assert.equal(after.engine.alerts.live.total, 0);
    assert.equal(after.engine.alerts.lab_live.total, 0);
    proof.idsReplay = { case: replay.case, signals: replay.signals, alerts: replay.alertIds.length,
      incidents: replay.incidentIds.length, elapsedMs: replay.elapsedMs, liveAlertsAfter: 0, labLiveAlertsAfter: 0 };
    pass("IDS-offline-replay-not-live", proof.idsReplay);

    // Browser: SOC + Demo Studio + landing in TR and EN, desktop and mobile.
    const firstIncident = (await json(page.request.get(api + "/incidents?limit=1&offset=0"))).items[0].id;
    const routes = ["/overview", "/live", "/telemetry", "/detections", "/incidents", `/incidents/${firstIncident}`,
      "/sensors", "/admin/users", "/admin/audit", "/orbital", "/model-lab", "/ml", "/intelligence", "/demo"];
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

    // Demo Studio page and readiness panel (landing) in both languages.
    await page.setViewportSize({ width: 1366, height: 768 });
    for (const lang of ["tr", "en"]) {
      currentRoute = `${lang}:desktop:/demo#studio`;
      await page.goto(origin + "/overview");
      await setLanguage(page, lang);
      await page.goto(origin + "/demo");
      await page.getByTestId("demo-studio").waitFor();
      await page.waitForLoadState("networkidle").catch(() => {});
      await page.screenshot({ path: path.join(log, `${lang}-demo-studio-library.png`), fullPage: true });
      await page.getByTestId("demo-tab-soc").click();
      await page.waitForLoadState("networkidle").catch(() => {});
      proof["demoRecordedIncidents_" + lang] = await page.getByTestId("recorded-incident-title").count();
      await page.screenshot({ path: path.join(log, `${lang}-demo-studio-soc-recorded.png`), fullPage: true });
      await page.getByTestId("demo-tab-health").click();
      await page.getByTestId("demo-health").waitFor();
      proof["demoHealthRows_" + lang] = await page.getByTestId("demo-health").locator("[data-ok]")
        .evaluateAll(n => n.map(e => [e.dataset.testid, e.dataset.ok]));
      await page.screenshot({ path: path.join(log, `${lang}-demo-studio-health.png`), fullPage: true });
      currentRoute = `${lang}:desktop:/#status`;
      await page.goto(origin + "/");
      await page.getByTestId("status-panel").waitFor({ timeout: 20_000 });
      await page.waitForLoadState("networkidle").catch(() => {});
      proof["statusWarnings_" + lang] = await page.getByTestId("status-warnings").count();
      proof["statusPill_" + lang] = (await page.getByTestId("status-pill").first().innerText()).trim();
      await page.getByTestId("status-panel").screenshot({ path: path.join(log, `${lang}-readiness-panel.png`) });
      assert.equal(proof["statusWarnings_" + lang], 0, "unexpected security warning on readiness panel");
    }
    pass("UI-demo-studio-and-readiness-tr-en", { warnings: 0 });

    // Graceful shutdown from the UI's API, then nothing of the install may remain.
    assert.equal((await post(page, api + "/windows/shutdown", csrf)).status(), 204);
    await until(() => launcher.child.exitCode !== null, "shutdown", 30_000);
    proof.launcherExitCode = launcher.child.exitCode;
    assert.equal(launcher.child.exitCode, 0);
  } finally {
    await browser.close();
  }
  await delay(2000);
  proof.afterExit = { installProcesses: installProcesses(), listening: listening() };
  assert.deepEqual(proof.afterExit.installProcesses, []);
  assert.ok(["", "[]", "null"].includes(proof.afterExit.listening), "ports still listening: " + proof.afterExit.listening);
  pass("RUNTIME-shutdown-clean", { exitCode: proof.launcherExitCode });
  proof.memory.afterExit = memory();
  watching = false;
  await watcher;
  // The launcher refreshes the adapter list once at startup (launch.py: capture.refresh -> tshark -D and
  // dumpcap -i <device> -L). That lists interfaces and link types; it opens no capture. Anything else fails.
  // tshark -D itself runs `dumpcap --log-level MESSAGE --application-flavor wireshark -D -Z <pid>` (sync pipe).
  const discovery = (p) => {
    const a = p.args.trim();
    if (/^tshark\.exe$/i.test(p.name)) return /^-D$/.test(a);
    if (!/^dumpcap\.exe$/i.test(p.name)) return false;
    return /^-i\s+("[^"]*"|\S+)\s+-L$/.test(a) ||
      /^--log-level MESSAGE --application-flavor wireshark -D -Z \d+$/.test(a);
  };
  proof.interfaceDiscovery = proof.engineProcessesStarted.filter(discovery);
  proof.otherEngineOrCaptureProcesses = proof.engineProcessesStarted.filter(p => !discovery(p));
  assert.deepEqual(proof.otherEngineOrCaptureProcesses, [], "engine/capture process started");
  pass("SAFETY-no-engine-or-capture-process", { interfaceDiscoveryProcesses: proof.interfaceDiscovery.length });
  assert.deepEqual(proof.pageErrors, []);
  assert.deepEqual(proof.external, []);
}

run().catch(error => {
  proof.error = redact(error && error.stack || error);
  console.error(proof.error);
  process.exitCode = 1;
}).finally(() => {
  proof.launcherStderr = launcherErrors.map(get => redact(get().slice(-2000)));
  writeFileSync(path.join(log, "phase4i-acceptance.json"), redact(JSON.stringify(proof, null, 2)));
  for (const child of children) if (child.exitCode === null) {
    try { execFileSync("C:/Windows/System32/taskkill.exe", ["/PID", String(child.pid), "/T", "/F"], { stdio: "ignore" }); }
    catch { child.kill(); }
  }
  process.exit(process.exitCode || 0);
});
