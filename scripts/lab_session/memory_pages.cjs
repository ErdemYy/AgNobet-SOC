// Opens the main pages one after another, twice, and counts what the page asks for. Prints one JSON object.
const { chromium } = require("../../apps/web/node_modules/@playwright/test");
const O = "http://127.0.0.1:47631", pages = process.argv.slice(2);
(async () => {
  const b = await chromium.launch({ channel: "msedge" });
  const c = await b.newContext({ baseURL: O, extraHTTPHeaders: { Origin: O }, viewport: { width: 1440, height: 900 } });
  const r = await c.request.post("/api/v1/auth/login", { data: { username: "admin", password: process.env.AGNOBET_ADMIN } });
  if (!r.ok()) throw Error(`login ${r.status()}`);
  const p = await c.newPage(), cdp = await c.newCDPSession(p), out = { pages: {}, errors: [], js: 0 };
  p.on("pageerror", e => out.errors.push(e.message.slice(0, 200)));
  await cdp.send("Performance.enable");
  let asked = [], bytes = 0;
  p.on("request", q => { if (q.url().includes("/api/")) asked.push(new URL(q.url()).pathname); });
  p.on("response", async q => { if (/\.js(\?|$)/.test(q.url())) bytes += Number(q.headers()["content-length"] || 0) || (await q.body().catch(() => "")).length; });
  for (const round of [1, 2]) for (const path of pages) {
    asked = []; bytes = 0; const t = Date.now();
    await p.goto(`${O}/${path}`, { waitUntil: "load" }); const load = Date.now() - t;
    await p.waitForTimeout(3500);
    const m = Object.fromEntries((await cdp.send("Performance.getMetrics")).metrics.map(x => [x.name, x.value]));
    const count = {}; for (const a of asked) count[a] = (count[a] || 0) + 1;
    out.pages[`${path} ${round}`] = { loadMs: load, requests: asked.length, repeated: Object.fromEntries(Object.entries(count).filter(([, n]) => n > 1)), scriptKiB: Math.round(bytes / 1024),
      heapMiB: Math.round(m.JSHeapUsedSize / 2 ** 20 * 10) / 10, taskSeconds: Math.round(m.TaskDuration * 100) / 100, nodes: m.Nodes, listeners: m.JSEventListeners };
  }
  console.log(JSON.stringify(out)); await b.close();
})().catch(e => { console.error(e); process.exit(1); });
