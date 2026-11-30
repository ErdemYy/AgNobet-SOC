import {expect,test} from "@playwright/test";
import {apiFetch,signIn,overflow,watchCsp} from "./helpers";
import {buildGraph,type EvidencePage} from "../src/lib/orbital";

test('orbital is protected and topology is never public',async({page})=>{
  await page.goto('/orbital');await expect(page).toHaveURL(/\/login\?next=%2Forbital$/);
  expect((await page.request.get('/api/v1/visualization/observations')).status()).toBe(401);
});
for(const locale of ['tr','en'] as const) for(const width of [375,390,768,1024,1440,1600,1920]) {
  test(`orbital ${locale} ${width}: grounded scene and accessible selection`,async({page},info)=>{
    test.setTimeout(60000);await page.setViewportSize({width,height:1000});
    const csp=watchCsp(page);await signIn(page,'analyst','/orbital');
    if(locale==='en')await page.getByRole('button',{name:'English (EN)'}).click();
    await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
    await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','ready');
    const response=(await apiFetch(page,'/api/v1/visualization/observations?limit=500')).body as EvidencePage;
    const graph=buildGraph(response);
    await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-hosts',String(graph.nodes.length));
    expect(graph.nodes.length).toBeGreaterThan(0);expect(response.geography).toBe('unavailable');
    if(width===1600) {
      const canvas=page.getByTestId('orbital-canvas');await canvas.scrollIntoViewIfNeeded();
      const label=page.locator('.orb-node-label:not([hidden])').first();const ip=await label.textContent();
      const point=await label.evaluate(e=>({x:Number(e.dataset.x),y:Number(e.dataset.y)}));
      const rect=await canvas.boundingBox();expect(rect).not.toBeNull();
      await page.mouse.move(rect!.x+point.x,rect!.y+point.y);
      await expect(canvas).toHaveAttribute('title',new RegExp(ip!.replaceAll('.','\\.')));
      await page.mouse.click(rect!.x+point.x,rect!.y+point.y);
      await expect(page.getByTestId('orbital-selection')).toContainText(ip!);
    }
    await page.locator('.orb-access').first().locator('summary').click();
    await page.locator('.orb-node-list button').first().click();
    await expect(page.getByTestId('orbital-selection')).toContainText(graph.nodes[0]!.ip);
    expect(await overflow(page)).toBe(0);
    await page.getByTestId('orbital-stage').scrollIntoViewIfNeeded();
    await page.screenshot({path:info.outputPath(`orbital-${locale}-${width}.png`)});
    await page.getByRole('button',{name:locale==='tr'?'İllüstratif küre':'Illustrative globe',exact:true}).click();
    await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-hosts','0');
    await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-edges','0');
    await expect(page.locator('.orb-stage-caption')).toContainText(locale==='tr'?'konumlandırılmaz':'never placed');
    expect(csp).toEqual([]);
  });
}
test('filters, incident membership, evidence and static fallback retain traceability',async({page},info)=>{
  test.setTimeout(60000);await signIn(page,'analyst','/orbital');
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  await page.getByRole('button',{name:'Olay incelemesi',exact:true}).click();
  await page.getByRole('combobox',{name:'İnceleme vakası',exact:true}).selectOption({index:1});
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  const incident=await page.getByRole('combobox',{name:'İnceleme vakası',exact:true}).inputValue();
  await expect(page).toHaveURL(new RegExp(`incident=${incident}`));
  await page.reload();
  await expect(page.getByTestId('orbital-case-link')).toHaveAttribute('href',`/incidents/${incident}`);
  const r=(await apiFetch(page,`/api/v1/visualization/observations?incident_id=${incident}&limit=500`)).body as EvidencePage;
  expect(r.incidents.some(i=>i.id===incident)).toBe(true);
  await page.locator('.orb-access').first().locator('summary').click();
  await page.locator('.orb-node-list button').first().click();
  const evidence=page.locator('.orb-evidence li').first();
  const observation=(await evidence.locator('code').first().textContent())!.trim();
  await evidence.locator('button').click();await expect(page.getByTestId('event-detail')).toHaveAttribute('data-state','ready');
  await page.getByTestId('event-telemetry-link').click();
  await expect(page).toHaveURL(new RegExp(`/telemetry\\?event=${observation}$`));
  await page.reload();
  await expect(page.getByTestId('event-detail')).toHaveAttribute('data-state','ready');
  await expect(page.getByTestId('detail-source')).toBeVisible();
  await page.goBack();
  await expect(page.getByTestId('orbital-case-link')).toHaveAttribute('href',`/incidents/${incident}`);
  await page.getByRole('combobox',{name:'Uç veya ilişki seçin',exact:true}).selectOption({index:1});
  const chosen=await page.getByRole('combobox',{name:'Uç veya ilişki seçin',exact:true}).inputValue();
  await page.getByRole('button',{name:'Ağ topolojisi',exact:true}).click();
  await page.getByRole('button',{name:'Olay incelemesi',exact:true}).click();
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  await expect(page.getByRole('combobox',{name:'İnceleme vakası',exact:true})).toHaveValue(incident);
  await expect(page.getByRole('combobox',{name:'Uç veya ilişki seçin',exact:true})).toHaveValue(chosen);
  await page.getByRole('button',{name:'Statik görünüm',exact:true}).click();
  await expect(page.getByTestId('orbital-canvas')).toHaveCount(0);
  await expect(page.getByTestId('orbital-static')).toBeVisible();
  await page.setViewportSize({width:390,height:850});
  await page.getByTestId('orbital-stage').scrollIntoViewIfNeeded();
  await page.screenshot({path:info.outputPath('orbital-case-static-390.png')});
  await page.getByRole('combobox',{name:'Protokol',exact:true}).selectOption('icmp');await page.getByRole('button',{name:'Uygula',exact:true}).click();
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  await expect(page).toHaveURL(new RegExp(`incident=${incident}.*protocol=icmp`));
  await expect(page.locator('.orb-empty')).toContainText('gözlem yok');
});
test('context loss, retry, reduced motion and leaving the route release the scene',async({page})=>{
  await page.addInitScript(()=>{document.addEventListener('agnobet:orbital-disposed',e=>{const w=window as unknown as {orbitalDisposals:unknown[]};(w.orbitalDisposals??=[]).push((e as CustomEvent).detail);});});
  await page.emulateMedia({reducedMotion:'reduce'});await signIn(page,'analyst','/orbital');
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-hosts',/^[1-9]\d*$/);
  await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-frames',/^[1-9]\d*$/);
  await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','ready');
  const canvas=page.getByTestId('orbital-canvas');
  const loseContext=()=>canvas.evaluate(e=>{
    const target=e as HTMLCanvasElement & {lossExtension?:WEBGL_lose_context};
    const extension=target.getContext('webgl2')?.getExtension('WEBGL_lose_context');
    if(!extension)throw new Error('Context-loss extension unavailable');
    target.lossExtension=extension;
    extension.loseContext();
  });
  await loseContext();
  await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','static');
  await canvas.evaluate(e=>(e as HTMLCanvasElement & {lossExtension?:WEBGL_lose_context}).lossExtension!.restoreContext());
  await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','ready');
  await loseContext();
  await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','static');
  await page.getByRole('button',{name:'3B yeniden dene',exact:true}).click();
  await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','ready');
  await page.locator('.orb-advanced summary').click();
  await page.getByRole('button',{name:'Sağa döndür',exact:true}).focus();await page.keyboard.press('Enter');
  if(await page.evaluate(()=>document.fullscreenEnabled)) {
    await page.getByRole('button',{name:'Tam ekran',exact:true}).click();
    await expect.poll(()=>page.evaluate(()=>!!document.fullscreenElement)).toBe(true);
    await page.getByRole('button',{name:'Tam ekrandan çık',exact:true}).click();
    await expect.poll(()=>page.evaluate(()=>!!document.fullscreenElement)).toBe(false);
  }
  await page.getByTestId('nav-telemetry').click();await expect(page.getByTestId('orbital-canvas')).toHaveCount(0);
  const disposals=await page.evaluate(()=>(window as unknown as {orbitalDisposals:{resources:number;geometries:number;textures:number}[]}).orbitalDisposals);
  expect(disposals.length).toBeGreaterThan(0);expect(disposals.every(d=>d.resources>0&&d.geometries===0&&d.textures===0)).toBe(true);
});

