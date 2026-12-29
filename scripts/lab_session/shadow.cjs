// Browser side of `states.py ... shadow`: constructed records -> capture reader -> queue -> worker -> API -> this page (AI-03).
const assert=require('assert/strict'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',out=process.argv[2],LABEL='TEST / OFFLINE · kurgulanmış veri, gerçek ağ trafiği değil',API='/api/v1/ml/shadow';
const server=c=>process.stdout.write(`SERVER ${c}\n`),report={overflow:[],small:{},errors:[],external:0,steps:{}},t0=Date.now();
const step=(k,v=true)=>{report.steps[k]=v===true?`${((Date.now()-t0)/1000).toFixed(1)} s`:v};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch();
  let cut=false;
  const signIn=async(role,next)=>{const ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR',reducedMotion:'reduce'});
    await ctx.route('**/*',r=>{const u=new URL(r.request().url());if(u.hostname!=='127.0.0.1'){report.external++;return r.abort()}return cut&&u.pathname===API?r.abort():r.continue()});
    await ctx.addInitScript(()=>{const Real=EventSource;window.__streams=0;window.EventSource=class extends Real{constructor(...a){super(...a);window.__streams++}}});
    const p=await ctx.newPage();p.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
    await p.goto(origin+'/login?next='+encodeURIComponent(next));await p.getByTestId('login-username').fill(role);await p.getByTestId('login-password').fill(passwords[role]);await p.getByTestId('login-submit').click();
    await p.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});await p.goto(origin+next);return p};
  const page=await signIn('admin','/ml#shadow'),analyst=await signIn('analyst','/ml#shadow');
  const frame=await (await browser.newContext()).newPage();
  const shot=async(name,sizes=[[1440,900],[390,844]])=>{for(const [width,height] of sizes){await page.setViewportSize({width,height});await page.getByTestId('shadow-panel').evaluate(e=>scrollTo(0,e.getBoundingClientRect().top+scrollY-76));await delay(300);
      const a=await page.evaluate(touch=>({over:document.documentElement.scrollWidth-innerWidth,small:touch?[...document.querySelectorAll('[data-testid=shadow-panel] :is(button,summary,label)')].filter(e=>e.getBoundingClientRect().height<43.5).map(e=>`${e.textContent.slice(0,30)} ${Math.round(e.getBoundingClientRect().height)}`):[]}),width<821);
      if(a.over>0)report.overflow.push(`${name}-${width}`);if(a.small.length)report.small[`${name}-${width}`]=a.small;
      const png=await page.screenshot();await frame.setViewportSize({width,height:height+34});
      await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${width}px;height:${height}px"><div style="height:34px;padding:0 12px;font:600 ${width<500?12:14}px/34px system-ui;color:#161100;white-space:nowrap">${LABEL}</div>`);
      await frame.screenshot({path:path.join(out,`${name}-${width}x${height}.png`)})}await page.setViewportSize({width:1440,height:900})};
  const state=(s,p=page,timeout=20000)=>p.locator(`[data-testid=shadow-panel][data-state=${s}]`).waitFor({timeout});
  const get=async u=>(await page.context().request.get(origin+u)).json(),view=()=>get(API),ids=()=>get('/api/v1/windows/ids');
  const result=(s,timeout,p=page)=>p.locator(`[data-testid=shadow-latest] [data-testid=shadow-result][data-state=${s}]`).waitFor({timeout});
  // Off by default, for both roles; only the administrator has the switch.
  await state('off');await state('off',analyst);assert.equal(await analyst.getByTestId('shadow-enable').count(),0);await shot('01-kapali');step('off');
  server('spread');await delay(3000);assert.equal((await view()).state,'off');assert.ok((await ids()).liveCapture.pipeline.packets>0);server('stop');await delay(1500);step('capture without shadow');
  assert.equal(await page.getByTestId('shadow-enable').isDisabled(),true);await page.getByTestId('shadow-acknowledge').check();await page.getByTestId('shadow-enable').click();await state('waiting');await shot('02-acik-bekliyor');step('waiting');
  // The product's own worker with the frozen rule.
  server('spread');await state('running');await page.getByTestId('shadow-latest').getByText('Henüz sonuç yok').waitFor({timeout:12000});await shot('03-sonuc-yok',[[1440,900]]);step('running');
  await result('candidate',55000);await result('candidate',15000,analyst);step('candidate');
  await shot('04-aday',[[1920,1080],[1440,900],[820,1180],[390,844],[360,800]]);
  const v=await view(),body=JSON.stringify(v);assert.equal(v.comparison.detector,'portscan_behavior');assert.ok(!/\b\d{1,3}(\.\d{1,3}){3}\b/.test(body),'an address left the worker');
  assert.deepEqual(v.coverage.skipped,{});report.coverage=v.coverage;report.timing=v.timing;report.comparison=v.comparison;
  const alerts=(await get('/api/v1/windows/ids/alerts')).items;assert.ok(alerts.every(a=>!JSON.stringify(a).includes('spread-rule')));report.v1Alerts=[...new Set(alerts.map(a=>a.detector))];
  const took=[];for(let i=0;i<40;i++){const t=performance.now();await view();took.push(performance.now()-t)}took.sort((a,b)=>a-b);
  report.apiMs={calls:40,p50:+took[19].toFixed(1),p95:+took[37].toFixed(1),max:+took[39].toFixed(1)};
  report.streamsOnPage=await page.evaluate(()=>window.__streams);
  // A lost connection takes the result away and brings it back.
  cut=true;await page.getByTestId('shadow-unreadable').waitFor({timeout:12000});assert.equal(await page.getByTestId('shadow-latest').count(),0);await shot('05-okunamadi',[[1440,900]]);cut=false;await state('running');step('connection lost and back');
  server('stop');while((await view()).state!=='finished')await delay(50);const told=performance.now();await state('finished');report.uiAfterApiMs=Math.round(performance.now()-told);step('finished');
  // A test model, handed in from outside the product.
  // Its score stands in the live part of the page (MASTER-14C), and the older panel folds away: both have to show it.
  server('shadow-model');server('spread');await page.getByTestId('live-line').waitFor({timeout:120000});assert.match(await page.getByTestId('live-line').innerText(),/\d,\d+/);
  await page.getByTestId('ai-settings').locator('summary').first().click();await page.getByTestId('shadow-score').first().waitFor({timeout:15000});
  assert.ok((await view()).evaluators.some(e=>e.id==='TEST-ONLY'&&e.kind==='model'),'not the test model');assert.match(await page.getByTestId('shadow-evaluators').textContent(),/Hazır/);await shot('06-test-modeli',[[1440,900],[390,844]]);step('test model');
  // The worker dies; the capture and V1 go on.
  server('stop');await state('finished');server('shadow-broken');server('spread');await state('failed',page,45000);const n=(await ids()).liveCapture.pipeline.packets;await delay(2500);
  assert.ok((await ids()).liveCapture.pipeline.packets>n,'V1 stopped with the shadow');await shot('07-durdu',[[1440,900],[390,844]]);step('worker died, V1 went on');
  // The switch belongs to the administrator's sign-in.
  await page.getByTestId('nav-more').click();await page.getByRole('button',{name:'Çıkış yap'}).first().click();await page.waitForURL('**/login**',{timeout:20000});await state('off',analyst,12000);step('signed out');
  const again=await signIn('admin','/ml#shadow'),csrf=(await(await again.context().request.get(origin+'/api/v1/auth/session')).json()).csrf_token;
  await state('off',again);const denied=await analyst.evaluate(async u=>{const s=await(await fetch('/api/v1/auth/session')).json();return (await fetch(u+'/switch',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':s.csrf_token},body:'{"enabled":true,"acknowledged":true}'})).status},API);assert.equal(denied,403);step('analyst refused');
  assert.deepEqual(report.overflow,[]);assert.deepEqual(report.errors,[]);assert.equal(report.external,0);
  const down=await again.context().request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}});report.shutdown=down.status();
  console.log(JSON.stringify(report,null,1));await browser.close();
}
main().then(()=>process.exit(0),e=>{console.log(JSON.stringify(report));console.error(String(e.stack).slice(0,1500));server('stop');process.exit(1)});
