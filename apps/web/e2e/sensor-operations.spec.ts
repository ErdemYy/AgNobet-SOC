import {expect,test} from "@playwright/test";
import {signIn,overflow,watchCsp,apiFetch,uniqueName} from "./helpers";

for(const locale of ["tr","en"] as const)for(const width of [375,768,1024,1440,1600,1920]) {
  test(`sensor operations ${locale} ${width}`,async({page})=>{
    await page.setViewportSize({width,height:1000});const csp=watchCsp(page);
    await signIn(page,"admin","/sensors");
    if(locale==="en")await page.getByRole("button",{name:"English (EN)"}).click();
    await expect(page.getByTestId("operations-health")).toHaveAttribute("data-state","ready");
    await expect(page.getByTestId("operations-health")).toContainText(locale==="tr"?"Uzak alım kapalı":"Remote ingestion disabled");
    expect(await overflow(page)).toBe(0);
    await page.locator('[data-mode="offline_pcap"]').getByTestId("sensor-name-link").first().click();
    await expect(page.getByTestId("sensor-operations")).toHaveAttribute("data-state","ready");
    await expect(page.getByTestId("sensor-trust-state")).toContainText(locale==="tr"?"Yerel / çevrimdışı":"Local / offline");
    await expect(page.getByTestId("sensor-operations")).toContainText(locale==="tr"?"Ölçülmüyor":"Not measured");
    expect(await overflow(page)).toBe(0);expect(csp).toEqual([]);
  });
}

test("admin preparation approval and revocation remain distinct from onboarding",async({page})=>{
  await signIn(page,"admin","/sensors");
  const session=(await apiFetch(page,"/api/v1/auth/session")).body as {csrf_token:string};
  const result=await page.evaluate(async ({name,csrf})=>{
    const response=await fetch("/api/v1/admin/sensors",{method:"POST",headers:{"Content-Type":"application/json","X-CSRF-Token":csrf},body:JSON.stringify({name,kind:"zeek",mode:"remote"})});
    return {status:response.status,body:await response.json() as {id:string}};
  },{name:uniqueName("trust"),csrf:session.csrf_token});
  expect(result.status).toBe(201);const sensor=result.body as {id:string};
  await page.goto(`/sensors/${sensor.id}`);
  const operations=page.getByTestId("sensor-operations");await expect(operations).toHaveAttribute("data-state","ready");
  await page.getByLabel("Sertifika parmak izi (SHA-256)",{exact:true}).fill("a".repeat(64));
  await page.getByRole("button",{name:"Parmak izini hazırla",exact:true}).click();
  await expect(page.getByTestId("sensor-trust-confirm")).toBeVisible();
  await page.getByTestId("sensor-trust-confirm").getByRole("button",{name:"Onayla",exact:true}).click();
  await expect(page.getByTestId("sensor-trust-state")).toHaveText("Onay bekliyor");
  await page.getByRole("button",{name:"Hazırlığı onayla",exact:true}).focus();await page.keyboard.press("Enter");
  await page.getByTestId("sensor-trust-confirm").getByRole("button",{name:"Onayla",exact:true}).click();
  await expect(page.getByTestId("sensor-trust-state")).toHaveText("Hazırlık onaylı");
  await expect(operations).toContainText("Uzak alım kapalı");
  await page.getByRole("button",{name:"Kimlik hazırlığını iptal et",exact:true}).click();
  await page.getByTestId("sensor-trust-confirm").getByRole("button",{name:"Onayla",exact:true}).click();
  await expect(page.getByTestId("sensor-trust-state")).toHaveText("İptal edilmiş");
  expect(await overflow(page)).toBe(0);
});

test("analyst cannot see operational administration",async({page})=>{
  await signIn(page,"analyst","/sensors");
  await expect(page.getByTestId("operations-health")).toHaveCount(0);
  await page.locator('[data-mode="offline_pcap"]').getByTestId("sensor-name-link").first().click();
  await expect(page.getByTestId("sensor-operations")).toHaveAttribute("data-state","ready");
  await expect(page.getByRole("button",{name:"Parmak izini hazırla",exact:true})).toHaveCount(0);
});

