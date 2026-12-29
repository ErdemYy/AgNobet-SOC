import { expect, test } from "@playwright/test";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { openMenu, signIn, apiFetch, overflow, switchToEnglish, watchCsp } from "./helpers";

const WIDTHS = [375,768,1024,1440,1600,1920];
const PATHS = ["/overview","/telemetry","/detections","/incidents","/intelligence","/ml","/sensors","/admin/users","/admin/audit"];
const SCREENS = path.resolve("test-results/soc-screens");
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
    if (locale === "en") { await switchToEnglish(page); await expect(page.locator("html")).toHaveAttribute("lang","en"); }
    for (const path of PATHS) {
      await page.goto(path);
      await expect(page.getByRole("heading",{level:1})).toBeVisible();
      await expect(page.locator('[data-state="loading"]')).toHaveCount(0);
      await expect(page.locator('[data-soc-loading]')).toHaveCount(0,{timeout:20_000});
      await expect(page.locator('.animate-pulse')).toHaveCount(0,{timeout:20_000});
      await expect(page.getByTestId("status-pill")).toHaveAttribute("data-state","connected",{timeout:20_000});
      await expect(page.getByTestId("app-navigation")).toHaveCount(1);
      expect(await overflow(page),path).toBe(0);
      expect(await page.locator('.ak-top button, .ak-bottom a, .ak-bottom button').evaluateAll(es=>es.filter(e=>e.getClientRects().length>0).every(e=>e.getBoundingClientRect().height>=44)),path).toBe(true);
      // Exactly one entry of the whole navigation is the page that is open.
      expect(await page.evaluate(()=>new Set([...document.querySelectorAll('.ak-top [aria-current=page], .ak-menu [aria-current=page]')].map(e=>e.getAttribute('href'))).size),path).toBe(1);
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

test("the menu on a phone takes the focus, gives it back on Escape and closes when the focus leaves",async({page})=>{
  await page.setViewportSize({width:375,height:812});
  await signIn(page,"analyst","/overview");
  const toggle=await openMenu(page), menu=page.getByTestId("app-navigation");
  await expect(menu).toBeFocused();
  await page.screenshot({path:`${SCREENS}/tr-375-navigation.png`});
  await expect(page.getByTestId("nav-users")).toHaveCount(0);
  await page.keyboard.press("Escape"); await expect(menu).toBeHidden(); await expect(toggle).toBeFocused();
  await openMenu(page);
  await page.locator(".soc-content a, .soc-content button").first().focus();
  await expect(menu).toBeHidden();
  // Closed, it is out of the tab order.
  expect(await menu.locator("a, button").evaluateAll(es=>es.every(e=>e.getClientRects().length===0))).toBe(true);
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

for (const locale of ['tr','en'] as const) {
  test(`detection detail ${locale}: short viewport, keyboard, identifiers and persistent close`, async ({page}) => {
    await page.setViewportSize({width:375,height:480});
    const csp=watchCsp(page);
    await signIn(page,'analyst','/detections');
    if(locale==='en') await switchToEnglish(page);
    const opener=page.getByTestId('signal-open').first();
    await opener.click();
    const dialog=page.getByTestId('signal-detail');
    await expect(dialog.getByTestId('signal-detail-state')).toHaveAttribute('data-state','ready');
    const close=dialog.getByRole('button',{name:locale==='tr'?'Kapat':'Close',exact:false});
    await expect(close).toBeFocused();
    const evidence=dialog.locator('.soc-evidence-record').first();
    await evidence.locator('summary').focus();
    await page.keyboard.press('Enter');
    await expect(evidence).toHaveAttribute('open','');
    await expect(evidence).toContainText('SHA-256');
    await expect(evidence.locator('dd')).toHaveCount(5);
    await dialog.locator('.soc-dialog-body').evaluate(e=>{e.scrollTop=e.scrollHeight;});
    await expect(close).toBeInViewport();
    expect(await dialog.evaluate(e=>e.scrollWidth<=e.clientWidth)).toBe(true);
    await page.keyboard.press('Escape');
    await expect(dialog).toHaveCount(0);
    await expect(opener).toBeFocused();
    expect(csp).toEqual([]);
  });
}

test('fixed header is opaque and anchored records clear it',async({page})=>{
  test.setTimeout(90000);
  await signIn(page,'analyst');
  const models=(await apiFetch(page,'/api/v1/ml/models')).body as {items:{id:string}[]};
  const sensors=(await apiFetch(page,'/api/v1/sensors')).body as {items:{id:string}[]};
  expect(models.items.length).toBeGreaterThan(0);
  expect(sensors.items.length).toBeGreaterThan(0);
  for(const width of [375,768,1024,1440,1600,1920]) {
    await page.setViewportSize({width,height:812});
    for(const [route,target] of [
      ['/telemetry','events-table'],
      [`/ml/models/${models.items[0]!.id}`,'model-metrics'],
      [`/ml/models/${models.items[0]!.id}`,'model-confusion'],
      [`/sensors/${sensors.items[0]!.id}`,'sensor-detail-state'],
    ]) {
      await page.goto(route!);
      await expect(page.locator('.animate-pulse, [data-state=loading]')).toHaveCount(0);
      const element=page.getByTestId(target!);
      await element.evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));
      expect(await element.evaluate(e=>e.getBoundingClientRect().top),`${width} ${target}`).toBeGreaterThanOrEqual(64);
      expect(await page.locator('.soc-topbar').evaluate(e=>{const m=getComputedStyle(e).backgroundColor.match(/[\d.]+/g)!;return m.length<4?1:Number(m[3]);})).toBeGreaterThanOrEqual(.9);
      expect(await overflow(page)).toBe(0);
    }
  }
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.goto('/detections');
  await page.getByTestId('signal-open').first().click();
  expect(await page.getByTestId('signal-detail').evaluate(e=>parseFloat(getComputedStyle(e).animationDuration))).toBeLessThanOrEqual(0.01);
});