test('camera responds to pointer orbit, wheel zoom, right-button pan and touch orbit',async({page})=>{
  await page.setViewportSize({width:1440,height:900});
  await page.emulateMedia({reducedMotion:'reduce'});
  await signIn(page,'analyst','/orbital');
  const canvas=page.getByTestId('orbital-canvas');
  await expect(canvas).toHaveAttribute('data-hosts',/^[1-9]\d*$/);
  await expect(canvas).toHaveAttribute('data-frames',/^[1-9]\d*$/);
  await canvas.scrollIntoViewIfNeeded();
  const bounds=(await canvas.boundingBox())!;
  const x=bounds.x+bounds.width/2,y=bounds.y+bounds.height/2;
  const initial=await canvas.getAttribute('data-camera');
  await page.mouse.move(x,y);await page.mouse.down();
  await page.mouse.move(x+90,y-24,{steps:10});await page.mouse.up();
  await expect(canvas).not.toHaveAttribute('data-camera',initial!);
  const orbited=await canvas.getAttribute('data-camera');
  await page.mouse.wheel(0,-220);
  await expect(canvas).not.toHaveAttribute('data-camera',orbited!);
  await page.mouse.down({button:'right'});
  await page.mouse.move(x+42,y+25,{steps:10});await page.mouse.up({button:'right'});
  await expect(canvas).not.toHaveAttribute('data-target','0.000,0.000,0.000');
  await expect(canvas).toHaveAttribute('data-selected','');

  await page.setViewportSize({width:390,height:850});
  await canvas.scrollIntoViewIfNeeded();
  const mobile=(await canvas.boundingBox())!;
  const tx=mobile.x+mobile.width/2,ty=mobile.y+mobile.height/2;
  const cdp=await page.context().newCDPSession(page);
  const panned=await canvas.getAttribute('data-camera');
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:tx,y:ty}]});
  await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:tx+65,y:ty-28}]});
  await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  await expect(canvas).not.toHaveAttribute('data-camera',panned!);
  await expect(canvas).toHaveAttribute('data-selected','');
  await page.emulateMedia({reducedMotion:'no-preference'});
  await expect(canvas).toHaveAttribute('data-reduced','false');
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:tx,y:ty}]});
  await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:tx-60,y:ty+24}]});
  await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  await expect.poll(()=>canvas.evaluate(async e=>{
    const target=e as HTMLCanvasElement;
    const before=Number(target.dataset.frames);
    await new Promise(resolve=>setTimeout(resolve,350));
    return Number(target.dataset.frames)-before;
  })).toBe(0);
});