test("mobile registry persists edits and separates empty evidence", async ({ page }) => {
  await page.setViewportSize({width:390,height:844});
  await signIn(page,"admin","/sensors");
  const name=uniqueName("registry");
  await page.getByTestId("sensor-name").fill(name);
  await page.getByTestId("sensor-kind").selectOption("zeek");
  await page.getByTestId("sensor-submit").click();
  await expect(page.getByTestId("sensor-form-saved")).toContainText(name);
  await page.getByTestId("sensor-search").fill(name);
  const row=page.getByTestId("sensor-row");
  await expect(row).toHaveCount(1);
  await expect(row.getByTestId("sensor-row-heartbeat")).toContainText("Ölçülmüyor");
  await row.getByTestId("sensor-name-link").click();
  await expect(page.getByTestId("sensor-evidence-link")).toHaveCount(0);
  await page.getByTestId("sensor-edit").click();
  await page.getByTestId("sensor-edit-form").getByRole("textbox",{name:/Açıklama/}).fill("Lab gözlem kaydı");
  await page.getByTestId("sensor-enabled").click();
  await page.getByTestId("sensor-submit").click();
  await expect(page.getByTestId("sensor-status")).toHaveAttribute("data-value","disabled");
  const persisted = await apiFetch(page,`/api/v1${new URL(page.url()).pathname}`);
  expect(persisted.status).toBe(200);
  expect(persisted.body).toMatchObject({name,description:"Lab gözlem kaydı",enabled:false});
  expect(await overflow(page)).toBe(0);
});

test("sensor evidence opens Orbital with the persisted sensor scope", async ({ page }) => {
  await page.setViewportSize({ width:1440,height:900 });
  await signIn(page,"analyst","/sensors");
  await page.locator('[data-mode="offline_pcap"]').getByTestId("sensor-name-link").first().click();
  await expect(page).toHaveURL(/\/sensors\/[0-9a-f-]{36}$/);
  const sensor = new URL(page.url()).pathname.split("/").at(-1);
  await expect(page.getByTestId("sensor-evidence-link")).toHaveAttribute("href",`/orbital?sensor=${sensor}`);
  const response = page.waitForResponse(r =>
    new URL(r.url()).pathname === "/api/v1/visualization/observations"
    && new URL(r.url()).searchParams.get("sensor_id") === sensor
  );
  await page.getByTestId("sensor-evidence-link").click();
  const data = await (await response).json() as { observations: {sensor_id:string}[] };
  expect(data.observations.length).toBeGreaterThan(0);
  expect(data.observations.every(row => row.sensor_id === sensor)).toBe(true);
  await expect(page.getByTestId("orbital-view")).toHaveAttribute("data-state","ready");
});

test("operations errors and empty inventory remain explicit",async({page})=>{
  await page.setViewportSize({width:375,height:1000});
  await signIn(page,"admin","/sensors");
  await page.route("**/api/v1/admin/operations",r=>r.abort());
  await page.getByTestId("operations-health").getByRole("button",{name:"Operasyon bilgisini yenile"}).click();
  await expect(page.getByTestId("operations-health")).toHaveAttribute("data-state","error");
  await page.unroute("**/api/v1/admin/operations");
  const health=(await apiFetch(page,"/api/v1/admin/operations")).body as {pipeline:{stream:Record<string,unknown>}};
  health.pipeline.stream={reachable:false,length:null,lag:null,pending:null,consumers:null,dead_letter_length:null};
  await page.route("**/api/v1/admin/operations",r=>r.fulfill({json:health}));
  await page.getByTestId("operations-health").getByRole("button",{name:"Operasyon bilgisini yenile"}).click();
  await expect(page.getByTestId("operations-health")).toContainText("Redis kuyruğuna ulaşılamıyor");
  await page.getByTestId("operations-health").scrollIntoViewIfNeeded();
  await page.screenshot({path:"test-results/phase5a-redis-unavailable-ui-fixture.png"});
  await page.route("**/api/v1/sensors",r=>r.fulfill({json:{items:[],active_window_minutes:15}}));
  await page.getByTestId("sensors-refresh").click();await expect(page.getByTestId("sensors-empty")).toBeVisible();
});

test("retention preview cannot delete evidence",async({page})=>{
  await signIn(page,"admin","/sensors");
  const section=page.getByTestId("operations-health");await expect(section).toHaveAttribute("data-state","ready");
  await section.locator("summary").filter({hasText:"Saklama politikası"}).click();await section.getByRole("button",{name:"Dry-run çalıştır"}).click();
  await expect(section).toContainText("Silme yetkisi verilmedi");
});
