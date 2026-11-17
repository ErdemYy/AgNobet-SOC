import {expect,test} from "@playwright/test";
import {apiFetch,signIn,overflow,watchCsp} from "./helpers";
import {buildGraph,type EvidencePage} from "../src/lib/orbital";

test('orbital is protected and topology is never public',async({page})=>{
  await page.goto('/orbital');await expect(page).toHaveURL(/\/login\?next=%2Forbital$/);
  expect((await page.request.get('/api/v1/visualization/observations')).status()).toBe(401);
});
for(const locale of ['tr','en'] as const) for(const width of [375,768,1024,1440,1600,1920]) {
  test(`orbital ${locale} ${width}: grounded scene and accessible selection`,async({page})=>{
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
    await page.screenshot({path:`test-results/orbital-${locale}-${width}.png`});
    await page.getByRole('button',{name:locale==='tr'?'İllüstratif küre':'Illustrative globe',exact:true}).click();
    await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-hosts','0');
    await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-edges','0');
    await expect(page.locator('.orb-stage-caption')).toContainText(locale==='tr'?'konumlandırılmaz':'never placed');
    expect(csp).toEqual([]);
  });
}
test('filters, incident membership, evidence and static fallback retain traceability',async({page})=>{
  test.setTimeout(60000);await signIn(page,'analyst','/orbital');
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  await page.getByRole('button',{name:'Olay incelemesi',exact:true}).click();
  await page.getByRole('combobox',{name:'İnceleme vakası',exact:true}).selectOption({index:1});
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  const incident=await page.getByRole('combobox',{name:'İnceleme vakası',exact:true}).inputValue();
  const r=(await apiFetch(page,`/api/v1/visualization/observations?incident_id=${incident}&limit=500`)).body as EvidencePage;
  expect(r.incidents.some(i=>i.id===incident)).toBe(true);
  await page.locator('.orb-access').first().locator('summary').click();
  await page.locator('.orb-node-list button').first().click();
  const evidence=page.locator('.orb-evidence li').first();
  await evidence.locator('button').click();await expect(page.getByTestId('event-detail')).toHaveAttribute('data-state','ready');
  await page.keyboard.press('Escape');
  const chosen=await page.getByRole('combobox',{name:'Uç veya ilişki seçin',exact:true}).inputValue();
  await page.getByRole('button',{name:'Ağ topolojisi',exact:true}).click();
  await page.getByRole('button',{name:'Olay incelemesi',exact:true}).click();
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  await expect(page.getByRole('combobox',{name:'İnceleme vakası',exact:true})).toHaveValue(incident);
  await expect(page.getByRole('combobox',{name:'Uç veya ilişki seçin',exact:true})).toHaveValue(chosen);
  await page.getByRole('button',{name:'Statik görünüm',exact:true}).click();
  await expect(page.getByTestId('orbital-canvas')).toHaveCount(0);
  await expect(page.getByTestId('orbital-static')).toBeVisible();
  await page.getByRole('combobox',{name:'Protokol',exact:true}).selectOption('icmp');await page.getByRole('button',{name:'Uygula',exact:true}).click();
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  await expect(page.locator('.orb-empty')).toContainText('gözlem yok');
});
test('context loss, retry, reduced motion and leaving the route release the scene',async({page})=>{
  await page.addInitScript(()=>{document.addEventListener('agnobet:orbital-disposed',e=>{const w=window as unknown as {orbitalDisposals:unknown[]};(w.orbitalDisposals??=[]).push((e as CustomEvent).detail);});});
  await page.emulateMedia({reducedMotion:'reduce'});await signIn(page,'analyst','/orbital');
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
  await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-hosts',/^[1-9]\d*$/);
  await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-frames',/^[1-9]\d*$/);
  await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','ready');
  await page.getByTestId('orbital-canvas').evaluate(e=>{const gl=(e as HTMLCanvasElement).getContext('webgl2');const extension=gl?.getExtension('WEBGL_lose_context');if(!extension)throw new Error('Context-loss extension unavailable');extension.loseContext();});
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

for(const locale of ['tr','en'] as const) for(const width of [375,1600]) {
  test(`polished exploration ${locale} ${width}: labels, context, edges and keyboard`,async({page})=>{
    await page.setViewportSize({width,height:1000});await page.emulateMedia({reducedMotion:'reduce'});
    const csp=watchCsp(page);await signIn(page,'analyst','/orbital');
    if(locale==='en')await page.getByRole('button',{name:'English (EN)'}).click();
    await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
    const canvas=page.getByTestId('orbital-canvas');await expect(canvas).toHaveAttribute('data-frames',/^[1-9]\d*$/);
    await expect(canvas).toHaveAttribute('data-reduced','true');
    // A locale change replaces the scene; wait for that canvas to project its labels.
    await expect(canvas).toHaveAttribute('data-visible-labels',/^[1-6]$/);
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
  await page.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(this:HTMLCanvasElement,...args:Parameters<typeof original>){if(String(args[0]).includes('webgl'))return null;return original.apply(this,args);} as typeof original;});
  await signIn(page,'analyst','/orbital');
  await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','static');
  await expect(page.getByTestId('orbital-static')).toBeVisible();
  await page.route('**/api/v1/visualization/observations**',r=>r.abort());
  await page.getByRole('button',{name:'Uygula',exact:true}).click();
  await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','error');
  await expect(page.getByTestId('orbital-view')).toContainText('alınamadı');
  expect(await overflow(page)).toBe(0);
});
