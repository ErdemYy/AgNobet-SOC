// Unprivileged side of session.py: browser, API calls and checks. Refuses to run above medium integrity.
const assert=require('assert/strict'),{execFileSync}=require('child_process'),readline=require('readline'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',LAB='/api/v1/windows/live/attack-lab',mode=process.argv[2];
const say=m=>process.stdout.write(JSON.stringify(m)+'\n'),lines=readline.createInterface({input:process.stdin})[Symbol.asyncIterator](),proof={ok:false,checks:{}};
let browser,ctx,csrf,stage='rights';
const get=async u=>{const r=await ctx.request.get(origin+u);assert.equal(r.status(),200,u);return r.json()},post=(u,d={})=>ctx.request.post(origin+u,{data:d,headers:{Origin:origin,'X-CSRF-Token':csrf}});
async function run(){
  const groups=execFileSync('C:/Windows/System32/whoami.exe',['/groups'],{encoding:'latin1'});
  assert(groups.includes('S-1-16-8192')&&!groups.includes('S-1-16-12288'),'driver is above medium integrity');proof.checks.integrity='medium';
  let {admin:password,analyst}=JSON.parse((await lines.next()).value);
  stage='login';browser=await chromium.launch();ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR'});proof.checks.externalRequests=0;
  await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname==='127.0.0.1')return r.continue();proof.checks.externalRequests++;return r.abort()});
  const page=await ctx.newPage();await page.goto(origin+'/login?next=%2Flive');await page.getByTestId('login-username').fill('admin');await page.getByTestId('login-password').fill(password);password=null;await page.getByTestId('login-password').press('Enter');
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});if(page.url().includes('/welcome'))await page.getByTestId('welcome-later').click();   // a new account's introduction (UI-03)
  await page.waitForURL('**/live',{timeout:30000});await page.goto(origin+'/live/lab');await page.getByTestId('attack-lab').waitFor({timeout:30000});csrf=(await get('/api/v1/auth/session')).csrf_token;assert(csrf);
  say({event:'browser_ready'});assert.equal((await lines.next()).value,'go');
  stage='gates';const lab=await get(LAB),live=await get('/api/v1/windows/live'),physical=await get('/api/v1/live/settings/physical'),snap=(await get('/api/v1/live/snapshot?view=runtime-v2')).snapshot,alerts=await get('/api/v1/windows/ids/alerts?source=live');
  Object.assign(proof.checks,{preregistration:lab.preregistration,archive:{ok:lab.archive.ok,runs:lab.archive.runs},labIdle:lab.running===null,capture:live.state,physicalEnabled:physical.enabled,autoStart:snap.authorization.autoStart,clockSource:alerts.timing.clockSource,alerts:alerts.total});
  assert(lab.archive.ok&&lab.archive.runs===0&&lab.running===null&&live.state==='idle'&&physical.enabled===false&&snap.authorization.autoStart===false);
  assert.equal(lab.preregistration.sealed,true);assert.equal(lab.preregistration.status,'final');
  const idle=await post(LAB+'/stop');assert.equal(idle.status(),200);proof.checks.stopWhileIdle=200;
  if(mode==='smoke')await sessions(analyst);
  if(mode==='stop')await stopRuns();
  if(mode==='synthetic')await syntheticChain(page);
  proof.ok=true}
