/* Windows clean-extraction acceptance. --capture requires operator permission. */
const assert = require("node:assert/strict");
const { spawn, execFileSync } = require("node:child_process");
const { existsSync, mkdirSync, writeFileSync, readdirSync } = require("node:fs");
const { createRequire } = require("node:module");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium } = createRequire(path.join(__dirname, "../../apps/web/package.json"))("@playwright/test");
const incidents = require("../../apps/web/src/lib/incidents.fixtures.ts");
const detections = require("../../apps/web/src/lib/detections.fixtures.ts");
const telemetry = require("../../apps/web/src/lib/telemetry.fixtures.ts");
const install = path.resolve(process.argv[2]);
const log = path.resolve(process.argv[3]);
const live = process.argv.includes("--capture");
const adapterName = process.argv.find(value => value.startsWith("--adapter="))?.split("=").slice(1).join("=");
if (live && !adapterName) throw new Error("Specify the operator-authorized Wi-Fi adapter with --adapter=NAME");
const baseline = process.argv.includes("--baseline-reliability");
const origin = "http://127.0.0.1:47631";
const api = origin + "/api/v1";
const network = api + "/windows/live";
const ml = api + "/windows/models";
const proof = { checks: {}, predictions: [], capture: null, pageErrors: [], external: [] };
const children = [];
mkdirSync(log, {recursive: true});
const pass = (...ids) => ids.forEach(id => { proof.checks[id] = "PASS"; });
const shot = (page, name) => page.screenshot({path: path.join(log, name + ".png"), animations: "disabled"});
const post = (page, url, csrf, data = {}, requestOrigin = origin) =>
  page.request.post(url, {data, headers: {Origin: requestOrigin, "X-CSRF-Token": csrf}});
const body = async (response) => {
  const res = await response;
  if (!res.ok()) throw new Error(String(res.status()) + " " + (await res.text()).slice(0, 300));
  return res.json();
};
const status = page => body(page.request.get(network));

async function until(check, message, timeout = 15_000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const value = await check();
    if (value) return value;
    await delay(175);
  }
  throw new Error("Timed out: " + message);
}

async function launch(profile) {
  const child = spawn("C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
    ["-NoProfile", "-NonInteractive", "-Command", "& .\\Agnobet-Professional-SOC.cmd --no-browser --profile " + profile + "; exit $LASTEXITCODE"],
    {cwd: install, windowsHide: true});
  children.push(child);
  let output = "", errors = "";
  child.stdout.on("data", text => {output += text;});
  child.stderr.on("data", text => {errors += text;});
  return until(() => {
    if (child.exitCode !== null) throw new Error("Launcher exit " + child.exitCode + " " + errors.slice(-2000));
    const admin = output.match(/^admin: ([\w-]+)\s*$/m)?.[1];
    const analyst = output.match(/^analyst: ([\w-]+)\s*$/m)?.[1];
    return admin && analyst && {admin, analyst, child};
  }, "launcher readiness", 35_000);
}

async function login(page, role, password) {
  await page.goto(origin + "/login?next=%2Foverview");
  await page.getByTestId("login-username").fill(role);
  await page.getByTestId("login-password").fill(password);
  await page.getByTestId("login-submit").click();
  await page.waitForURL("**/overview");
  await page.getByTestId("soc-overview").waitFor();
  return (await body(page.request.get(api + "/auth/session"))).csrf_token;
}

function processes() {
  const script = '$os=Get-CimInstance Win32_OperatingSystem; $rows=Get-CimInstance Win32_Process -Filter "Name=\'dumpcap.exe\' OR Name=\'node.exe\' OR Name=\'python.exe\'" | ForEach-Object { $p=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue; if($p) { @{id=$_.ProcessId;name=$_.Name;exe=$_.ExecutablePath;rss=$p.WorkingSet64;cpu=$p.CPU} } }; @{ram=$os.FreePhysicalMemory*1024;virtual=$os.FreeVirtualMemory*1024;processes=@($rows)} | ConvertTo-Json -Depth 5 -Compress';
  return JSON.parse(execFileSync("C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
    ["-NoProfile", "-NonInteractive", "-Command", script], {encoding: "utf8", windowsHide: true}));
}

