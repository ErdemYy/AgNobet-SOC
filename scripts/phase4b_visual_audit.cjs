/* Read-only visual audit against a running isolated test stack.
 * node scripts/phase4b_visual_audit.cjs <git-ignored e2e account state>
 * Never writes credentials, cookies or API response bodies to the report.
 */
const { chromium, expect } = require("../apps/web/node_modules/@playwright/test");
const fs = require("node:fs");
const path = require("node:path");

async function main() {
  if (!process.argv[2]) throw new Error("A git-ignored ephemeral account state file is required.");
  const account = JSON.parse(fs.readFileSync(process.argv[2], "utf8")).accounts.analyst;
  const origin = "http://127.0.0.1:3000";
  const output = path.resolve("docs/reports/phase-4b-screens/final");
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const context = await browser.newContext({ viewport: { width: 1600, height: 1000 } });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  try {
    const login = await context.request.post(`${origin}/api/v1/auth/login`, {
      headers: { Origin: origin }, data: { username: account.username, password: account.password },
    });
    if (!login.ok()) throw new Error(`Ephemeral login failed: ${login.status()}`);
    const session = await login.json();
    const read = async endpoint => {
      const r = await context.request.get(`${origin}/api/v1/${endpoint}`);
      if (!r.ok()) throw new Error(`Read failed: ${endpoint.split("?")[0]} (${r.status()})`);
      return r.json();
    };
    const incidents = await read("incidents?limit=1");
    const models = await read("ml/models");
    const sensors = await read("sensors");
    if (sensors.items.length !== 2 || sensors.items.some(s => s.mode !== 'offline_pcap')) throw new Error('Demo requires exactly the two safely seeded local laboratory sensors.');
    async function ready(route) {
      await page.goto(`${origin}${route}`);
      await expect(page.locator(".animate-pulse, [data-soc-loading], [data-state=loading]")).toHaveCount(0, {timeout: 20000});
      await expect(page.getByTestId("status-pill")).toHaveAttribute("data-state", "connected", {timeout: 20000});
    }
    async function capture(name, target) {
      if (target) {
        await page.getByTestId(target).evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));
        const top = await page.getByTestId(target).evaluate(e=>e.getBoundingClientRect().top);
        if (top < 64) throw new Error(`${name}: anchored content is behind the header`);
      }
      await page.screenshot({path: path.join(output, name + ".png")});
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      if (overflow) throw new Error(`${name}: ${overflow}px body overflow`);
    }
    for (const width of [375,768,1600]) {
      await page.setViewportSize({width,height:width === 375 ? 812 : 1000});
      await ready("/overview");
      await capture(`tr-${width}-overview`);
      if (width === 375) {
        await page.getByRole('button',{name:'Menüyü aç'}).click();
        await capture('tr-375-navigation');
        await page.keyboard.press('Escape');
      }
      await ready("/telemetry");
      await capture(`tr-${width}-telemetry`);
      await capture(`tr-${width}-telemetry-records`, "events-table");
      await ready("/detections");
      await page.getByTestId("signal-open").first().click();
      await expect(page.getByTestId("signal-detail-state")).toHaveAttribute("data-state", "ready");
      await capture(`tr-${width}-signal-detail`);
      await page.keyboard.press("Escape");
      if (incidents.items.length) {
        await ready('/incidents');
        await capture(`tr-${width}-incidents`);
        await ready(`/incidents/${incidents.items[0].id}`);
        await capture(`tr-${width}-investigation-workspace`, "risk-breakdown");
        await capture(`tr-${width}-investigation-timeline`, "incident-timeline");
      }
      if (models.items.length) {
        await ready(`/ml/models/${models.items[0].id}`);
        await capture(`tr-${width}-model-metrics`, "model-metrics");
        await capture(`tr-${width}-model-confusion`, "model-confusion");
      }
      if (sensors.items.length) {
        await ready('/sensors');
        await capture(`tr-${width}-sensors`);
        await ready(`/sensors/${sensors.items[0].id}`);
        await capture(`tr-${width}-sensor-detail`);
      }
    }
    const cdp = await context.newCDPSession(page);
    await cdp.send("Performance.enable");
    await page.setViewportSize({width:1600,height:1000});
    await ready("/overview");
    const metrics = async () => Object.fromEntries((await cdp.send("Performance.getMetrics")).metrics.map(m => [m.name,m.value]));
    const start = await metrics();
    await page.waitForTimeout(5000);
    const end = await metrics();
    const performance = {
      browser: browser.version(), viewport: "1600x1000", idle_sample_seconds: 5,
      main_thread_ms: Math.round((end.TaskDuration-start.TaskDuration)*1000),
      layouts: end.LayoutCount-start.LayoutCount, js_heap_mib: +(end.JSHeapUsedSize/1048576).toFixed(2),
      page_errors: errors.length,
    };
    await page.emulateMedia({reducedMotion:"reduce"});
    await capture("tr-1600-overview-reduced-motion");
    await page.getByRole('button',{name:'English (EN)'}).click();
    for (const width of [375,768,1600]) {
      await page.setViewportSize({width,height:width === 375 ? 812 : 1000});
      await ready('/overview');
      await capture(`en-${width}-overview`);
    }
    fs.writeFileSync("docs/reports/phase-4b-performance.json", JSON.stringify(performance,null,2)+"\n");
    console.log(JSON.stringify(performance));
    await context.request.post(`${origin}/api/v1/auth/logout`, {headers:{Origin:origin,"X-CSRF-Token":session.csrf_token}});
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e.message); process.exitCode = 1; });