// REST, SSE and the analyst's limits; the analyst uses a second browser context.
async function sessions(password){
  stage='sessions';const second=await browser.newContext({locale:'tr-TR'}),page=await second.newPage();
  await page.goto(origin+'/login?next=%2Flive');await page.getByTestId('login-username').fill('analyst');await page.getByTestId('login-password').fill(password);await page.getByTestId('login-password').press('Enter');
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});if(page.url().includes('/welcome'))await page.getByTestId('welcome-later').click();   // a new account's introduction (UI-03)
  await page.waitForURL('**/live',{timeout:30000});
  const s=await(await second.request.get(origin+'/api/v1/auth/session')).json(),head={Origin:origin,'X-CSRF-Token':s.csrf_token},code=async r=>(await r).status();
  proof.checks.analyst={role:s.user.role,rest:await code(second.request.get(origin+'/api/v1/windows/ids/alerts?source=live')),adminUsers:await code(second.request.get(origin+'/api/v1/admin/users')),physicalSetting:await code(second.request.get(origin+'/api/v1/live/settings/physical')),labStop:await code(second.request.post(origin+LAB+'/stop',{data:{},headers:head})),shutdown:await code(second.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:head}))};
  assert.deepEqual(proof.checks.analyst,{role:'analyst',rest:200,adminUsers:403,physicalSetting:403,labStop:403,shutdown:403});
  const sse=p=>p.evaluate(()=>new Promise((ok,no)=>{const e=new EventSource('/api/v1/live/stream?view=runtime-v2'),t=setTimeout(()=>{e.close();no(new Error('no event'))},15000);let n=0;e.addEventListener('snapshot',m=>{const d=JSON.parse(m.data);if(++n===2){clearTimeout(t);e.close();ok({events:n,keys:Object.keys(d).length})}})}));
  proof.checks.sseAnalyst=(await sse(page)).events;proof.checks.sseAdmin=(await sse(ctx.pages()[0])).events;
  const users=await get('/api/v1/admin/users');proof.checks.adminUsers=(users.items??users).length;
  const web=await get('/api/v1/windows/models').catch(()=>null);if(web)proof.checks.models=web.models.map(m=>({id:m.id,integrity:m.integrity}));
  assert.equal((await ctx.request.get(origin+'/api/v1/live/snapshot?view=other')).status(),400);
  await second.close()}
// Constructed records only: the parent tells the server to feed its own detector in memory.
async function syntheticChain(page){
  stage='synthetic';await page.goto(origin+'/threats');await page.getByTestId('ids-source-lab_live').click();await page.getByTestId('ids-empty').waitFor({timeout:15000});
  say({event:'inject'});let a;
  for(let i=0;;i++){a=await get('/api/v1/windows/ids/alerts?source=lab_live&limit=200');if(a.items[0]?.occurrences===2)break;assert(i<150,'the constructed alert did not arrive');await delay(200)}
  assert.equal(a.total,1);const row=page.locator('[data-testid="ids-alert"][data-visible-utc]');await row.first().waitFor({timeout:20000});await delay(6000);assert.equal(await row.count(),1);
  proof.checks.realLiveAlerts=(await get('/api/v1/windows/ids/alerts?source=live')).total;assert.equal(proof.checks.realLiveAlerts,0);
  proof.checks.captureScope=a.items[0].evidence.captureScope;assert.equal(proof.checks.captureScope,'synthetic_fixture');
  proof.checks.capture=(await get('/api/v1/windows/live')).state;assert.equal(proof.checks.capture,'idle');
  proof.export=await require('./latency-export.cjs')(page)}
async function stopRuns(){
  // Requests start every second after attackStartedAt and last about 1 ms, so the stop is aimed just after one.
  stage='stop';proof.runs=[];
  for(const aim of [1,3,6,10,15,21]){
    const r=await post(LAB+'/run',{scenarios:['normal']});assert.equal(r.status(),202);let s;
    for(let i=0;;i++){await delay(100);s=await get(LAB);assert(i<400&&s.running,'the run ended early');assert.equal(s.running.scenario,'normal');if(s.running.phase==='attacking')break}
    const live=await get('/api/v1/windows/live');assert.equal(live.captureSource,'lab_live');
    const due=Date.parse(s.running.attackStartedAt)+3000+aim;await delay(Math.max(0,due-Date.now()-20));while(Date.now()<due);
    assert.equal((await post(LAB+'/stop')).status(),200);
    for(let i=0;(s=await get(LAB)).running;i++){assert(i<200,'the run did not stop');await delay(100)}
    const last=s.scenarios.find(x=>x.id==='normal').last,c=last.cancellation;proof.runs.push({aimMs:aim,verdict:last.verdict,cancellation:c,sinkBytes:last.generator.sinkBytes});
    assert.equal(last.verdict,'cancelled');assert.deepEqual(c.operations.startedAfterStop,{});assert.equal(last.generator.sinkBytes,0);
    if(Object.keys(c.operations.inFlightAtStop).length){proof.inFlightSeen=true;break}}
  proof.inFlightSeen??=false}
run().catch(e=>{proof.failedAt=stage;proof.error=String(e.message).slice(0,300)}).finally(async()=>{
  if(csrf){if(mode==='stop'&&!proof.ok){await post(LAB+'/stop').catch(()=>{});await delay(3000)}proof.shutdown=await post('/api/v1/windows/shutdown').then(r=>r.status()).catch(()=>null)}
  if(browser)await browser.close();say({event:'result',proof});process.exit(proof.ok&&proof.shutdown===204?0:1)});
