/* Phase 4J-R acceptance (licence-safe release): derived from phase4j_acceptance.cjs. The CIC-IDS2017 excerpts are not
 * distributed: the package carries the two project recordings only, the catalogue keeps the three CIC entries as
 * metadata, their replays answer 409 replay_not_distributed and the UI shows them disabled with a TR/EN note.
 * Phase 4J acceptance of the staged (not zipped) v1.3.0-rc.3 delivery tree, run from a READ-ONLY install copy.
 * Adds to the Phase 4I-R checks: one release version (API, About, footer, RELEASE.json), the install folder is never
 * written at run time (Next route/image cache), and one explicit refresh runs `tshark -D` exactly once.
 * Based on: Phase 4I-R clean-extraction acceptance of the v1.3.0-rc2 Windows package.
 * Runs the packaged launcher (Agnobet-Professional-SOC.cmd) from a clean extraction with a NEW profile path.
 * Process creation is observed by process_watch.ps1 (Win32_ProcessStartTrace events), started separately; this
 * script reads its JSONL log. Never: capture, scan, flood, PCAP upload, Suricata/Zeek analysis, WSL/Docker.
 * The only discovery is the explicit, separate "Refresh adapters" test at the end (B2): it lists adapters and
 * opens no capture. One-time passwords are read from the launcher's stdout and never written anywhere.
 * Usage: node phase4jr_acceptance.cjs <install-dir> <profile-dir (new)> <log-dir> <watch.jsonl> <expected-version>
 */
const assert = require("node:assert/strict");
const { spawn, execFileSync } = require("node:child_process");
const crypto = require("node:crypto");
const { mkdirSync, writeFileSync, existsSync, readFileSync, readdirSync, statSync } = require("node:fs");
const { createRequire } = require("node:module");
const os = require("node:os");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const pw = createRequire(path.join(__dirname, "../../../apps/web/package.json"))("@playwright/test");
const { chromium } = pw;

const install = path.resolve(process.argv[2]);
const profile = path.resolve(process.argv[3]);
const log = path.resolve(process.argv[4]);
const watchLog = path.resolve(process.argv[5]);
const expectedVersion = process.argv[6];
const origin = "http://127.0.0.1:47631";
const api = origin + "/api/v1";
const PS = "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe";
const DISCOVERY = /^(tshark|dumpcap)\.exe$/i;
const ENGINE = /^(suricata|zeek|wsl|wslhost|docker|com\.docker\.backend)\.exe$/i;
const proof = { checks: {}, memory: {}, routes: [], consoleErrors: [], pageErrors: [], apiErrors: [], external: [], skipped: {} };
const children = [];
const launcherErrors = [];
mkdirSync(log, { recursive: true });
const pass = (id, detail) => { proof.checks[id] = detail === undefined ? "PASS" : { status: "PASS", ...detail }; };
const redact = (s) => String(s).split(os.homedir()).join("<home>");
const now = () => new Date().toISOString();

async function until(check, message, timeout = 20_000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const value = await check();
    if (value) return value;
    await delay(200);
  }
  throw new Error("Timed out: " + message);
}

function watch(fromIso, toIso = "9999") {
  const rows = readFileSync(watchLog, "utf8").replace(/^\uFEFF/, "").split(/\r?\n/).filter(Boolean).map(l => JSON.parse(l.replace(/^\uFEFF/, "")));
  return rows.filter(r => r.type === "proc" && r.time >= fromIso && r.time <= toIso);
}