for(const locale of ['tr','en'] as const) for(const width of [375,1600]) {
  test(`polished exploration ${locale} ${width}: labels, context, edges and keyboard`,async({page})=>{
    await page.setViewportSize({width,height:1000});await page.emulateMedia({reducedMotion:'reduce'});
    const csp=watchCsp(page);await signIn(page,'analyst','/orbital');
    if(locale==='en')await page.getByRole('button',{name:'English (EN)'}).click();
    await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
    const canvas=page.getByTestId('orbital-canvas');await expect(canvas).toHaveAttribute('data-frames',/^[1-9]\d*$/);
    await expect(canvas).toHaveAttribute('data-reduced','true');
    await expect(page.locator('html')).toHaveAttribute('lang',locale);
    await expect(canvas).toHaveAttribute('data-visible-labels',/^[1-6]$/);
    await page.evaluate(async()=>{
      await document.fonts.ready;
      await new Promise<void>(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())));
    });
    const rects=await page.locator('.orb-node-label:not([hidden])').evaluateAll(es=>es.map(e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height};}));
    expect(rects.length).toBeLessThanOrEqual(width===375?3:6);expect(rects.length).toBeGreaterThan(0);
    for(let i=0;i<rects.length;i++)for(let j=i+1;j<rects.length;j++){const a=rects[i]!,b=rects[j]!;expect(a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y).toBe(false);}
    const home=page.getByRole('button',{name:locale==='tr'?'Kamerayı sıfırla':'Reset camera',exact:true});
    expect(await page.locator('.orb-advanced summary').evaluate(e=>e.getBoundingClientRect().height)).toBeGreaterThanOrEqual(44);
    await home.focus();await expect(page.locator('.orb-tool:focus-within .orb-tooltip')).toBeVisible();
    const before=await canvas.getAttribute('data-camera');await page.getByRole('button',{name:locale==='tr'?'Yakınlaş':'Zoom in',exact:true}).click();
    await expect(canvas).not.toHaveAttribute('data-camera',before!);
    const camera=await canvas.getAttribute('data-camera');
    const picker=page.getByRole('combobox',{name:locale==='tr'?'Uç veya ilişki seçin':'Choose a host or relationship',exact:true});
    await picker.selectOption({index:1});const selected=await picker.inputValue();
    await expect(page.getByTestId('orbital-selection')).not.toContainText(locale==='tr'?'Bir uç veya ilişki seçin':'Select a host or relationship');
    await page.getByRole('button',{name:locale==='tr'?'İllüstratif küre':'Illustrative globe',exact:true}).click();
    await expect(canvas).toHaveAttribute('data-hosts','0');
    await expect(picker).toHaveValue(selected);await expect(canvas).toHaveAttribute('data-camera',camera!);
    await page.getByRole('button',{name:locale==='tr'?'Ağ topolojisi':'Network topology',exact:true}).click();
    await expect(picker).toHaveValue(selected);await expect(canvas).toHaveAttribute('data-camera',camera!);
    await page.getByRole('button',{name:locale==='tr'?'Bağlantıları belirginleştir':'Emphasize connections',exact:true}).click();
    await expect(picker).toHaveValue(selected);
    await expect(canvas).toHaveAttribute('data-camera',camera!);
    await page.getByRole('button',{name:locale==='tr'?'Seçime odaklan':'Focus selection',exact:true}).click();
    await expect(canvas).not.toHaveAttribute('data-target','0.000,0.000,0.000');
    await page.getByRole('button',{name:locale==='tr'?'Ağı kadraja sığdır':'Fit network to view',exact:true}).click();
    await expect(canvas).toHaveAttribute('data-target','0.000,0.000,0.000');
    const edgeId=await picker.locator('optgroup').nth(1).locator('option').first().getAttribute('value');
    await picker.selectOption(edgeId!);await expect(canvas).toHaveAttribute('data-selected',edgeId!);
    await page.getByRole('button',{name:locale==='tr'?'Kanıtı incele':'Inspect evidence',exact:true}).focus();await page.keyboard.press('Enter');
    await expect(page.locator('.orb-detail h2')).toBeFocused();
    await page.locator('.orb-evidence li button').first().click();await expect(page.getByTestId('event-detail')).toHaveAttribute('data-state','ready');await page.keyboard.press('Escape');
    const body=(await apiFetch(page,'/api/v1/visualization/observations?limit=500')).body as EvidencePage;
    await expect(page.getByTestId('orbital-limit')).toContainText(String(buildGraph(body).omitted));
    await page.getByRole('button',{name:locale==='tr'?'Sonraki kanıt sayfası':'Next evidence page'}).click();
    await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
    await expect(page.getByRole('button',{name:locale==='tr'?'İlk sayfa':'First page',exact:true})).toBeEnabled();
    expect(await overflow(page)).toBe(0);expect(csp).toEqual([]);
  });
}
test('unavailable graphics and API errors retain an honest usable fallback',async({page})=>{
  await page.emulateMedia({forcedColors:'active',reducedMotion:'reduce'});
  await page.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(this:HTMLCanvasElement,...args:Parameters<typeof original>){if(String(args[0]).includes('webgl'))return null;return original.apply(this,args);} as typeof original;});
  await signIn(page,'analyst','/orbital');
  await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','static');
  await expect(page.getByTestId('orbital-static')).toBeVisible();
  await page.route('**/api/v1/visualization/observations**',r=>r.abort());
  await page.getByRole('button',{name:'Uygula',exact:true}).click();
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','error');
  await expect(page.getByTestId('orbital-view')).toContainText('alınamadı');
  await page.unroute('**/api/v1/visualization/observations**');
  await page.getByRole('button',{name:'Yenile',exact:true}).click();
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  const picker=page.getByRole('combobox',{name:'Uç veya ilişki seçin',exact:true});
  await picker.focus();
  await page.keyboard.press('ArrowDown');
  await expect(page.locator('.orb-evidence li').first()).toBeVisible();
  expect(await overflow(page)).toBe(0);
});

