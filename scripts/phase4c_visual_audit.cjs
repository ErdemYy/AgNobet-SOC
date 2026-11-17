/* Real Chrome measurements and final lab screenshots. No credentials enter artifacts. */
const {chromium,expect}=require('../apps/web/node_modules/@playwright/test');
const fs=require('node:fs');const path=require('node:path');
async function main(){
  if(!process.argv[2])throw new Error('A git-ignored lab account state is required.');
  const account=JSON.parse(fs.readFileSync(process.argv[2],'utf8')).accounts.analyst;
  const browser=await chromium.launch({channel:'chrome',headless:true});
  const context=await browser.newContext({viewport:{width:1600,height:1000}});
  const errors=[],csp=[],disposals=[];
  // Watch every page, including the separate WebGL-unavailable fallback page.
  context.on('page',p=>{p.on('pageerror',e=>errors.push(e.message));p.on('console',m=>{if(/content security policy|refused to (apply|load|execute|connect|frame)/i.test(m.text()))csp.push(m.text());});});
  const origin='http://127.0.0.1:3000';const page=await context.newPage();
  // Optional destinations preserve earlier accepted QA artifacts during revalidation.
  const output=path.resolve(process.argv[3]??'docs/reports/phase-4c-screens/polish');fs.mkdirSync(output,{recursive:true});
  try{
    const login=await context.request.post(origin+'/api/v1/auth/login',{headers:{Origin:origin},data:{username:account.username,password:account.password}});
    if(!login.ok())throw new Error('Laboratory sign-in failed.');const session=await login.json();
    await page.addInitScript(()=>{window.orbitalDisposals=[];document.addEventListener('agnobet:orbital-disposed',e=>window.orbitalDisposals.push(e.detail));});
    const start=performance.now();await page.goto(origin+'/orbital');
    await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','ready');
    await expect(page.getByTestId('orbital-canvas')).toHaveAttribute('data-frames',/^[1-9]/);await page.evaluate(()=>document.fonts.ready);
    const initial_loading_ms=Math.round(performance.now()-start);
    const canvas=page.getByTestId('orbital-canvas');await canvas.scrollIntoViewIfNeeded();const bounds=await canvas.boundingBox();if(!bounds)throw new Error('Scene has no dimensions');
    const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
    const metrics=async()=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
    const before=await metrics();const idleFrames=await canvas.getAttribute('data-frames');await page.waitForTimeout(1500);const after=await metrics();
    const idle={sample_seconds:1.5,main_thread_ms:Math.round((after.TaskDuration-before.TaskDuration)*1000),additional_draws:Number(await canvas.getAttribute('data-frames'))-Number(idleFrames)};
    await page.mouse.move(bounds.x+bounds.width*.5,bounds.y+bounds.height*.5);await page.mouse.down();
    const interaction=await canvas.evaluate(async c=>{
      const rect=c.getBoundingClientRect(),times=[],start=performance.now(),frames=Number(c.dataset.frames);let previous=start;
      for(let i=0;i<120;i++){
        await new Promise(resolve=>requestAnimationFrame(resolve));const now=performance.now();times.push(now-previous);previous=now;
        c.dispatchEvent(new PointerEvent('pointermove',{pointerId:1,pointerType:'mouse',clientX:rect.x+rect.width*.5+Math.sin(i*.03)*100,clientY:rect.y+rect.height*.5+Math.cos(i*.04)*35,buttons:1,bubbles:true}));
      }
      times.sort((a,b)=>a-b);return {duration_ms:Math.round(performance.now()-start),browser_fps:+(120000/(performance.now()-start)).toFixed(1),frame_p50_ms:+times[60].toFixed(2),frame_p95_ms:+times[114].toFixed(2),scene_draws:Number(c.dataset.frames)-frames};
    });await page.mouse.up();
    if(interaction.scene_draws<30)throw new Error('The camera benchmark did not exercise scene rendering.');
    const scene=await canvas.evaluate(c=>{const gl=c.getContext('webgl2'),debug=gl.getExtension('WEBGL_debug_renderer_info');return {...c.dataset,gpu:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER)};});const memory=await metrics();
    await page.getByRole('button',{name:'Kamerayı sıfırla',exact:true}).click();
    await page.evaluate(()=>document.activeElement?.blur());await page.mouse.move(0,0);
    const response=await context.request.get(origin+'/api/v1/visualization/observations?limit=500');const evidence=await response.json();
    const apiStats={page_observations:evidence.observations.length,has_next_page:evidence.next_cursor!==null,signals:evidence.signals.length,incidents:evidence.incidents.length,matches:evidence.matches.length,context_limited:evidence.context_limited};
    for(const width of [375,768,1024,1440,1600,1920]){
      await page.setViewportSize({width,height:1000});await page.waitForTimeout(100);await page.getByTestId('orbital-stage').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));
      await page.screenshot({path:path.join(output,`tr-${width}-topology.png`)});
      if(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth))throw new Error(`Overflow at ${width}`);
    }
    await page.setViewportSize({width:1600,height:1000});await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:path.join(output,'tr-1600-overview.png'),fullPage:true});
    await page.locator('.orb-advanced summary').click();await page.locator('.orb-camera').scrollIntoViewIfNeeded();await page.screenshot({path:path.join(output,'tr-1600-camera-controls.png')});await page.locator('.orb-advanced summary').click();
    const picker=page.getByRole('combobox',{name:'Uç veya ilişki seçin',exact:true});
    await picker.selectOption({index:1});await page.setViewportSize({width:375,height:1000});await page.getByTestId('orbital-stage').scrollIntoViewIfNeeded();await page.screenshot({path:path.join(output,'tr-375-node-selection.png')});
    await page.setViewportSize({width:1600,height:1000});
    const edgeId=await picker.locator('optgroup').nth(1).locator('option').first().getAttribute('value');await picker.selectOption(edgeId);await page.getByTestId('orbital-stage').scrollIntoViewIfNeeded();await page.screenshot({path:path.join(output,'tr-1600-edge-focus.png')});
    await page.setViewportSize({width:1600,height:1000});await page.locator('.orb-access').first().locator('summary').click();await page.locator('.orb-node-list button').first().click();
    await page.getByTestId('orbital-stage').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));await page.screenshot({path:path.join(output,'tr-1600-node-evidence.png')});
    await page.getByRole('button',{name:'Olay incelemesi',exact:true}).click();await page.getByRole('combobox',{name:'İnceleme vakası',exact:true}).selectOption({index:1});
    await expect(page.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');
    await page.locator('.orb-node-list button').first().click();await page.getByTestId('orbital-stage').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));await page.screenshot({path:path.join(output,'tr-1600-incident.png')});
    await page.getByRole('button',{name:'İllüstratif küre',exact:true}).click();await page.getByTestId('orbital-stage').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));await page.screenshot({path:path.join(output,'tr-1600-illustrative-globe.png')});
    await page.getByRole('button',{name:'Ağ topolojisi',exact:true}).click();const staticStart=performance.now();await page.getByRole('button',{name:'Statik görünüm',exact:true}).click();
    await expect(page.getByTestId('orbital-static')).toBeVisible();const static_ready_ms=Math.round(performance.now()-staticStart);
    await page.getByTestId('orbital-stage').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));await page.screenshot({path:path.join(output,'tr-1600-static.png')});
    await page.emulateMedia({reducedMotion:'reduce'});await page.getByRole('button',{name:'3B yeniden dene',exact:true}).click();await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','ready');
    await page.getByTestId('orbital-stage').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));await page.screenshot({path:path.join(output,'tr-1600-reduced-motion.png')});
    await page.getByRole('button',{name:'English (EN)'}).click();await expect(page.locator('html')).toHaveAttribute('lang','en');
    await expect(page.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','ready');
    for(const width of [375,768,1024,1440,1600,1920]){await page.setViewportSize({width,height:1000});await page.getByTestId('orbital-stage').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));await page.waitForTimeout(120);await page.screenshot({path:path.join(output,`en-${width}-topology.png`)});if(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth))throw new Error(`EN overflow at ${width}`);}
    await page.setViewportSize({width:375,height:1000});
    disposals.push(...await page.evaluate(()=>window.orbitalDisposals));
    await page.goto(origin+'/orbital?empty=1');await page.getByRole('combobox',{name:'Protocol',exact:true}).selectOption('icmp');
    await page.getByLabel('From (UTC)').fill('2099-01-01T00:00');await page.getByRole('button',{name:'Apply',exact:true}).click();await expect(page.locator('.orb-empty')).toContainText('No observations');
    await page.getByTestId('orbital-stage').scrollIntoViewIfNeeded();await page.screenshot({path:path.join(output,'en-375-empty.png')});
    await page.setViewportSize({width:1600,height:1000});await page.getByTestId('nav-telemetry').click();
    disposals.push(...await page.evaluate(()=>window.orbitalDisposals));
    const fallbackPage=await context.newPage();await fallbackPage.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(...args){return String(args[0]).includes('webgl')?null:original.apply(this,args);};});
    const fallbackStart=performance.now();await fallbackPage.goto(origin+'/orbital');await expect(fallbackPage.getByTestId('orbital-stage')).toHaveAttribute('data-renderer','static');await expect(fallbackPage.getByTestId('orbital-view')).toHaveAttribute('data-state','ready');const fallback_loading_ms=Math.round(performance.now()-fallbackStart);
    await fallbackPage.setViewportSize({width:375,height:1000});await fallbackPage.getByTestId('orbital-stage').scrollIntoViewIfNeeded();await fallbackPage.screenshot({path:path.join(output,'en-375-webgl-unavailable.png')});await fallbackPage.close();
    const report={browser:browser.version(),viewport:'1600x1000',initial_loading_ms,idle,interaction,js_heap_mib:+(memory.JSHeapUsedSize/1048576).toFixed(2),scene,api:apiStats,static_ready_ms,fallback_loading_ms,page_errors:errors,csp_violations:csp,disposals};
    fs.writeFileSync(process.argv[4]??'docs/reports/phase-4c-performance-polish.json',JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
    await context.request.post(origin+'/api/v1/auth/logout',{headers:{Origin:origin,'X-CSRF-Token':session.csrf_token}});
    if(errors.length||csp.length)throw new Error('Browser reported errors or CSP violations.');
  }finally{await browser.close();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});
