import {expect,test} from "@playwright/test";
import path from "node:path";
import {signIn,overflow,watchCsp,apiFetch} from "./helpers";

const screens=process.env.PHASE5C_SCREEN_DIR;
for(const locale of ["tr","en"] as const){
  test(`phase5c API certificate and mobile sections ${locale}`,async({page})=>{
    const csp=watchCsp(page);
    await signIn(page,"admin","/sensors");
    if(locale==="en"){
      await page.getByRole("button",{name:"English (EN)"}).click();
      await expect(page.getByTestId("operations-health")).toContainText("Remote ingestion disabled");
    }
    const sensorId=process.env.AGNOBET_PHASE5C_SENSOR_ID;
    if(sensorId)await page.goto(`/sensors/${sensorId}`);
    else await page.locator('[data-mode="offline_pcap"]').getByTestId("sensor-name-link").first().click();
    const panel=page.getByTestId("sensor-operations");
    await expect(panel).toHaveAttribute("data-state","ready");
    await expect(page.getByTestId("certificate-status")).toContainText(locale==="tr"?"Sertifika durumu":"Certificate status");
    for(const width of [375,768,1024,1440,1600,1920]){
      await page.setViewportSize({width,height:1000});
      await page.evaluate(()=>document.fonts.ready);
      expect(await overflow(page)).toBe(0);
      if(screens)await page.screenshot({path:path.join(screens,`${locale}-${width}-api-synthetic-certificate.png`),fullPage:true});
    }
    await page.setViewportSize({width:375,height:1000});
    const summary=panel.locator("summary").filter({hasText:locale==="tr"?"Kimlik metadata":"Identity metadata"});
    await summary.focus();await page.keyboard.press("Enter");
    await expect(summary.locator("..")).toHaveAttribute("open","");
    await page.emulateMedia({reducedMotion:"reduce"});
    if(screens)await page.screenshot({path:path.join(screens,`${locale}-375-api-expanded-reduced-motion.png`),fullPage:true});
    expect(await overflow(page)).toBe(0);expect(csp).toEqual([]);
  });
}

for(const locale of ["tr","en"] as const){
test(`phase5c unavailable dependencies and recovery remain explicit ${locale}`,async({page})=>{
  await signIn(page,"admin","/sensors");
  if(locale==="en"){await page.getByRole("button",{name:"English (EN)"}).click();await expect(page.getByTestId("operations-health")).toContainText("Remote ingestion disabled");}
  const health=page.getByTestId("operations-health");
  await expect(health).toHaveAttribute("data-state","ready");
  const real=(await apiFetch(page,"/api/v1/admin/operations")).body as Record<string,unknown>;
  expect(real.worker_readiness).toBe("not_measured");
  expect(real.backup_verification).toBe("not_measured");
  await health.locator("summary").filter({hasText:locale==="tr"?"Kurtarma özeti":"Recovery summary"}).click();
  await expect(health).toContainText(locale==="tr"?"Ölçülmedi":"Not measured");
  for(const dependency of ["redis","database","pending"]){
    const fixture=structuredClone(real) as {pipeline:{database:string;stream:Record<string,unknown>};database_bytes:number|null;storage_state:string;pending_receipts:number|null;needs_review_receipts:number|null;migration_version:string|null};
    if(dependency==="redis")fixture.pipeline.stream={reachable:false,length:null,lag:null,pending:null,consumers:null,dead_letter_length:null};
    else if(dependency==="pending"){fixture.pending_receipts=3;fixture.needs_review_receipts=2;}
    else {fixture.pipeline.database="down";fixture.database_bytes=null;fixture.storage_state="unknown";fixture.pending_receipts=null;fixture.needs_review_receipts=null;fixture.migration_version=null;}
    await page.route("**/api/v1/admin/operations",r=>r.fulfill({json:fixture}));
    await health.getByRole("button",{name:locale==="tr"?"Operasyon bilgisini yenile":"Refresh operations"}).click();
    await expect(health).toHaveAttribute("data-state","ready");
    if(dependency==="pending"){
      const recovery=health.locator("details").filter({hasText:locale==="tr"?"Kurtarma özeti":"Recovery summary"});
      await recovery.locator("summary").click();
      await expect(recovery.locator("dd").nth(1)).toBeVisible();
      await expect(recovery.locator("dd").nth(1)).toHaveText("3");
      await expect(recovery.locator("dd").nth(2)).toHaveText("2");
    }
    await page.setViewportSize({width:375,height:1000});
    expect(await overflow(page)).toBe(0);
    if(screens)await page.screenshot({path:path.join(screens,`${locale}-375-${dependency==="pending"?"pending-receipts":`${dependency}-unavailable`}-ui-fixture.png`),fullPage:true});
    await page.unroute("**/api/v1/admin/operations");
  }
});

test(`phase5c certificate warnings stay outside collapsed details ${locale}`,async({page})=>{
  await signIn(page,"admin","/sensors");
  if(locale==="en"){await page.getByRole("button",{name:"English (EN)"}).click();await expect(page.getByTestId("operations-health")).toContainText("Remote ingestion disabled");}
  await page.locator('[data-mode="offline_pcap"]').getByTestId("sensor-name-link").first().click();
  const panel=page.getByTestId("sensor-operations");await expect(panel).toHaveAttribute("data-state","ready");
  const sensor=await page.evaluate(()=>location.pathname.split("/").pop());
  const original=(await apiFetch(page,`/api/v1/sensors/${sensor}/operations`)).body as Record<string,unknown>;
  const time="2026-11-18T00:00:00Z";
  for(const state of ["expired","revoked","not_verified","unknown"]){
    const credential={id:"01234567-89ab-4cde-8123-456789abcdef",expires_at:time,revoked_at:state==="revoked"?time:null,authenticated_at:state==="not_verified"?null:time,certificate_expires_at:time};
    const verified=state!=="not_verified"&&state!=="unknown";
    const fixture={...original,credential,certificate:{state,expires_at:verified?time:null,remaining_seconds:verified?-1:null,warning_seconds:86400}};
    await page.route("**/api/v1/sensors/*/operations",r=>r.fulfill({json:fixture}));
    await panel.getByRole("button",{name:locale==="tr"?"Operasyon bilgisini yenile":"Refresh operations"}).click();
    await expect(panel).toHaveAttribute("data-state","ready");
    if(state!=="unknown")await expect(panel.getByText(locale==="tr"?"Sertifikanın incelenmesi gerekiyor.":"The certificate requires attention.",{exact:false})).toBeVisible();
    await page.setViewportSize({width:375,height:1000});
    expect(await overflow(page)).toBe(0);
    if(screens)await page.screenshot({path:path.join(screens,`${locale}-375-certificate-${state}-ui-fixture.png`),fullPage:true});
    await page.unroute("**/api/v1/sensors/*/operations");
  }
});

}
