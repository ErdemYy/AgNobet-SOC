// Browser side of loopback.py: session A runs the normal scenario to its end, session B runs it once more and then stops one from the
// interface. It asks the parent before every start, so the ledger is written first. What was not seen stays NOT_OBSERVED.
// `states.py <kit> <profile> <out> dry` checks the same gates, fields and stop recorder on constructed data and never presses the scenario button.
const assert=require('assert/strict'),{execFileSync}=require('child_process'),fs=require('fs'),path=require('path'),readline=require('readline'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const {recorder,analyse,NOT_OBSERVED}=require('./timeline.cjs');
const origin='http://127.0.0.1:47631',LAB='/api/v1/windows/live/attack-lab',LABEL='TEST / LAB · izole loopback, gerçek ağ trafiği değil',dry=process.argv[3]==='dry',[session,out]=dry?['D',process.argv[2]]:process.argv.slice(2);
const say=m=>process.stdout.write(JSON.stringify(m)+'\n'),lines=readline.createInterface({input:process.stdin})[Symbol.asyncIterator](),proof={ok:false,runs:[],external:0,pageErrors:[],shots:0};
let browser,ctx,page,frame,csrf,stage='rights';
const get=async u=>{const r=await ctx.request.get(origin+u);assert.equal(r.status(),200,u);return r.json()},post=(u,d={})=>ctx.request.post(origin+u,{data:d,headers:{Origin:origin,'X-CSRF-Token':csrf}});
const snapshot=async()=>{const r=await get('/api/v1/live/snapshot?view=runtime-v2');return {...r.snapshot,quality:r.quality}};
const seenLie=t=>t.falseMonitoring.filter(x=>x.painted);                       // a text replaced before a frame was drawn is recorded, not judged
const shot=async name=>{const {width:w,height:h}=page.viewportSize(),png=await page.screenshot();await frame.setViewportSize({width:w,height:h+34});
  await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 14px/34px system-ui;color:#161100">${LABEL}</div>`);
  await frame.screenshot({path:path.join(out,`${session}-${name}-${w}x${h}.png`)});proof.shots++};
const normal=async()=>{const s=await get(LAB);return {running:s.running,archive:s.archive,last:s.scenarios.find(x=>x.id==='normal').last}};

async function start(number){
  const list=page.getByTestId('attack-lab-scenarios');if(!await list.evaluate(e=>e.open))await list.locator('> summary').click();
  const sent=[];page.on('request',r=>{if(r.method()==='POST'&&r.url().endsWith(LAB+'/run'))sent.push(r.postDataJSON())});
  say({event:'may_i_start'});assert.equal(Number((await lines.next()).value),number,'the ledger did not grant this start');
  await page.getByTestId('attack-run-normal').click();const begun=Date.now();
  for(let s;;await delay(150)){s=await normal();if(s.running?.phase==='attacking')break;assert(Date.now()-begun<40000,`the scenario did not start: ${JSON.stringify(s.last?.error)}`)}
  assert.deepEqual(sent,[{scenarios:['normal']}]);say({event:'capturing'});
  const live=await get('/api/v1/windows/live');assert.equal(live.captureSource,'lab_live');
  return {requests:sent.length,startedAfterMs:Date.now()-begun,secondsLimit:live.limitSeconds??null}}

async function complete(number,name){
  stage='run '+number;const run={n:number,plan:'complete',...await start(number)},seen={maxPackets:0,capture:new Set(),alerts:0,detectors:new Set()};
  let mid=false;
  for(let s;;await delay(700)){
    s=await normal();const v=await snapshot();seen.capture.add(v.session.state);const n=v.traffic.accounting?.packetsProcessed??0;seen.maxPackets=Math.max(seen.maxPackets,n);
    if(v.session.state==='running'){const d=v.traffic.direction;if(d)run.direction=Object.fromEntries(Object.entries(d).map(([k,x])=>[k,x.packets]));run.endpoints=v.devices?.count??null;run.quality=v.quality?.health??null;
      const shown=await page.locator('[data-testid=detector-row]').evaluateAll(a=>a.map(e=>e.dataset.state??e.textContent.trim().slice(0,60)));shown.forEach(x=>seen.detectors.add(x))}
    if(!mid&&n>100){mid=true;await shot(name+'-surerken')}
    if(!s.running){run.last=s.last;run.archive=s.archive;break}}
  await delay(2500);const v=await snapshot();
  Object.assign(run,{captureStates:[...seen.capture],packetsSeen:seen.maxPackets,packetsAfter:v.traffic.accounting?.packetsProcessed??null,sessionAfter:v.session.state,verdict:run.last.verdict,capturedPackets:run.last.capturedPackets,durationSeconds:run.last.durationSeconds,
    captureStopReason:run.last.captureStopReason,error:run.last.error,generator:run.last.generator,detectorStates:[...seen.detectors].slice(0,12),alerts:(await get('/api/v1/windows/ids/alerts?source=lab_live')).total,
    shownResult:(await page.getByTestId('attack-result-normal').textContent()).replace(/\s+/g,' ').trim()});delete run.last;
  await shot(name+'-bitti');proof.runs.push(run);assert.equal(run.error,null);assert(run.capturedPackets>0);assert.equal(run.direction.outbound+run.direction.inbound+run.direction.internal>0,true)}

async function cancel(number){
  stage='stop '+number;const run={n:number,plan:'stop from the interface',...await start(number)};
  await page.evaluate(()=>window.__timeline.start());await delay(9000);await shot('iptal-oncesi');
  const button=page.getByTestId('session-bar-stop'),b=await button.boundingBox(),before=(await snapshot()).traffic.accounting.packetsProcessed;
  for(let i=0;i<3;i++)await page.mouse.click(b.x+b.width/2,b.y+b.height/2);                  // three presses, one request
  await delay(700);await shot('iptal-aninda');
  let s;for(let i=0;(s=await normal()).running;i++){assert(i<120,'the run did not stop');await delay(150)}
  await delay(1500);const first=(await snapshot()).traffic.accounting?.packetsProcessed??null;await delay(6000);const later=(await snapshot()).traffic.accounting?.packetsProcessed??null;
  const t=analyse(await page.evaluate(()=>window.__timeline.stop()));
  Object.assign(run,{packetsBeforeStop:before,packetsAtStopAnd6sLater:[first,later],verdict:s.last.verdict,durationSeconds:s.last.durationSeconds,captureStopReason:s.last.captureStopReason,cancellation:s.last.cancellation,archive:s.archive,
    timeline:{valid:t.valid,clicks:t.clicks,posts:t.posts,answerStatus:t.answerStatus,ms:t.ms,falseMonitoring:t.falseMonitoring,saidStoppedEarly:t.saidStoppedEarly},alerts:(await get('/api/v1/windows/ids/alerts?source=lab_live')).total});
  await shot('iptal-sonrasi');proof.runs.push(run);
  assert.equal(run.verdict,'cancelled');assert.equal(t.posts,1);assert.deepEqual(run.cancellation.operations.startedAfterStop,{});assert.equal(first,later);assert.deepEqual(seenLie(t),[]);assert.equal(t.saidStoppedEarly,false)}

async function rehearse(){
  stage='dry';process.stdout.write('SERVER normal\n');await delay(22000);const v=await snapshot(),d=v.traffic.direction,read=async()=>(await snapshot()).traffic.accounting?.packetsProcessed??null;
  proof.dry={state:v.session.state,mode:v.mode,packets:v.traffic.accounting?.packetsProcessed??null,direction:Object.fromEntries(Object.entries(d??{}).map(([k,x])=>[k,x.packets])),endpoints:v.devices?.count??null,quality:v.quality?.health??null,
    detectors:(await page.locator('[data-testid=detector-row]').evaluateAll(a=>a.map(e=>e.dataset.state??e.textContent.trim().slice(0,60)))).slice(0,2),source:(await get('/api/v1/windows/live')).captureSource,lab:await normal(),results:await page.getByTestId('attack-run-normal').count()};
  await page.evaluate(()=>window.__timeline.start());await delay(1500);const b=await page.getByTestId('session-bar-stop').boundingBox();for(let i=0;i<3;i++)await page.mouse.click(b.x+b.width/2,b.y+b.height/2);
  await delay(2500);await shot('kuru');const first=await read();await delay(3000);const t=analyse(await page.evaluate(()=>window.__timeline.stop()));Object.assign(proof.dry,{afterStop:[first,await read()],timeline:t});assert.deepEqual(seenLie(t),[]);assert.equal(proof.dry.afterStop[0],proof.dry.afterStop[1])}

async function run(){
  const groups=execFileSync('C:/Windows/System32/whoami.exe',['/groups'],{encoding:'latin1'});assert(groups.includes('S-1-16-8192')&&!groups.includes('S-1-16-12288'),'the browser side is above medium integrity');
  let {admin:password}=JSON.parse((await lines.next()).value);stage='login';browser=await chromium.launch();frame=await (await browser.newContext()).newPage();
  const kept=path.join(out,'onboarding.json'),origins=fs.existsSync(kept)?JSON.parse(fs.readFileSync(kept,'utf8')):[];
  ctx=await browser.newContext({viewport:session==='A'?{width:1440,height:900}:{width:820,height:1180},locale:'tr-TR',storageState:{cookies:[],origins}});await ctx.addInitScript(recorder);
  await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname==='127.0.0.1')return r.continue();proof.external++;return r.abort()});
  page=await ctx.newPage();page.on('pageerror',e=>proof.pageErrors.push(String(e.message).slice(0,160)));
  await page.goto(origin+'/login?next=%2Flive');await page.getByTestId('login-username').fill('admin');await page.getByTestId('login-password').fill(password);password=null;await page.getByTestId('login-password').press('Enter');
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});await delay(1500);proof.introductionOpened=page.url().includes('/welcome');
  if(proof.introductionOpened)await page.getByTestId('welcome-later').click();await page.waitForURL('**/live',{timeout:30000});await page.getByTestId('attack-lab').waitFor({timeout:30000});csrf=(await get('/api/v1/auth/session')).csrf_token;
  stage='gates';const s=await normal(),live=await get('/api/v1/windows/live'),v=await snapshot(),physical=await get('/api/v1/live/settings/physical');
  proof.gates={labIdle:s.running===null,archivedRuns:s.archive.runs,capture:live.state,mode:v.mode,packets:v.traffic.accounting?.packetsProcessed??null,physicalEnabled:physical.enabled,autoStart:v.authorization.autoStart,shadow:(await get('/api/v1/ml/shadow')).state??NOT_OBSERVED,
    alerts:(await get('/api/v1/windows/ids/alerts?source=lab_live')).total};
  assert(proof.gates.labIdle&&proof.gates.capture==='idle'&&proof.gates.physicalEnabled===false&&proof.gates.autoStart===false&&proof.gates.alerts===0);assert.equal(proof.gates.packets,null,'counters start clean');
  if(dry)await rehearse();else if(session==='A')await complete(1,'kosu1');else{await complete(2,'kosu2');await delay(3000);await cancel(3)}
  stage='command centre';await page.goto(origin+'/command-center');await page.locator('.topo').first().waitFor({timeout:20000}).catch(()=>{});await delay(1500);await shot('komuta-sonrasi');
  fs.writeFileSync(kept,JSON.stringify((await ctx.storageState()).origins));                  // the introduction's place only, never a cookie
  proof.archive=(await normal()).archive;assert.equal(proof.external,0);assert.deepEqual(proof.pageErrors,[]);proof.ok=true}
run().catch(e=>{proof.failedAt=stage;proof.error=String(e.message).slice(0,400)}).finally(async()=>{
  if(csrf){if(!proof.ok&&!dry){await post(LAB+'/stop').catch(()=>{});await delay(3000)}const t=Date.now();proof.shutdown=await post('/api/v1/windows/shutdown').then(r=>r.status()).catch(()=>null);proof.shutdownMs=Date.now()-t}
  if(browser)await browser.close();say({event:'result',proof});process.exit(proof.ok&&proof.shutdown===204?0:1)});