test('a superseded filter response does not replace the latest scope',async({page})=>{
  await signIn(page,'analyst','/orbital');
  const view=page.getByTestId('orbital-view');
  await expect(view).toHaveAttribute('data-state','ready');
  const latest=(await apiFetch(page,'/api/v1/visualization/observations?protocol=tcp&limit=500')).body as EvidencePage;
  const old=(await apiFetch(page,'/api/v1/visualization/observations?protocol=icmp&limit=500')).body as EvidencePage;
  expect(latest.observations.length).toBeGreaterThan(old.observations.length);
  let arrived!:()=>void,release!:()=>void,completed!:()=>void;
  const pending=new Promise<void>(resolve=>{arrived=resolve;});
  const gate=new Promise<void>(resolve=>{release=resolve;});
  const finished=new Promise<void>(resolve=>{completed=resolve;});
  await page.route('**/api/v1/visualization/observations?**',async route=>{
    if(new URL(route.request().url()).searchParams.get('protocol')!=='icmp')return route.continue();
    arrived();
    await gate;
    try {await route.fulfill({json:old});} catch { /* The client may have aborted the superseded request. */ }
    completed();
  });
  const protocol=page.getByRole('combobox',{name:'Protokol',exact:true});
  const apply=page.getByRole('button',{name:'Uygula',exact:true});
  await protocol.selectOption('icmp');await apply.click();
  await pending;
  try {
    await protocol.selectOption('tcp');await apply.click();
    await expect(view).toHaveAttribute('data-state','ready');
    await expect(page).toHaveURL(/protocol=tcp/);
  } finally {release();}
  await finished;
  await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-hosts',String(buildGraph(latest).nodes.length));
  await expect(page.locator('.orb-empty')).toHaveCount(0);
});
