import { appendFileSync } from "node:fs";
import path from "node:path";

import { expect, test as base, type Page } from "@playwright/test";

export type Role = "admin" | "analyst";
export type Lang = "tr" | "en";
export const ORIGIN = "http://127.0.0.1:47631";
/** Asks the server for constructed records: `normal`, `spread` (a sweep of addresses), `stop`, `signal`, `clock <s>`. */
export const command = (line: string) => appendFileSync(path.join(process.env.E2E_DIR!, "control.txt"), `${line}\n`);

export const PAGES = ["/live", "/live/traffic", "/live/lab", "/devices", "/threats", "/command-center", "/overview", "/telemetry", "/detections", "/incidents", "/intelligence",
  "/ml", "/sensors", "/orbital", "/model-lab", "/demo", "/admin/users", "/admin/audit", "/admin/tablet", "/welcome"] as const;

export const test = base.extend<{ role: Role; lang: Lang; seen: { posts: string[]; outside: string[]; csp: string[]; errors: string[] } }>({
  role: ["admin", { option: true }],
  lang: ["tr", { option: true }],
  storageState: async ({ role }, provide) => provide(path.join(process.env.E2E_DIR!, `${role}.json`)),
  seen: [async ({ page, context, lang }, provide) => {
    const seen = { posts: [] as string[], outside: [] as string[], csp: [] as string[], errors: [] as string[] };
    await context.addCookies([{ name: "agnobet-locale", value: lang, url: ORIGIN }]);
    context.on("request", r => {
      if (!/^(data|blob):/.test(r.url()) && !r.url().startsWith(ORIGIN)) seen.outside.push(r.url());
      if (r.method() === "POST") seen.posts.push(new URL(r.url()).pathname);
    });
    page.on("console", m => { if (/content security policy|refused to/i.test(m.text())) seen.csp.push(m.text()); });
    page.on("pageerror", e => seen.errors.push(e.message));
    await provide(seen);
    expect(seen.outside, "requests that leave this computer").toEqual([]);
    expect(seen.csp).toEqual([]);
    expect(seen.errors, "errors in the page").toEqual([]);
  }, { auto: true }],
});
export { expect };

export async function api<T = Record<string, unknown>>(page: Page, url: string, body?: unknown): Promise<{ status: number; body: T }> {
  return page.evaluate(async ({ url, body }) => {
    const res = await fetch(url, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    return { status: res.status, body: await res.json().catch(() => null) as never };
  }, { url, body });
}
type Snap = { mode: string; session: { state: string; packets: number; captureSource: string | null }; traffic: { series: { t: number; bytes: number; inboundBytes: number; outboundBytes: number }[] } };
export const snapshot = async (page: Page) => (await api<Snap>(page, "/api/v1/live/snapshot")).body;

export async function run(page: Page, line: "normal" | "spread" = "normal") {
  const state = (await snapshot(page)).session.state;
  if (state !== "running") command(line);
  await expect.poll(async () => { const s = (await snapshot(page)).session; return s.state === "running" && s.packets > 0; }, { timeout: 15_000 }).toBe(true);
}
export async function idle(page: Page) {
  const active = async () => ["starting", "running", "stopping"].includes((await snapshot(page)).session.state);
  if (await active()) command("stop");
  await expect.poll(active, { timeout: 15_000 }).toBe(false);
}
/** Everything an analysis of a recording must leave alone. Call `idle` first: a running session counts on by itself. */
export async function untouched(page: Page) {
  const all = [];
  for (const url of ["/api/v1/windows/ids/alerts?limit=200", "/api/v1/incidents", "/api/v1/ml/shadow", "/api/v1/live/snapshot"]) {
    const { status, body } = await api(page, url);
    expect(status, url).toBe(200);
    delete body.timing;   // when this answer was served
    all.push(url.endsWith("snapshot") ? { session: body.session, mode: body.mode } : body);
  }
  return JSON.stringify(all);
}
export const phase = (page: Page) => page.getByTestId("monitor");
export const settled = async (page: Page) => {
  await expect(page.locator("[data-soc-loading], .animate-pulse, [data-state=loading]")).toHaveCount(0, { timeout: 15_000 });
  await page.evaluate(() => document.fonts.ready);
};
