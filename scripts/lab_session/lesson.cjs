// Browser side of `states.py ... lesson` (MASTER-15): the lesson demonstration in the packaged application, on constructed records.
// Everything runs with the package's own dated permission and the real model files; `lesson-expired` shows the time after it.
// Nothing here is a real network, and every picture says so.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',API='/api/v1/ml/lesson',out=process.argv[2],NAMES=['isolation-forest','lightgbm','autoencoder'],LABEL='TEST / OFFLINE · kurgulanmış veri, gerçek ağ trafiği değil';
const server=c=>process.stdout.write(`SERVER ${c}\n`),report={steps:{},pictures:[],overflow:[],small:{},errors:[],external:0},t0=Date.now();
const step=(k,v)=>{report.steps[k]=v??`${((Date.now()-t0)/1000).toFixed(1)} s`};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch(),frame=await(await browser.newContext()).newPage();
  const signIn=async(role,lang='tr')=>{const ctx=await browser.newContext({viewport:{width:1440,height:900},locale:lang==='tr'?'tr-TR':'en-US',reducedMotion:'reduce'});
    await ctx.addCookies([{name:'agnobet-locale',value:lang,url:origin}]);
    await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
    const p=await ctx.newPage();p.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
    await p.goto(origin+'/login');await p.getByTestId('login-username').fill(role);await p.getByTestId('login-password').fill(passwords[role]);await p.getByTestId('login-submit').click();
    await p.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});return p};
  const page=await signIn('admin'),id=n=>page.getByTestId(n),get=async(u,p=page)=>{const r=await p.context().request.get(origin+u);return{status:r.status(),body:await r.json().catch(()=>null)}},view=async()=>(await get(API)).body;
  const state=(s,p=page)=>p.locator(`[data-testid=lesson][data-state=${s}]`).waitFor({timeout:25000});
  const until=async(ok,what,ms=160000)=>{for(const end=Date.now()+ms;Date.now()<end;await delay(400)){const v=await view();if(ok(v))return v}assert.fail(`not reached: ${what}`)};
  const shot=async(name,p=page)=>{for(const[width,height]of[[1440,900],[820,1180],[390,844],[360,800]]){await p.setViewportSize({width,height});await p.evaluate(()=>scrollTo(0,0));await delay(250);
      const a=await p.evaluate(touch=>({over:document.documentElement.scrollWidth-innerWidth,small:touch?[...document.querySelectorAll('[data-testid=lesson] :is(button,summary,label)')].filter(e=>{const h=e.getBoundingClientRect().height;return h>0&&h<35.5}).map(e=>e.textContent.slice(0,30)):[]}),width<821);
      if(a.over>0)report.overflow.push(`${name}-${width}`);if(a.small.length)report.small[`${name}-${width}`]=a.small;
      const png=await p.screenshot({fullPage:true}),tall=png.readUInt32BE(20);await frame.setViewportSize({width,height:tall+34});
      await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${width}px;height:${tall}px"><div style="height:34px;padding:0 12px;font:600 ${width<500?12:14}px/34px system-ui;color:#161100;white-space:nowrap">${LABEL}</div>`);
      await frame.screenshot({path:path.join(out,`${name}-${width}.png`)});report.pictures.push(`${name}-${width}`)}await p.setViewportSize({width:1440,height:900})};
  const start=async()=>{await id('lesson-may').waitFor({state:'detached',timeout:15000});await id('lesson-agree').check();await id('lesson-start').click();await state('running')};
  const ended=async code=>page.locator(`[data-testid=lesson-last][data-code=${code}]`).waitFor({timeout:60000});
  // `lesson-long`: the short check as a person goes through it, at the speed of a clock (about eight minutes): thirty scores of each
  // model, an alert of the rules on constructed records, and monitoring ended by its own time. Only "a real network" may stay unmet.
  const whole=async()=>{await page.goto(origin+'/ml');await state('closed');server('normal');await start();
    await until(v=>v.run?.addresses[0]?.lines.every(l=>l.scored>=15),'half of the scores',420000);server('lesson-signal');
    let v=await until(v=>v.run?.addresses[0]?.lines.every(l=>l.scored>=31),'thirty scores of every model',420000);
    report.running=v.run.checks;report.compared=v.run.addresses[0].compared;report.timing=v.run.timing;report.resources=v.run.resources;report.counts=v.run.counts;
    await id('lesson-check').locator('summary').click();await shot('06-uzun-gosterim');
    const met=report.compared.rules.filter(r=>r.alerts);assert(met.length,'no alert of the rules');assert(met.every(r=>r.models.every(m=>m.judged>=1)),'an alert without a score beside it');
    server('ending');await ended('monitoring_ended');await page.locator('[data-check=driver][data-state=ok]').waitFor({timeout:20000});report.after=(await view()).last.checks;await shot('07-son-gosterim');
    assert.deepEqual(report.after.filter(c=>c.state!=='ok').map(c=>[c.id,c.state]),[['source','failed']]);
    assert.deepEqual([report.external,report.errors,report.overflow,report.small],[0,[],[],{}]);step('the whole short check');
    const csrf=(await get('/api/v1/auth/session')).body.csrf_token;await page.context().request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}});await delay(500);await browser.close()};
  const rules=async()=>(await get('/api/v1/windows/ids')).body.liveCapture.pipeline.packets;
  if(process.argv[3]==='lesson-long')return whole();
  // As delivered: closed, three models permitted until 7 January 2027, nobody else may look.
  await page.goto(origin+'/ml');await state('closed');let v=await view();assert.deepEqual(v.models.map(m=>[m.id,m.reason]),v.models.map((m,i)=>[NAMES[i],m.installed?null:'not_prepared']));assert(v.models.every(m=>m.notAfter==='2027-01-07T23:59:59+03:00'));assert.equal(v.mayStart,'monitoring_not_running');
  report.installed=v.models.map(m=>m.installed);assert.equal(await id('lesson-start').isDisabled(),true);
  const analyst=await signIn('analyst');assert.equal((await get(API,analyst)).status,403);await analyst.goto(origin+'/ml');await analyst.getByTestId('ai-now').waitFor();assert.equal(await analyst.getByTestId('tab-lesson').count(),0);
  assert.equal((await(await browser.newContext()).request.get(origin+API)).status(),401);await shot('01-kapali');step('closed, others refused');
  server('lesson-expired');server('normal');await page.locator('[data-testid=lesson-models] [data-reason=model_expired]').nth(2).waitFor({timeout:20000});await start();v=await until(v=>v.run?.counts.windows>=2,'traffic measured');assert.deepEqual(v.run.addresses[0].lines,[]);assert(!JSON.stringify(v).includes('"score":'));assert.equal(v.run.counts.packetsLostByDriver,null);
  assert(!/\b\d{1,3}(\.\d{1,3}){3}\b/.test(JSON.stringify(v)),'an address left the server');await page.locator('[data-testid=row-traffic]:not([data-scored="0"])').waitFor({timeout:15000});await shot('02-yalniz-trafik');
  await id('lesson-stop').click();await ended('stopped');const n=await rules();await delay(2500);assert((await rules())>n,'monitoring stopped with it');step('traffic only, stopped, monitoring went on');
  server('stop');await page.locator('[data-testid=lesson-may][data-code=monitoring_not_running]').waitFor({timeout:20000});
  // Three real files, permitted by the package itself.
  if(report.installed.every(Boolean)){
    server('lesson-usual');server('normal');await page.locator("[data-testid=lesson-models] [data-reason='']").nth(2).waitFor({timeout:20000});await start();
    v=await until(v=>v.run?.addresses[0]?.lines.length===3&&v.run.addresses[0].lines.every(l=>l.scored>=4),'four scores of every model');
    report.first=v.run.addresses[0].lines.map(l=>({id:l.id,threshold:l.threshold,scored:l.scored}));report.timing=v.run.timing;report.resources=v.run.resources;report.counts=v.run.counts;
    report.checks=v.run.checks;report.compared=v.run.addresses[0].compared;assert.equal(report.compared.rules.length,8);assert.equal(await page.locator('[data-testid=compare-rules] tbody tr').count(),8);assert.equal(await page.locator('[data-testid=lesson-measured] tbody tr').count(),8);
    await id('lesson-check').locator('summary').click();await page.locator('[data-check=source][data-state=failed]').waitFor();
    for(let i=0;;i++){const l=(await view()).run.addresses[0].lines,own=await Promise.all(NAMES.map(x=>id(`row-score-${x}`).getAttribute('data-score')));
      if(NAMES.every((x,k)=>String(l.find(y=>y.id===x).points.at(-1).score??'')===own[k]))break;assert(i<20,'the page shows other numbers');await delay(500)}
    await shot('03-uc-model');const alerts=JSON.stringify((await get('/api/v1/windows/ids/alerts?limit=200')).body);assert(NAMES.every(x=>!alerts.includes(x)));step('three models, page equals server');
    server('lesson-network');await ended('network_changed');assert.equal((await view()).run,null);assert.equal(await id('model-rows').count(),0);step('network changed');server('stop');
    server('normal');await start();await until(v=>v.run?.counts.windows>=1,'measured again');server('ending');await ended('monitoring_ended');await page.locator('[data-check=driver][data-state=ok]').waitFor({timeout:20000});await shot('05-kisa-dogrulama');step('monitoring ended by itself, driver loss shown');
    server('lesson-crash');await delay(500);server('normal');await start();await ended('processor_failed');const m=await rules();await delay(2500);assert((await rules())>m,'V1 stopped with it');step('process died, V1 went on');server('stop')}
  else{   // a computer without the files: a permitted model stays shut and says why
    server('lesson-usual');await page.locator("[data-testid=lesson-models] [data-reason='not_prepared']").nth(2).waitFor({timeout:20000});await shot('03-dosya-yok');report.steps['three models']='NOT RUN: files missing'}
  // One sign-in for each account: a new one ends the first, and with it the demonstration. The new one sees nothing of it.
  server('lesson-usual');server('normal');await start();assert((await view()).run);
  const next=await signIn('admin','en'),after=(await get(API,next)).body;assert.equal((await get(API)).status,401);assert.deepEqual([after.state,after.run,after.last],['closed',null,null]);step('a new sign-in ends it and sees nothing of it');
  server('stop');server('lesson-usual');await delay(800);await next.goto(origin+'/ml');await state('closed',next);assert.deepEqual((await get(API,next)).body.models.map(m=>m.reason),report.installed.map(x=>x?null:'not_prepared'));
  assert.equal(await next.getByTestId('model-rows').count(),0);assert.match(await next.getByTestId('lesson-header').textContent(),/The models raise no alarm/);await shot('04-closed-en',next);
  assert.deepEqual([report.external,report.errors,report.overflow,report.small],[0,[],[],{}]);
  const csrf=(await get('/api/v1/auth/session',next)).body.csrf_token;await next.context().request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}});await delay(500);await browser.close()}
const done=code=>{const text=JSON.stringify(report,null,1);fs.writeFileSync(path.join(out,'report.json'),text);console.log(text);process.exit(code)};
main().then(()=>done(0),e=>{report.failed=String(e.stack).slice(0,700);done(1)});