async function capture(page, adapter, csrf) {
  const idle = processes();
  const previousPids = new Set(idle.processes.map(p => p.id));
  proof.resources = {idleRam: idle.ram, idleVirtual: idle.virtual,
    processes: idle.processes.filter(p => p.exe?.toLowerCase().startsWith(install.toLowerCase())).map(({name,rss,cpu}) => ({name,rss,cpu}))};
  await page.goto(origin + "/live");
  await page.getByLabel("Wi-Fi bağdaştırıcısı").selectOption(adapter.id);
  await page.getByRole("checkbox").check();
  try {
    await page.getByRole("button", {name: "Yakalamayı Başlat"}).click();
    const active = await until(async () => {
      const s = await status(page);
      if (s.state === "failed") throw new Error("Capture failed: " + s.reason);
      return s.state === "running" && s;
    }, "real capture start");
    pass("NET-02");
    const during = processes();
    const worker = during.processes.find(p => p.name === "dumpcap.exe" && !previousPids.has(p.id));
    assert.ok(worker);
    Object.assign(proof.resources, {captureRam: during.ram, captureVirtual: during.virtual, dumpcapRss: worker.rss, dumpcapCpu: worker.cpu});
    const observed = await until(async () => {
      const s = await status(page);
      return s.packets > 0 && s.active.length > 0 && s;
    }, "actual passive packet and port pair", 40_000);
    const activeRows = page.getByRole("table").first().locator("tbody button");
    await activeRows.first().click();
    await page.getByTestId("connection-details").waitFor();
    if (!baseline) await page.getByTestId("capture-flow-counters").waitFor();
    await shot(page, "live-network");
    pass("NET-03", "SOC-02");
    await page.getByRole("button", {name: "Yakalamayı Durdur"}).click();
    const stopped = await until(async () => {
      const s = await status(page);
      return s.state === "stopped" && s;
    }, "real capture stop");
    pass("NET-04");
    await until(async () => Number((await page.getByTestId("capture-count").textContent()).replace(/[^0-9]/g, "")) === stopped.packets,
      "UI/backend packet count");
    assert.equal((await status(page)).packets, stopped.packets);
    assert.equal(stopped.detections, 0);
    if (stopped.featureTelemetry) {
      assert.equal(stopped.featureTelemetry.snaplenBytes, 128);
      assert.ok(stopped.featureTelemetry.processedRecords > 0);
      assert.ok(stopped.featureTelemetry.elapsedSeconds <= 60.5);
      await page.getByTestId("live-observation-status").waitFor();
    }
    assert.ok(!processes().processes.some(p => p.id === worker.id));
    proof.capture = {source: stopped.source, adapter: adapter.id, initialPackets: active.packets, packets: stopped.packets,
      bytes: stopped.bytes, pps: observed.pps, bps: observed.bps, activeConnections: observed.active.length,
      protocols: stopped.protocols, detections: stopped.detections, state: stopped.state, processClosed: true,
      flowFeatures: stopped.flowFeatures, featureTelemetry: stopped.featureTelemetry};
    pass("NET-05", "NET-09");
  } finally {
    await post(page, network + "/stop", csrf).catch(() => {});
  }
}

async function historicalFixtures(page) {
  const paths = new Map([
    ["/detections/signals", {items: [detections.SIGNAL_LAB], total: 1, limit: 50, offset: 0}],
    ["/detections/signals/" + detections.SIGNAL_LAB.id, detections.DETAIL],
    ["/incidents/" + incidents.INCIDENT_ID, incidents.DETAIL],
    ["/incidents/" + incidents.INCIDENT_ID + "/timeline", incidents.TIMELINE],
    ["/incidents/" + incidents.INCIDENT_ID + "/evidence", incidents.EVIDENCE],
    ["/telemetry/health", telemetry.HEALTH],
    ["/telemetry/summary", telemetry.SUMMARY],
    ["/telemetry/events", {items: [telemetry.EVENT_ALERT], limit: 50, next_cursor: null}],
    ["/telemetry/events/" + telemetry.EVENT_ALERT.id, telemetry.DETAIL_ALERT],
  ]);
  const intercept = route => {
    const endpoint = new URL(route.request().url()).pathname.slice("/api/v1".length);
    return paths.has(endpoint) ? route.fulfill({json: paths.get(endpoint)}) : route.fallback();
  };
  await page.route(api + "/**", intercept);
  try {
    await page.goto(origin + "/detections");
    await page.getByTestId("signal-open").first().click();
    await page.locator('[data-testid="signal-detail-state"][data-state="ready"]').waitFor();
    await page.goto(origin + "/incidents/" + incidents.INCIDENT_ID);
    await page.locator('[data-testid="incident-state"][data-state="ready"]').waitFor();
    await page.goto(origin + "/telemetry");
    await page.getByTestId("event-open").first().click();
    await page.locator('[data-testid="event-detail"][data-state="ready"]').waitFor();
    pass("SOC-03-fixtures");
  } finally {
    await page.unroute(api + "/**", intercept);
  }
}

