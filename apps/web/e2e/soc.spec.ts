import { expect, test } from "@playwright/test";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { signIn, apiFetch, overflow, watchCsp } from "./helpers";

const WIDTHS = [375,768,1024,1440,1600,1920];
const PATHS = ["/overview","/telemetry","/detections","/incidents","/intelligence","/ml","/sensors","/admin/users","/admin/audit"];
const SCREENS = path.resolve("../../docs/reports/phase-4b-screens/after");
mkdirSync(SCREENS,{recursive:true});

test("overview is protected before rendering", async ({page}) => {
  await page.goto("/overview");
  await expect(page).toHaveURL(/\/login\?next=%2Foverview$/);
});

for (const locale of ["tr","en"] as const) for (const width of WIDTHS) {
  test(`SOC ${locale} ${width}: every module, one navigation, no wrapping or overflow`, async ({page}) => {
    test.setTimeout(120_000);
    await page.setViewportSize({width,height:1000});
    const csp = watchCsp(page);
    await signIn(page,"admin","/overview");
    if (locale === "en") { await page.getByRole("button",{name:"English (EN)"}).click(); await expect(page.locator("html")).toHaveAttribute("lang","en"); }
    for (const path of PATHS) {
      await page.goto(path);
      await expect(page.getByRole("heading",{level:1})).toBeVisible();
      await expect(page.locator('[data-state="loading"]')).toHaveCount(0);
      await expect(page.locator('[data-soc-loading]')).toHaveCount(0,{timeout:20_000});
      await expect(page.locator('.animate-pulse')).toHaveCount(0,{timeout:20_000});
      await expect(page.getByTestId("status-pill")).toHaveAttribute("data-state","connected",{timeout:20_000});
      await expect(page.getByTestId("app-navigation")).toHaveCount(1);
      expect(await overflow(page),path).toBe(0);
      if (width >= 1024) {
        const bounds = await page.locator('.soc-nav-link span:first-of-type').evaluateAll(es=>es.map(e=>({height:e.getBoundingClientRect().height,line:parseFloat(getComputedStyle(e).lineHeight)})));
        expect(bounds.every(b=>b.height<=b.line+1),path).toBe(true);
        expect(await page.locator('.soc-nav-link, [data-testid=logout]').evaluateAll(es=>es.every(e=>e.scrollWidth<=e.clientWidth)),path).toBe(true);
        await expect(page.locator('.soc-nav-link[aria-current=page]')).toHaveCount(1);
        await expect(page.getByTestId("logout")).toBeVisible();
      }
      if (width === 375 || width === 1600 || path === "/overview") {
        await page.screenshot({path: `${SCREENS}/${locale}-${width}-${path.slice(1).replaceAll("/","-")}.png`});
      }
    }
    await page.goto("/overview");
    const summary = (await apiFetch(page,"/api/v1/incidents/summary")).body as {open:number};
    await expect(page.getByTestId("overview-incidents")).toHaveText(summary.open.toLocaleString(locale));
    await expect(page.getByTestId("soc-overview")).toContainText(locale === "tr" ? "Aktif model yok" : "No active model");
    expect(csp).toEqual([]);
  });
}

test("mobile navigation traps focus, locks background and restores focus on Escape",async({page})=>{
  await page.setViewportSize({width:375,height:812});
  await signIn(page,"analyst","/overview");
  const toggle=page.getByRole("button",{name:"Menüyü aç"});
  await toggle.click();
  const dialog=page.getByRole("dialog",{name:"Ana gezinme"});
  await expect(dialog).toBeVisible();
  await page.screenshot({path:`${SCREENS}/tr-375-navigation.png`});
  await expect(page.getByTestId("nav-users")).toHaveCount(0);
  expect(await page.locator(".soc-content").evaluate(e=>(e as HTMLElement).inert)).toBe(true);
  const links=dialog.locator('a[href],button:not([disabled])');
  await links.first().focus(); await page.keyboard.press("Shift+Tab"); await expect(links.last()).toBeFocused();
  await page.keyboard.press("Tab"); await expect(links.first()).toBeFocused();
  await page.keyboard.press("Escape"); await expect(dialog).toHaveCount(0); await expect(toggle).toBeFocused();
  expect(await page.locator(".soc-content").evaluate(e=>(e as HTMLElement).inert)).toBe(false);
});

test("capture investigation, evidence drawer and research detail from real API records",async({page})=>{
  test.setTimeout(120_000);
  await signIn(page,"admin");
  const incidents=(await apiFetch(page,"/api/v1/incidents?limit=1")).body as {items:{id:string}[]};
  expect(incidents.items.length).toBeGreaterThan(0);
  for(const width of [375,1600]) {
    await page.setViewportSize({width,height:width===375?812:1000});
    await page.goto(`/incidents/${incidents.items[0]!.id}`);
    await expect(page.getByTestId("incident-state")).toHaveAttribute("data-state","ready");
    expect(await overflow(page)).toBe(0);
    await page.screenshot({path:`${SCREENS}/tr-${width}-incident-detail.png`});
    await page.goto("/telemetry");
    await page.getByTestId("event-open").first().click();
    await expect(page.getByTestId("event-detail")).toHaveAttribute("data-state","ready");
    await page.screenshot({path:`${SCREENS}/tr-${width}-telemetry-drawer.png`});
    await page.keyboard.press("Escape");
    await page.goto("/ml#models");
    await expect(page.getByTestId("ml-panel")).toHaveAttribute("data-panel","models");
    await expect(page.locator('.animate-pulse')).toHaveCount(0);
    await page.screenshot({path:`${SCREENS}/tr-${width}-ml-registry.png`});
  }
});
