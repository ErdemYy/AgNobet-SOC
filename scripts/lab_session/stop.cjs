// Browser side of `states.py ... stops`: every end of a stop, recorded with timeline.cjs on constructed records (B10).
// The lab's answers are given here and no test is started; the observation is the packaged server's own, on constructed records.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const {recorder,analyse,NOT_OBSERVED}=require('./timeline.cjs');
const origin='http://127.0.0.1:47631',out=process.argv[2],before=process.argv[3]==='stops-before',LAB='/api/v1/windows/live/attack-lab';
const server=c=>process.stdout.write(`SERVER ${c}\n`),report={before,cases:{},errors:[],external:0};
const run=(verdict,at)=>({scenario:'normal',verdict,startedAt:at,durationSeconds:9,isolation:true,generator:{},error:null,expected:[],detected:[],missed:[],unexpected:[],capturedPackets:0});
async function main(){
  const {admin}=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch();
  let testing=false,last=null,kind='ok',held=0,cut=false;
  const ctx=await browser.newContext({viewport:{width:820,height:1180},locale:'tr-TR',reducedMotion:'reduce'});await ctx.addInitScript(recorder);
  await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
  await ctx.route('**'+LAB,async r=>{if(cut)return r.abort();const s=await(await r.fetch()).json(),answer=()=>{if(testing)s.running={scenario:'normal',phase:'attacking',startedAt:new Date().toISOString(),expectedSeconds:25};if(last)s.scenarios.find(x=>x.id==='normal').last=last};
    answer();if(kind==='old'&&held-->0)await delay(4000);return r.fulfill({json:s}).catch(()=>{})});   // "old": an answer from before the stop arrives late
  await ctx.route('**'+LAB+'/run',r=>{testing=true;return r.fulfill({status:202,json:{}})});
  await ctx.route('**'+LAB+'/stop',async r=>{await delay(500);
    if(kind==='refused')return r.fulfill({status:409,json:{error:'lab_capture_not_running'}});
    if(kind==='lost'){cut=true;setTimeout(()=>{cut=false},6000);return r.abort()}
    if(kind==='timeout')return r.fulfill({json:{}});
    server('stop');setTimeout(()=>{testing=false;last=run('cancelled',new Date().toISOString())},kind==='slow'?5000:1200);return r.fulfill({json:{}})});   // the test ends its own capture first, then reports itself
  const page=await ctx.newPage();page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
  await page.goto(origin+'/login?next=%2Flive');await page.getByTestId('login-username').fill('admin');await page.getByTestId('login-password').fill(admin);await page.getByTestId('login-password').press('Enter');
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});if(page.url().includes('/welcome'))await page.getByTestId('welcome-later').click();await page.waitForURL('**/live',{timeout:30000});if(!before)await page.goto(origin+'/live/lab');   // the test and its stop have a page of their own since MASTER-08
  const running=async()=>{for(let i=0;;i++){const s=await(await ctx.request.get(origin+'/api/v1/live/snapshot')).json();if(s.session.state==='running'&&s.session.packets>0)return;assert(i<150,'the constructed session did not start');await delay(200)}};
  const begin=async()=>{kind='ok';cut=false;testing=false;server('normal');await page.reload();if(before)await page.locator('[data-testid=session-state][data-state=running]').waitFor({timeout:30000});else{await running();await page.getByTestId('session-bar').waitFor({timeout:30000})}
    const list=page.getByTestId('attack-lab-scenarios');if(!await list.evaluate(e=>e.open))await list.locator('> summary').click();await page.getByTestId('attack-run-normal').click();await page.getByTestId('attack-lab-running').waitFor({timeout:10000});await delay(1700)};
  const record=async(name,{how='bar',settle=6000,goesOn=false,clicks=1}={})=>{kind=name;held=1;await page.evaluate(()=>window.__timeline.start());await delay(2200);
    const button=page.getByTestId(how==='bar'?'session-bar-stop':'attack-lab-stop');await button.scrollIntoViewIfNeeded();const b=await button.boundingBox();
    for(let i=0;i<clicks;i++)await page.mouse.click(b.x+b.width/2,b.y+b.height/2);   // the same place again: a second click must not ask twice
    if(clicks>1&&how==='bar')await page.getByTestId('attack-lab-stop').click({force:true,timeout:800}).catch(()=>{});
    await delay(settle);const log=await page.evaluate(()=>window.__timeline.stop());report.cases[name]=analyse(log,{observationGoesOn:goesOn});return report.cases[name]};
  const at=async t=>page.getByTestId(t).first().textContent().catch(()=>null);
  last=run('pass','2026-01-01T00:00:00+00:00');   // a session of long ago: never this one's result
  await begin();await record('ok',{clicks:3});await begin();await record('slow',{how:'card',settle:9000});await begin();await record('old',{settle:9000});
  await begin();await record('refused',{settle:2500,goesOn:true});report.cases.refused.note=await at('session-bar-note');report.cases.refused.buttonBack=await page.getByTestId('session-bar-stop').isEnabled();
  await record('lost',{settle:3500,goesOn:true});report.cases.lost.note=await at('session-bar-note');
  await delay(6000);await record('timeout',{settle:31500,goesOn:true});report.cases.timeout.note=await at('session-bar-note');
  const csrf=(await(await ctx.request.get(origin+'/api/v1/auth/session')).json()).csrf_token;server('stop');
  assert.equal((await ctx.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}})).status(),204);
  assert.deepEqual([report.external,report.errors],[0,[]]);
  for(const [k,c] of Object.entries(report.cases)){assert(c.valid,`${k}: ${c.why}`);assert.equal(c.posts,1,`${k}: posts`);assert.equal(c.saidStoppedEarly,false,`${k}: said stopped early`)}
  if(!before)for(const k of ['ok','slow','old']){const c=report.cases[k];assert.deepEqual(c.falseMonitoring,[],k);for(const m of ['request','answer','barSaysStopping','serverConfirmedTest','serverConfirmedCapture'])assert.notEqual(c.ms[m],NOT_OBSERVED,`${k}: ${m}`)}
  for(const k of ['refused','lost','timeout'])assert.match(report.cases[k].note??'',/kabul etmedi|ulaşılamıyor|bildirmedi/,k);
  await browser.close()}
const done=code=>{fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1));console.log(JSON.stringify(Object.fromEntries(Object.entries(report.cases).map(([k,{texts,...c}])=>[k,c])),null,1),report.failed??'');process.exit(code)};
main().then(()=>done(0),e=>{report.failed=String(e.message).slice(0,600);done(1)});