async function run() {
  const profile = "qa-" + Date.now();
  const launcher = await launch(profile);
  const browser = await chromium.launch({channel: "chrome", headless: true,
    args: ["--disable-background-networking", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]});
  try {
    const context = await browser.newContext({viewport: {width: 1366, height: 768}});
    await context.route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.origin === origin) return route.continue();
      proof.external.push(url.origin);
      return route.abort();
    });
    const page = await context.newPage();
    page.on("pageerror", error => proof.pageErrors.push(error.message));
    await page.goto(origin);
    await page.locator("h1").first().waitFor();
    assert.equal((await page.request.get(network)).status(), 401);
    await page.goto(origin + "/live");
    await page.waitForURL("**/login?**");
    const csrf = await login(page, "admin", launcher.admin);
    pass("SOC-01");
    await shot(page, "overview");
    for (const url of ["/detections", "/incidents", "/telemetry"]) {
      await page.goto(origin + url);
      await page.getByRole("heading", {level: 1}).waitFor();
    }
    pass("SOC-03-shells");
    await page.goto(origin + "/live");
    const initial = await until(async () => {
      const s = await status(page);
      return s.dependency !== "checking" && s;
    }, "driver discovery");
    assert.equal(initial.dependency, "ready");
    assert.equal(initial.packets, 0);
    const adapter = initial.adapters.find(a => a.ready && (!live || a.name === adapterName));
    assert.ok(adapter && /^[A-F0-9-]{36}$/.test(adapter.id));
    proof.adapter = adapter;
    pass("NET-01", "NET-07");
    assert.equal((await post(page, network + "/start", csrf, {interface: adapter.id})).status(), 422);
    assert.equal((await post(page, network + "/start", csrf, {interface: "4", authorized: true})).status(), 409);
    assert.equal((await post(page, network + "/stop", "wrong")).status(), 403);
    assert.equal((await post(page, network + "/stop", csrf, {}, "http://127.0.0.1:1")).status(), 403);
    const analystContext = await browser.newContext();
    const analyst = await analystContext.newPage();
    const analystCsrf = await login(analyst, "analyst", launcher.analyst);
    assert.equal((await post(analyst, network + "/start", analystCsrf, {interface: adapter.id, authorized: true})).status(), 403);
    assert.equal((await analyst.request.get(api + "/admin/users")).status(), 403);
    await analystContext.close();
    pass("NET-06", "SOC-05");
    assert.equal(initial.synthetic, false);
    assert.equal(initial.source, "local_wifi_metadata");
    assert.equal(initial.engine, "not_started_quota_unverified");
    assert.equal(initial.detections, 0);
    pass("NET-10", "SOC-08");
    if (existsSync(path.join(install, "app", "cicids2017-evaluation.json"))) {
      assert.equal(initial.cicidsEvaluation.source, "offline_cicids2017_evaluation");
      assert.equal(initial.cicidsEvaluation.schema, "agnobet-pcap-flow-v1");
      assert.deepEqual(initial.flowFeatures, {complete: 0, abstained: 0, error: null});
      assert.ok(!existsSync(path.join(install, "app", "cicids2017-binary.txt")));
      assert.equal((await post(page, ml + "/infer", csrf, {
        model: "cicids2017-binary", schema: "agnobet-pcap-flow-v1", sample: "http_exchange",
      })).status(), 422);
      const section = page.getByTestId("cicids-evaluation");
      await section.getByText("Bu Windows adayında CICIDS2017 canlı tahmini kapalı.").waitFor();
      proof.cicidsEvaluation = initial.cicidsEvaluation;
      pass("CICIDS-offline-boundary");
    }
    await page.getByRole("button", {name: /English \(EN\)/}).click();
    await page.getByRole("heading", {level: 1, name: "Live Network Monitoring"}).waitFor();
    await page.getByRole("button", {name: /Türkçe \(TR\)/}).click();
    await page.getByRole("heading", {level: 1, name: "Canlı Ağ İzleme"}).waitFor();
    pass("SOC-06");

    if (baseline) {
      await page.goto(origin + "/orbital");
      await page.getByRole("button", {name: "İllüstratif küre", exact: true}).click();
      await page.locator('[data-testid="orbital-stage"][data-renderer="ready"]').waitFor();
      proof.reliability = [];
      for (let i = 0; i < 6; i++) {
        const model = ["flow-bro-2026.11.1", "flow-csv-2026.11.1"][i % 2];
        const response = await post(page, ml + "/infer", csrf, {model, schema: "agnobet-flow-v1", sample: "http_exchange"});
        const result = await response.json();
        proof.reliability.push({model, status: response.status(), error: result.error, time: new Date().toISOString()});
      }
      await post(page, api + "/windows/shutdown", csrf);
      await until(() => launcher.child.exitCode !== null, "baseline exit");
      return;
    }

    await page.goto(origin + "/model-lab");
    if (existsSync(path.join(install, "app", "showcase", "index.json"))) {
      const replayPath = api + "/windows/replay";
      assert.equal((await post(page, replayPath, csrf, {case: "../portscan"})).status(), 422);
      assert.equal((await post(page, replayPath, "wrong", {case: "portscan"})).status(), 403);
      const section = page.getByTestId("showcase-replay");
      await section.waitFor();
      for (const [name, id] of [["PortScan", "portscan"], ["DoS kayıt bağlamı", "dos"], ["DDoS kayıt bağlamı", "ddos"]]) {
        const pending = page.waitForResponse(response => response.url() === replayPath && response.request().method() === "POST");
        await section.getByRole("button", {name, exact: true}).click();
        const outcome = await body(pending);
        assert.equal(outcome.source, "offline_replay");
        assert.equal(outcome.case, id);
        assert.equal(outcome.alerts, 0);
        if (id === "portscan") {
          assert.equal(outcome.schema, "agnobet-pcap-flow-v1");
          assert.ok(outcome.completed > 0 && outcome.predictions.length > 0);
          await page.getByTestId("showcase-predictions").waitFor();
        } else {
          assert.ok(outcome.windows.length > 0);
          assert.equal(outcome.predictions, undefined);
          await page.getByTestId("showcase-windows").waitFor();
        }
        proof.showcase ??= {};
        proof.showcase[id] = outcome;
      }
      await page.getByTestId("showcase-matrix").locator("summary").click();
      await section.getByText(/55\/71/).waitFor();
      const retained = await body(page.request.get(replayPath));
      assert.equal(retained.evidence.id, proof.showcase.ddos.id);
      assert.deepEqual(retained.evaluation.confusion_matrix, [[365, 0], [16, 55]]);
      if (retained.cases.ddos_friday_extended) {
        const ext = await body(post(page, replayPath, csrf, {case: "ddos_friday_extended"}));
        assert.equal(ext.source, "offline_replay");
        assert.equal(ext.alerts, 0);
        assert.equal(ext.ddosShadow.warmupWindows, 12);
        assert.equal(ext.ddosShadow.minWarmupWindows, 12);
        assert.equal(ext.ddosShadow.evaluatedWindows, 69);
        assert.equal(ext.ddosShadow.aboveThresholdCandidates, 64);
        assert.equal(ext.ddosShadow.maxScore, 5.7293);
        assert.equal(ext.ddosShadow.threshold, 3.1596);
        assert.equal(ext.ddosShadow.alertsGenerated, 0);
        assert.equal(ext.ddosShadow.incidentsGenerated, 0);
        assert.equal(ext.transitions.length, 5);
        proof.showcase.ddos_friday_extended = {
          id: ext.id,
          inputSha256: ext.input.sha256,
          warmupWindows: ext.ddosShadow.warmupWindows,
          evaluatedWindows: ext.ddosShadow.evaluatedWindows,
          aboveThresholdCandidates: ext.ddosShadow.aboveThresholdCandidates,
          maxScore: ext.ddosShadow.maxScore,
          transitions: ext.transitions.map(t => t.milestone),
        };
        pass("REPLAY-DDoS-Friday-Extended");
      }
      await shot(page, "showcase-replay");
      pass("REPLAY-PortScan-Windows-Matrix");
    }
    const catalog = await body(page.request.get(ml));
    assert.equal(catalog.models.length, 2);
    assert.ok(catalog.models.every(m => m.integrity === "verified" && Object.keys(m.files).length === 4 && m.recomputed));
    assert.equal(catalog.integration, "BLOCKED_FEATURE_SCHEMA_MISMATCH");
    for (const model of catalog.models) {
      const replays = model.recomputed.labelled_replays;
      assert.deepEqual(replays.map(r => r.case), ["benign", "negative_control", "dos", "reconnaissance"]);
      assert.deepEqual(replays.map(r => r.datasetLabel), ["Normal", "Normal", "DoS", "Reconnaissance"]);
      assert.equal(new Set(replays.map(r => r.id)).size, replays.length);
      assert.equal(new Set(replays.map(r => r.fixtureSha256)).size, replays.length);
      for (const row of replays) {
        assert.equal(row.source, "unsw_nb15_january_held_out");
        assert.equal(row.modelSha256, model.files["model.txt"]);
        assert.equal(row.testSha256, model.dataset.files.test);
        assert.match(row.fixtureSha256, /^[a-f0-9]{64}$/);
        assert.equal(row.observed, row.probability >= model.threshold ? "attack" : "benign");
        assert.equal(row.passed, row.expected === row.observed);
      }
    }
    proof.labelledReplays = catalog.models.flatMap(m => m.recomputed.labelled_replays);
    const replays = page.getByTestId("threat-labelled-replays");
    await replays.locator("summary").first().click();
    await replays.getByText(catalog.models[0].recomputed.labelled_replays[0].id, {exact: true}).waitFor();
    pass("THREAT-labelled-evidence");
    pass("ML-01", "ML-02", "ML-08", "ML-09");
    const received = page.waitForResponse(response => response.url().endsWith("/models/infer"));
    await page.getByRole("button", {name: "Tahmin çalıştır", exact: true}).click();
    const prediction = await body(received);
    assert.equal(prediction.source, "synthetic_feature_fixture");
    assert.ok(Math.abs(prediction.probability - 0.998035363458) < 1e-12);
    await page.getByTestId("model-result").waitFor();
    proof.predictions.push(prediction);
    assert.equal(prediction.cacheHit, false);
    assert.equal(prediction.inferenceStatus, "completed");
    const replayResponse = page.waitForResponse(response => response.url().endsWith("/models/infer"));
    await page.getByRole("button", {name: "Doğrulamayı Çalıştır"}).click();
    const replay = await body(replayResponse);
    assert.equal(replay.cacheHit, true);
    assert.equal(replay.probability, prediction.probability);
    assert.equal(replay.validation.passed, true);
    assert.equal(replay.validation.fixtureSha256, prediction.validation.fixtureSha256);
    await page.getByTestId("threat-validation-result").waitFor();
    await page.getByText("Model işçisi hazır", {exact: true}).waitFor();
    assert.match(await page.getByTestId("threat-validation-result").innerText(), /PASS/);
    pass("THREAT-offline-fixture");
    proof.predictions.push(replay);
    const second = await body(post(page, ml + "/infer", csrf,
      {model: "flow-csv-2026.11.1", schema: catalog.schema, sample: "unanswered_tcp"}));
    assert.equal(second.probability, 0);
    assert.equal(second.prediction, "benign");
    assert.equal(second.cacheHit, false);
    assert.equal(second.validation.passed, true);
    proof.predictions.push(second);
    assert.equal((await post(page, ml + "/infer", csrf, {model: prediction.model, schema: "packet", sample: prediction.sample})).status(), 422);
    assert.equal((await post(page, ml + "/infer", csrf, {model: prediction.model, schema: catalog.schema, sample: ["bad"]})).status(), 422);
    assert.equal((await body(page.request.get(ml + "/evidence"))).items.length, proof.predictions.length);
    pass("ML-03", "ML-04", "ML-05", "ML-06", "ML-07");
    await shot(page, "model-lab");
    await page.setViewportSize({width: 375, height: 812});
    await page.goto(origin + "/model-lab");
    await page.getByRole("button", {name: "Tahmin çalıştır", exact: true}).waitFor();
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await shot(page, "model-lab-mobile");
    await page.setViewportSize({width: 1366, height: 768});
    pass("SOC-mobile");
    await page.setViewportSize({width: 1280, height: 800});
    for (const route of ["/overview", "/live", "/model-lab", "/orbital"]) {
      await page.goto(origin + route);
      await page.getByRole("heading", {level: 1}).waitFor();
      if (route === "/model-lab") {
        await page.getByTestId("threat-labelled-replays").waitFor();
        await page.getByTestId("threat-label-outcomes").waitFor();
        await page.getByRole("heading", {name: "Model değerlendirmesi"}).waitFor();
        await page.getByRole("heading", {name: "Tehdit Doğrulama Laboratuvarı"}).scrollIntoViewIfNeeded();
        await shot(page, "tablet-threat-lab");
      }
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), route);
    }
    pass("TABLET-landscape");
    await page.setViewportSize({width: 1366, height: 768});
    if (live) await capture(page, adapter, csrf);
    await page.goto(origin + "/detections");
    await page.getByTestId("signal-open").first().click();
    await page.locator('[data-testid="signal-detail-state"][data-state="ready"]').waitFor();
    await shot(page, "detections-real");
    await page.goto(origin + "/telemetry");
    await page.getByTestId("event-open").first().click();
    await page.locator('[data-testid="event-detail"][data-state="ready"]').waitFor();
    await shot(page, "telemetry-real");
    const realIncs = await body(page.request.get(api + "/incidents?limit=25&offset=0"));
    assert.ok(realIncs.total >= 6);
    const targetIncId = realIncs.items[0].id;
    await page.goto(origin + "/incidents/" + targetIncId);
    await page.locator('[data-testid="incident-state"][data-state="ready"]').waitFor();
    await shot(page, "incident-detail-real");
    const realEv = await body(page.request.get(api + "/incidents/" + targetIncId + "/evidence"));
    assert.ok(realEv.runs.length >= 1 && realEv.sensors.length >= 1 && realEv.signals.length >= 1);
    const claimed = await body(post(page, api + "/incidents/" + targetIncId + "/assign", csrf, {expected_version: 1, assignee_id: (await body(page.request.get(api + "/auth/session"))).user.id}));
    assert.equal(claimed.version, 2);
    const note1 = await body(post(page, api + "/incidents/" + targetIncId + "/notes", csrf, {client_request_id: "qa-note-1", body: "Verified end-to-end SOC chain."}));
    assert.equal(note1.created, true);
    const note2 = await body(post(page, api + "/incidents/" + targetIncId + "/notes", csrf, {client_request_id: "qa-note-1", body: "Verified end-to-end SOC chain."}));
    assert.equal(note2.created, false);
    const sensorsResp = await body(page.request.get(api + "/sensors"));
    assert.equal(sensorsResp.items.length, 2);
    await page.goto(origin + "/sensors");
    await page.getByRole("heading", {level: 1}).waitFor();
    await shot(page, "sensors-real");
    const auditResp = await body(page.request.get(api + "/admin/audit?limit=25&offset=0"));
    assert.ok(auditResp.total >= 3);
    await page.goto(origin + "/admin/audit");
    await page.getByRole("heading", {level: 1}).waitFor();
    proof.socReal = {
      telemetryTotal: (await body(page.request.get(api + "/telemetry/summary"))).total_events,
      signalsTotal: (await body(page.request.get(api + "/detections/summary"))).total,
      incidentsTotal: realIncs.total,
      incidentChecked: targetIncId,
      sensorsCount: sensorsResp.items.length,
      auditTotal: auditResp.total,
    };
    pass("SOC-03-real-e2e", "SOC-sensors", "SOC-audit");
    await page.goto(origin + "/orbital");
    const orbData = await body(page.request.get(api + "/visualization/observations?limit=500"));
    assert.equal(orbData.geography, "unavailable");
    assert.ok(orbData.observations.length >= 100 && orbData.signals.length > 0 && orbData.incidents.length > 0);
    await page.locator('[data-testid="orbital-stage"][data-renderer="ready"]').waitFor();
    const realHosts = Number(await page.getByTestId("orbital-canvas").getAttribute("data-hosts"));
    const realEdges = Number(await page.getByTestId("orbital-canvas").getAttribute("data-edges"));
    assert.ok(realHosts > 0 && realEdges > 0);
    proof.orbital = {observations: orbData.observations.length, signals: orbData.signals.length, incidents: orbData.incidents.length, geography: orbData.geography, hosts: realHosts, edges: realEdges};
    pass("SOC-04-real-data");
    await shot(page, "orbital");
    await page.getByRole("button", {name: "İllüstratif küre", exact: true}).click();
    await page.locator('[data-testid="orbital-stage"][data-renderer="ready"]').waitFor();
    assert.equal(await page.getByTestId("orbital-canvas").getAttribute("data-hosts"), "0");
    await page.getByTestId("orbital-canvas").scrollIntoViewIfNeeded();
    await shot(page, "orbital-globe");
    pass("SOC-04-WebGL");
    proof.reliability = [];
    for (const model of ["flow-bro-2026.11.1", "flow-bro-2026.11.1", "flow-csv-2026.11.1", "flow-csv-2026.11.1"]) {
      const outcome = await body(post(page, ml + "/infer", csrf, {model, schema: "agnobet-flow-v1", sample: "http_exchange"}));
      assert.equal(outcome.validation.passed, true);
      proof.reliability.push({model, time: outcome.time, workerMs: outcome.workerMs, cacheHit: outcome.cacheHit,
        modelHash: outcome.modelSha256, fixtureHash: outcome.validation.fixtureSha256, score: outcome.probability});
      proof.predictions.push(outcome);
    }
    assert.deepEqual(proof.reliability.map(row => row.cacheHit), [false, true, false, true]);
    proof.runtime = await body(page.request.get(ml + "/runtime"));
    assert.equal(proof.runtime.state, "ready");
    proof.resources ??= {};
    proof.resources.afterWebGL = processes().processes.filter(p => p.exe?.toLowerCase().startsWith(install.toLowerCase()))
    .map(({name,rss,cpu}) => ({name,rss,cpu}));
    pass("ML-reliability-WebGL");
    assert.equal((await post(page, api + "/windows/shutdown", csrf)).status(), 204);
    await until(() => launcher.child.exitCode !== null, "local process exit");
    assert.equal(launcher.child.exitCode, 0);
    const restarted = await launch(profile);
    assert.notEqual(restarted.admin, launcher.admin);
    await page.goto(origin + "/live");
    await page.waitForURL("**/login?**");
    await login(page, "admin", restarted.admin);
    assert.equal((await status(page)).state, "idle");
    assert.equal((await body(page.request.get(ml + "/evidence"))).items.length, proof.predictions.length);
    assert.equal((await body(page.request.get(ml + "/runtime"))).state, "cold");
    await page.goto(origin + "/live");
    await page.getByRole("button", {name: "Windows adayını kapat", exact: true}).click();
    await until(() => restarted.child.exitCode !== null, "restart and exit");
    pass("SOC-07");
    assert.deepEqual(proof.pageErrors, []);
    assert.deepEqual(proof.external, []);
    proof.profileFiles = readdirSync(path.join(install, profile));
  } finally {
    await browser.close();
  }
}

run().catch(error => {
  proof.error = String(error);
  console.error(proof.error);
  process.exitCode = 1;
}).finally(() => {
  writeFileSync(path.join(log, "windows-acceptance.json"), JSON.stringify(proof, null, 2));
  for (const child of children) if (child.exitCode === null) {
    try { execFileSync("C:/Windows/System32/taskkill.exe", ["/PID", String(child.pid), "/T", "/F"], {stdio: "ignore"}); }
    catch { child.kill(); }
  }
});