function ps(script) {
  return execFileSync(PS, ["-NoProfile", "-NonInteractive", "-Command", script], { encoding: "utf8", windowsHide: true });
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

function token() {
  const out = execFileSync("C:/Windows/System32/whoami.exe", ["/groups", "/fo", "csv", "/nh"], { encoding: "utf8", windowsHide: true });
  const admins = out.split(/\r?\n/).find(l => l.includes("S-1-5-32-544")) || "";
  const label = (out.split(/\r?\n/).find(l => l.includes("S-1-16-")) || "").match(/S-1-16-\d+/)?.[0];
  return { administratorsGroup: /deny only|yaln.zca reddetme|Group used for deny only/i.test(admins) ? "deny_only" : (admins ? "enabled" : "absent"),
    integrity: { "S-1-16-8192": "medium", "S-1-16-12288": "high" }[label] || label };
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

const post = (req, url, csrf, data = {}) => req.post(url, { data, headers: { Origin: origin, "X-CSRF-Token": csrf } });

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

function inventory() {
  const out = {};
  const walk = (d) => { for (const n of readdirSync(d)) { const p = path.join(d, n); const st = statSync(p);
    if (st.isDirectory()) { out[path.relative(install, p) + "/"] = 0; walk(p); } else out[path.relative(install, p)] = st.size + ":" + st.mtimeMs; } };
  walk(install);
  return out;
}

const sha256 = (file) => crypto.createHash("sha256").update(readFileSync(file)).digest("hex");

function profileCaptureFiles() {
  const out = [];
  const walk = (d) => { for (const n of readdirSync(d)) { const p = path.join(d, n); if (statSync(p).isDirectory()) walk(p); else if (/\.(pcap|pcapng)$/i.test(n)) out.push(n); } };
  if (existsSync(profile)) walk(profile);
  return out;
}

async function run() {
  assert.ok(!existsSync(profile), "profile must be new");
  assert.ok(existsSync(watchLog), "process watcher must be running");
  proof.watcherMode = JSON.parse(readFileSync(watchLog, "utf8").replace(/^\uFEFF/, "").split(/\r?\n/)[0]).mode;
  proof.token = token();
  assert.match(expectedVersion || "", /^\d+\.\d+\.\d+(-rc\.\d+)?$/);
  const release = JSON.parse(readFileSync(path.join(install, "RELEASE.json"), "utf8"));
  const packagedUi = JSON.parse(readFileSync(path.join(install, "app", "web", "apps", "web", "package.json"), "utf8")).version;
  proof.release = { ...release, packagedUiVersion: packagedUi };
  assert.equal(release.version, expectedVersion);
  assert.equal(packagedUi, expectedVersion);
  proof.installWritable = (() => { try { writeFileSync(path.join(install, "app", "write-probe.tmp"), "x"); return true; } catch { return false; } })();
  assert.equal(proof.installWritable, false, "the install copy must be read-only for this run");
  const before = inventory();
  const t0 = now();
  proof.memory.beforeLaunch = memory();
  const launcher = await launch();
  proof.memory.startup = { startupMs: launcher.startupMs, ...memory() };
  pass("RUNTIME-launcher-cmd-startup", { startupMs: launcher.startupMs });
  await delay(5000);  // the old launcher started discovery right after the UI came up
  const tStartup = now();
  const startupProcs = watch(t0, tStartup);
  proof.startupProcesses = startupProcs.map(p => p.name).reduce((a, n) => ({ ...a, [n]: (a[n] || 0) + 1 }), {});
  // Positive control: the watcher must have seen the launcher's own python/node starts.
  assert.ok(startupProcs.some(p => /^python\.exe$/i.test(p.name)) && startupProcs.some(p => /^node\.exe$/i.test(p.name)),
    "watcher did not see the launcher's processes");
  assert.deepEqual(startupProcs.filter(p => DISCOVERY.test(p.name) || ENGINE.test(p.name)), []);
  pass("B2-no-tshark-dumpcap-at-startup", { watcher: proof.watcherMode, processStartsSeen: startupProcs.length });

  proof.profileSecurity = packagedPython(
    "import sys,json,os; sys.path.insert(0,sys.argv[1]); import secure_profile as s; from pathlib import Path; " +
    "a=s.assess(Path(sys.argv[2])); print(json.dumps({'policy':a.get('policy'),'state':a.get('state')," +
    "'problems':a.get('problems'),'trustees':a.get('trustees')}, default=str))");
  assert.equal(proof.profileSecurity.state, "secure");
  assert.deepEqual(proof.profileSecurity.problems, []);
  pass("PROFILE-new-secure-acl", proof.profileSecurity);

  const browser = await chromium.launch({ channel: "chrome", headless: true,
    args: ["--disable-background-networking", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
  const analystReq = await pw.request.newContext();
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

    const ready = await page.request.get(origin + "/health/ready");
    proof.readiness = await ready.json();
    assert.equal(ready.status(), 200);
    assert.equal(proof.readiness.status, "ready");
    assert.equal(proof.readiness.checks.npcap.status, "up");
    assert.equal(proof.readiness.warnings, undefined);
    assert.equal(proof.readiness.version, expectedVersion);
    pass("VERSION-api-health-ready", { version: proof.readiness.version });
    pass("RUNTIME-health-ready-no-warnings", { mode: proof.readiness.mode, npcap: proof.readiness.checks.npcap.status });

    for (const p of ["/auth/session", "/telemetry/summary", "/demo/catalog", "/windows/live"]) {
      assert.equal((await page.request.get(api + p)).status(), 401, p);
    }
    assert.equal((await page.request.post(api + "/windows/live/adapters", { data: {}, headers: { Origin: origin } })).status(), 401);
    let csrf = await login(page, "admin", launcher.admin);
    await page.getByTestId("logout").first().click();
    await page.waitForURL(/\/(login|$)/, { timeout: 15_000 });
    assert.equal((await page.request.get(api + "/auth/session")).status(), 401);
    const wrong = await page.request.post(api + "/auth/login", { data: { username: "admin", password: "wrong-password-xyz" }, headers: { Origin: origin } });
    assert.ok([401, 403].includes(wrong.status()));
    csrf = await login(page, "admin", launcher.admin);
    pass("AUTH-login-logout-wrong-password-401", { wrongStatus: wrong.status() });

    // RBAC: the analyst may read but may not discover adapters, start capture or reach admin APIs.
    const an = await analystReq.post(api + "/auth/login", { data: { username: "analyst", password: launcher.analyst }, headers: { Origin: origin } });
    assert.equal(an.status(), 200);
    const anCsrf = (await an.json()).csrf_token;
    proof.rbac = {
      analystLiveRead: (await analystReq.get(api + "/windows/live")).status(),
      analystRefresh: (await post(analystReq, api + "/windows/live/adapters", anCsrf)).status(),
      analystStart: (await post(analystReq, api + "/windows/live/start", anCsrf, { interface: "x", authorized: true })).status(),
      analystAdminUsers: (await analystReq.get(api + "/admin/users")).status(),
      adminRefreshWithoutCsrf: (await page.request.post(api + "/windows/live/adapters", { data: {}, headers: { Origin: origin } })).status(),
    };
    assert.equal(proof.rbac.analystLiveRead, 200);
    assert.equal(proof.rbac.analystRefresh, 403);
    assert.equal(proof.rbac.analystStart, 403);
    assert.equal(proof.rbac.analystAdminUsers, 403);
    assert.ok([401, 403].includes(proof.rbac.adminRefreshWithoutCsrf));
    pass("RBAC-analyst-and-csrf", proof.rbac);

    await delay(8_000);
    proof.memory.idle = memory();

    const liveStatus = await json(page.request.get(api + "/windows/live"));
    proof.liveBeforeRefresh = { dependency: liveStatus.dependency, adapters: liveStatus.adapters.length, state: liveStatus.state };
    assert.equal(liveStatus.dependency, "not_scanned");
    assert.equal(liveStatus.adapters.length, 0);

    const ids = await json(page.request.get(api + "/windows/ids"));
    const liveAlertOn = ids.detectors.filter(d => d.liveAlert).map(d => d.id);
    assert.deepEqual(liveAlertOn, ["portscan_behavior"]);
    proof.idsGates = Object.fromEntries(ids.detectors.map(d => [d.id, d.gate]));
    for (const [id, gate] of Object.entries(proof.idsGates)) if (/ddos|botnet|ctu13|flood/.test(id)) assert.notEqual(gate, "live_candidate", id);
    pass("IDS-gates-only-portscan-live", { liveAlert: liveAlertOn });

    const engines = await json(page.request.get(api + "/windows/ids/engines"));
    proof.engineHealth = Object.fromEntries(Object.entries(engines.engines).map(([n, e]) => [n, { state: e.state, reason: e.reason, live: e.live }]));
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
    assert.equal(spool.npcap.state, "PASS");
    pass("LAB-switches-false-false-npcap-pass", proof.spool);

    // Phase 4J-R: two packaged project recordings; three CIC-IDS2017 entries catalogued as not distributed.
    const catalog = await json(page.request.get(api + "/demo/catalog"));
    const health = await json(page.request.get(api + "/demo/health"));
    const packagedPath = { "lab-fixture": "fixtures/agnobet-lab-fixture.pcap", "detection-scenarios": "fixtures/agnobet-detection-scenarios.pcap",
      "cicids2017-portscan": "showcase/portscan.pcap", "cicids2017-dos": "showcase/dos.pcap", "cicids2017-ddos": "showcase/ddos.pcap" };
    proof.demoRecordings = catalog.recordings.map(r => {
      const file = path.join(install, "app", packagedPath[r.id] || "<missing>");
      const actual = existsSync(file) ? sha256(file) : null;
      return { id: r.id, available: r.available, integrity: r.integrity, distribution: r.distribution, required: r.required,
        catalogueSha256: r.sha256, packagedSha256: actual, size: r.size, classification: r.classification, synthetic: r.synthetic,
        engines: r.engines, licenseClaimsRedistribution: /redistribution permitted/i.test(r.license) };
    });
    assert.equal(proof.demoRecordings.length, 5);
    for (const r of proof.demoRecordings) {
      assert.equal(r.licenseClaimsRedistribution, false, r.id);
      if (r.id.startsWith("cicids")) {
        assert.deepEqual([r.distribution, r.required, r.available, r.integrity, r.packagedSha256],
          ["not_distributed", false, false, "recording_missing", null], r.id);
        assert.match(r.catalogueSha256, /^[0-9a-f]{64}$/);          // metadata kept
        assert.equal(r.classification, "public_dataset");
        assert.deepEqual(r.engines, ["live_ids_replay"]);            // never presented as a Suricata/Zeek result
      } else {
        assert.deepEqual([r.distribution, r.required, r.available, r.integrity], ["packaged", true, true, "verified"], r.id);
        assert.equal(r.packagedSha256, r.catalogueSha256, r.id);
      }
    }
    // Independent byte check: no file of the install has the size + SHA-256 of a CIC excerpt.
    const cicPins = new Set(proof.demoRecordings.filter(r => r.id.startsWith("cicids")).map(r => r.catalogueSha256));
    const cicSizes = new Set(proof.demoRecordings.filter(r => r.id.startsWith("cicids")).map(r => r.size));
    const walk = (dir) => readdirSync(dir, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(dir, e.name)) : [path.join(dir, e.name)]);
    const installFiles = walk(install);
    proof.cicBytesInInstall = installFiles.filter(f => cicSizes.has(statSync(f).size) && cicPins.has(sha256(f))).map(f => path.relative(install, f));
    proof.pcapsInInstall = installFiles.filter(f => /\.(pcap|pcapng|cap)$/i.test(f)).map(f => path.relative(install, f).replaceAll("\\", "/")).sort();
    assert.deepEqual(proof.cicBytesInInstall, []);
    assert.deepEqual(proof.pcapsInInstall, ["app/fixtures/agnobet-detection-scenarios.pcap", "app/fixtures/agnobet-lab-fixture.pcap"]);
    proof.demoHealth = health.checks.map(c => ({ id: c.id, ok: c.ok, optional: c.optional === true }));
    assert.deepEqual(health.checks.find(c => c.id === "recordings"), { id: "recordings", ok: true, detail: [] });
    const external = health.checks.find(c => c.id === "external_recordings");
    assert.equal(external.ok, true); assert.equal(external.optional, true);
    assert.deepEqual(external.detail.notDistributed, ["cicids2017-portscan", "cicids2017-dos", "cicids2017-ddos"]);
    assert.equal(health.checks.find(c => c.id === "recorded_results").detail, "verified");
    assert.equal(health.liveLab.startEnabled, false);
    assert.equal(health.liveLab.physicalLive, "refused");
    assert.equal((await page.request.get(api + "/demo/recorded")).status(), 200);
    pass("LICENSE-two-packaged-three-not-distributed", { packaged: 2, notDistributed: 3, cicBytesInInstall: 0 });
    pass("DEMO-health-required-ok-optional-separate");
    proof.skipped["DEMO-analyze-recording"] = "Not run: starts the real Suricata/Zeek engines (forbidden).";
    proof.skipped["DEMO-pcap-upload"] = "Not run: no new PCAP input.";

    // Replays of the not distributed excerpts are refused (409) and never create alerts.
    const idsStatus = await json(page.request.get(api + "/windows/ids"));
    proof.replayAvailable = idsStatus.replayAvailable;
    assert.deepEqual(idsStatus.replayAvailable, { portscan: false, dos: false, ddos: false });
    proof.idsReplayRefusals = {};
    for (const c of ["portscan", "dos", "ddos"]) {
      const r = await post(page.request, api + "/windows/ids/replay", csrf, { case: c });
      proof.idsReplayRefusals[c] = [r.status(), (await r.json()).error];
      assert.deepEqual(proof.idsReplayRefusals[c], [409, "replay_not_distributed"]);
    }
    const modelCatalog = await json(page.request.get(api + "/windows/replay"));
    proof.modelReplayCatalog = { cases: Object.fromEntries(Object.entries(modelCatalog.cases).map(([k, v]) => [k, v.available])),
      notDistributed: modelCatalog.notDistributed };
    assert.deepEqual(modelCatalog.notDistributed, ["ddos", "dos", "portscan"]);
    const modelRefusal = await post(page.request, api + "/windows/replay", csrf, { case: "portscan" });
    proof.modelReplayRefusal = [modelRefusal.status(), (await modelRefusal.json()).error];
    assert.deepEqual(proof.modelReplayRefusal, [409, "replay_not_distributed"]);
    const after = await json(page.request.get(api + "/windows/ids"));
    assert.equal(after.engine.alerts.live.total, 0);
    assert.equal(after.engine.alerts.offline_replay.total, 0);
    assert.ok(proof.readiness.restrictions.includes("offline_replay_excerpts_not_distributed"));
    pass("LICENSE-cic-replays-refused-not-live", { refusals: 4 });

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

    await page.setViewportSize({ width: 1366, height: 768 });
    for (const lang of ["tr", "en"]) {
      currentRoute = `${lang}:desktop:/live#not-scanned`;
      await page.goto(origin + "/overview");
      await setLanguage(page, lang);
      await page.goto(origin + "/live");
      const dep = page.getByTestId("capture-dependency");
      await until(async () => (await dep.getAttribute("data-dependency")) === "not_scanned", "live not_scanned " + lang);
      proof["liveDependencyText_" + lang] = (await dep.innerText()).trim();
      assert.match(proof["liveDependencyText_" + lang], lang === "tr" ? /Henüz taranmadı/ : /Not scanned yet/);
      await page.screenshot({ path: path.join(log, `${lang}-live-not-scanned.png`), fullPage: true });

      currentRoute = `${lang}:desktop:/demo#studio`;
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
      assert.ok(proof["demoHealthRows_" + lang].some(([id, ok]) => id === "check-recordings" && ok === "true"));
      assert.ok(proof["demoHealthRows_" + lang].some(([id, ok]) => id === "check-external_recordings" && ok === "true"));
      proof["externalNote_" + lang] = (await page.getByTestId("external-note").innerText()).trim();
      await page.getByTestId("demo-tab-pcap").click();
      await page.getByTestId("recording-cicids2017-portscan").waitFor();
      proof["notDistributedRows_" + lang] = await page.locator("[data-testid^='not-distributed-']").count();
      assert.equal(proof["notDistributedRows_" + lang], 3);
      await page.screenshot({ path: path.join(log, `${lang}-demo-studio-pcap-not-distributed.png`), fullPage: true });
      await page.getByTestId("demo-tab-health").click();
      await page.getByTestId("demo-health").waitFor();
      await page.screenshot({ path: path.join(log, `${lang}-demo-studio-health.png`), fullPage: true });

      currentRoute = `${lang}:desktop:/live#replay-not-distributed`;
      await page.goto(origin + "/live");
      await page.getByTestId("ids-replay-not-distributed").waitFor({ timeout: 20_000 });
      proof["idsReplayNotice_" + lang] = (await page.getByTestId("ids-replay-not-distributed").innerText()).trim();
      proof["idsReplayButtonsDisabled_" + lang] = await page.locator("[data-testid^='ids-replay-'][data-available]").evaluateAll(n => n.map(b => b.disabled));
      assert.deepEqual(proof["idsReplayButtonsDisabled_" + lang], [true, true, true]);
      await page.getByTestId("ids-replay").screenshot({ path: path.join(log, `${lang}-live-replay-not-distributed.png`) });
      currentRoute = `${lang}:desktop:/model-lab#replay-not-distributed`;
      await page.goto(origin + "/model-lab");
      await page.getByTestId("replay-not-distributed").waitFor({ timeout: 20_000 });
      proof["modelReplayDisabled_" + lang] = await Promise.all(["portscan", "dos", "ddos"].map(c => page.getByTestId(`replay-${c}`).isDisabled()));
      assert.deepEqual(proof["modelReplayDisabled_" + lang], [true, true, true]);
      await page.getByTestId("showcase-replay").screenshot({ path: path.join(log, `${lang}-model-lab-replay-not-distributed.png`) });

      currentRoute = `${lang}:desktop:/#status`;
      await page.goto(origin + "/");
      await page.getByTestId("status-panel").waitFor({ timeout: 20_000 });
      await page.waitForLoadState("networkidle").catch(() => {});
      proof["statusWarnings_" + lang] = await page.getByTestId("status-warnings").count();
      const landing = (await page.locator("body").innerText()).replace(/\s+/g, " ");
      proof["landingEngines_" + lang] = landing.includes("Suricata 8.0.8 · Zeek 9.0.2");
      proof["landingZeek901Mentions_" + lang] = (landing.match(/[^.]*Zeek 9\.0\.1[^.]*/g) || []).map(t => t.trim());
      assert.equal(proof["landingEngines_" + lang], true, "landing engines " + lang);
      for (const t of proof["landingZeek901Mentions_" + lang]) assert.match(t, /kayıtlı|recorded/i);
      const about = page.getByTestId("status-about");
      await until(async () => (await about.getAttribute("data-api-version")) === expectedVersion, "about version " + lang);
      proof["about_" + lang] = { ui: await about.getAttribute("data-ui-version"), api: await about.getAttribute("data-api-version"),
        match: await about.getAttribute("data-match"), mismatchShown: await page.getByTestId("about-version-mismatch").count() };
      assert.deepEqual(proof["about_" + lang], { ui: expectedVersion, api: expectedVersion, match: "true", mismatchShown: 0 });
      await page.getByTestId("status-panel").screenshot({ path: path.join(log, `${lang}-readiness-panel.png`) });
      await page.goto(origin + "/overview");
      await page.getByTestId("soc-overview").waitFor();
      proof["footer_" + lang] = (await page.locator("footer").last().innerText()).replace(/\s+/g, " ").trim();
      assert.ok(proof["footer_" + lang].includes(expectedVersion), "footer version " + lang);
      assert.equal(proof["statusWarnings_" + lang], 0);
    }
    pass("UI-live-not-scanned-demo-health-readiness-tr-en");
    pass("VERSION-about-and-footer-tr-en", { version: expectedVersion });
    pass("UI-cic-not-distributed-notes-and-disabled-replays-tr-en");
    pass("ZEEK-landing-9.0.2-current-9.0.1-recorded-only-tr-en");

    // Everything so far (startup, all screens incl. Live and Demo Studio) ran without any discovery.
    const tBeforeRefresh = now();
    const untilRefresh = watch(t0, tBeforeRefresh);
    proof.discoveryBeforeExplicitRefresh = untilRefresh.filter(p => DISCOVERY.test(p.name));
    proof.engineProcesses = untilRefresh.filter(p => ENGINE.test(p.name));
    assert.deepEqual(proof.discoveryBeforeExplicitRefresh, []);
    assert.deepEqual(proof.engineProcesses, []);
    pass("B2-no-discovery-without-user-request", { processStartsSeen: untilRefresh.length });

    // Separate, explicit test: the admin presses "Refresh adapters" on Live. Lists adapters only; no capture.
    currentRoute = "tr:desktop:/live#explicit-refresh";
    await page.goto(origin + "/overview");
    await setLanguage(page, "tr");
    await page.goto(origin + "/live");
    // Run1 note: page.waitForResponse missed this response, so every request/response/failure on the
    // adapters path is recorded and awaited explicitly.
    const refreshEvents = [];
    const onAdapters = (kind) => (x) => {
      const req = kind === "response" ? x.request() : x;
      if (new URL(req.url()).pathname.endsWith("/windows/live/adapters"))
        refreshEvents.push({ kind, method: req.method(), path: new URL(req.url()).pathname, time: now(),
          status: kind === "response" ? x.status() : undefined, failure: kind === "requestfailed" ? req.failure()?.errorText : undefined });
    };
    page.on("request", onAdapters("request"));
    page.on("response", onAdapters("response"));
    page.on("requestfailed", onAdapters("requestfailed"));
    const button = page.getByRole("button", { name: "Bağdaştırıcıları yenile" });
    proof.refreshButtonEnabled = await button.isEnabled();
    await button.click();
    proof.refreshEvents = refreshEvents;
    const settled = await until(() => refreshEvents.find(e => e.kind !== "request"), "refresh response", 90_000)
      .catch(e => { proof.refreshWaitError = String(e.message); return null; });
    const refreshResponse = { status: () => settled?.status ?? 0 };
    await delay(1500);
    const tAfterRefresh = now();
    const refreshed = await json(page.request.get(api + "/windows/live"));
    const refreshProcs = watch(tBeforeRefresh, tAfterRefresh).filter(p => DISCOVERY.test(p.name) || ENGINE.test(p.name));
    const EXITED = "<exited before lookup>";
    const argsOf = (p) => p.cmd === EXITED || !p.cmd ? null : String(p.cmd).replace(/^"[^"]*"\s*|^\S+\s*/, "").trim();
    const listingOnly = (p) => {
      const args = argsOf(p);
      if (args === null) return /^(tshark|dumpcap)\.exe$/i.test(p.name);  // short-lived; checked below
      if (/^tshark\.exe$/i.test(p.name)) return args === "-D";
      if (/^dumpcap\.exe$/i.test(p.name)) return /^-i\s+("[^"]*"|\S+)\s+-L$/.test(args) ||
        /^--log-level MESSAGE --application-flavor wireshark -D -Z \d+$/.test(args);
      return false;
    };
    const stillRunning = JSON.parse(ps("@(" + (refreshProcs.map(p => p.pid).join(",") || "-1") +
      " | ForEach-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue } | ForEach-Object { $_.Id }) | ConvertTo-Json -Compress").trim() || "[]");
    proof.explicitRefresh = {
      httpStatus: refreshResponse.status(), dependencyAfter: refreshed.dependency, adaptersAfter: refreshed.adapters.length,
      stateAfter: refreshed.state, captureSource: refreshed.captureSource ?? null,
      processes: refreshProcs.map(p => ({ name: p.name, parent: refreshProcs.some(q => q.pid === p.ppid) ? "tshark" : "backend",
        args: argsOf(p) === null ? EXITED : redact(argsOf(p).replace(/\{[0-9A-Fa-f-]+\}/g, "{GUID}")) })),
      stillRunningAfterRefresh: stillRunning,
      profileCaptureFiles: profileCaptureFiles(),
    };
    assert.equal(refreshResponse.status(), 200);
    assert.ok(refreshProcs.some(p => /^tshark\.exe$/i.test(p.name)), "explicit refresh did not run discovery");
    assert.ok(refreshProcs.every(listingOnly), "a non-listing engine/capture process started");
    proof.explicitRefresh_tsharkStarts = refreshProcs.filter(p => /^tshark\.exe$/i.test(p.name)).length;
    assert.equal(proof.explicitRefresh_tsharkStarts, 1, "one refresh must list interfaces once");
    assert.deepEqual([].concat(stillRunning), [], "a discovery process outlived the refresh");
    assert.notEqual(refreshed.dependency, "not_scanned");
    assert.ok(["idle", "stopped"].includes(refreshed.state));
    assert.deepEqual(proof.explicitRefresh.profileCaptureFiles, []);
    pass("B2-explicit-refresh-lists-adapters-only", { processes: refreshProcs.length, dependencyAfter: refreshed.dependency });
    await page.screenshot({ path: path.join(log, "tr-live-after-explicit-refresh.png"), fullPage: true });

    assert.equal((await post(page.request, api + "/windows/shutdown", csrf)).status(), 204);
    await until(() => launcher.child.exitCode !== null, "shutdown", 30_000);
    proof.launcherExitCode = launcher.child.exitCode;
    assert.equal(launcher.child.exitCode, 0);
  } finally {
    await analystReq.dispose();
    await browser.close();
  }
  await delay(2000);
  proof.afterExit = { installProcesses: installProcesses(), listening: listening(), profileCaptureFiles: profileCaptureFiles() };
  assert.deepEqual(proof.afterExit.installProcesses, []);
  assert.ok(["", "[]", "null"].includes(proof.afterExit.listening), "ports still listening: " + proof.afterExit.listening);
  assert.deepEqual(proof.afterExit.profileCaptureFiles, []);
  proof.memory.afterExit = memory();
  const after = inventory();
  proof.installChanges = Object.keys({ ...before, ...after }).filter(k => before[k] !== after[k]).map(redact);
  assert.deepEqual(proof.installChanges, []);
  pass("RUNTIME-install-folder-unchanged-read-only", { entries: Object.keys(after).length });
  pass("RUNTIME-shutdown-clean", { exitCode: proof.launcherExitCode });
  const all = watch(t0);
  proof.engineProcessesWholeRun = all.filter(p => ENGINE.test(p.name));
  assert.deepEqual(proof.engineProcessesWholeRun, []);
  pass("SAFETY-no-suricata-zeek-wsl-docker");
  assert.deepEqual(proof.pageErrors, []);
  assert.deepEqual(proof.external, []);
  // The intentional 401/403 RBAC probes use separate request contexts and are not page responses.
  assert.deepEqual(proof.apiErrors, []);
}

run().catch(error => {
  proof.error = redact(error && error.stack || error);
  console.error(proof.error);
  process.exitCode = 1;
}).finally(() => {
  proof.launcherStderr = launcherErrors.map(get => redact(get().slice(-2000)));
  writeFileSync(path.join(log, "phase4jr-acceptance.json"), redact(JSON.stringify(proof, null, 2)));
  for (const child of children) if (child.exitCode === null) {
    try { execFileSync("C:/Windows/System32/taskkill.exe", ["/PID", String(child.pid), "/T", "/F"], { stdio: "ignore" }); }
    catch { child.kill(); }
  }
  process.exit(process.exitCode || 0);
});
