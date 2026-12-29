// Browser side of `states.py ... replay` (MASTER-14D): the packaged application plays real sample recordings through the real
// models. Steered in the page, each recording must end with the numbers of the command line of this source, for every model, and
// nothing live may change. The files are not in the package; without them this check fails as not ready.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{execFileSync}=require('child_process'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',URL_='/api/v1/ml/replay',out=process.argv[2],root=path.resolve(__dirname,'../..');
const report={runs:[],pictures:[],errors:[],external:0},LABEL='Kayıtlı trafik · Gerçek model analizi';
const line=(model,recording)=>{const file=path.join(out,`cli-${model}-${recording}.json`);
  execFileSync(path.join(root,'.venv-agnobet/Scripts/python.exe'),['-W','ignore','-m','research.ai.trials','run',model,recording,'--json',file],{cwd:root,stdio:'ignore',timeout:60000,windowsHide:true});
  return JSON.parse(fs.readFileSync(file,'utf8'))};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch();
  const ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR',reducedMotion:'reduce'});
  await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
  const page=await ctx.newPage(),id=n=>page.getByTestId(n);page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
  const get=async u=>{const r=await ctx.request.get(origin+u);assert.equal(r.status(),200,u);return r.json()},told=async()=>(await get(URL_)).replay;
  const until=async(ok,what)=>{for(const end=Date.now()+60000;Date.now()<end;await delay(150)){const r=await told();if(r&&r.state==='failed')assert.fail(`${what}: ${r.reason}`);if(r&&ok(r))return r}assert.fail(`not reached: ${what}`)};
  const state=s=>page.locator(`[data-testid=replay][data-state=${s}]`).waitFor({timeout:30000});
  const picture=async name=>{await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:path.join(out,`${name}.png`),fullPage:true});report.pictures.push(name)};
  await page.goto(origin+'/login');await id('login-username').fill('admin');await id('login-password').fill(passwords.admin);await id('login-password').press('Enter');
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});
  const live=async()=>JSON.stringify([(await get('/api/v1/windows/live')).state,(await get('/api/v1/windows/ids/alerts?source=live')).total,await get('/api/v1/ml/shadow')]);
  const before=await live(),offered=await get(URL_);assert(offered.models.every(m=>m.ready)&&offered.recordings.every(m=>m.ready),'the sample files are not on this computer');
  assert.equal(offered.replay,null);
  await page.goto(origin+'/ml#recorded');await id('replay').waitFor();assert((await id('ai-origin').textContent()).includes(LABEL));
  for(const recording of ['normal-2','mixed-hide-and-seek']){
    if(await id('replay-other').count())await id('replay-other').click();
    await id(`replay-recording-${recording}`).click();await id('replay-start').click();await until(r=>r.recording===recording&&r.state==='playing','playing');
    await id('replay-speed-1').click();await until(r=>r.speed===1,'the speed of life');   // the player keeps the speed chosen before
    const begun=Date.now(),first=(await told()).at;await delay(3000);const pace=((await told()).at-first)/((Date.now()-begun)/1000);
    assert(pace>.5&&pace<1.5,`at 1x one second lasted ${pace}`);
    await id('replay-speed-10').click();await until(r=>r.speed===10&&r.at>30,'ten times as fast');
    await id('replay-toggle').click();const still=await until(r=>r.state==='paused','paused');await delay(1200);assert.equal((await told()).at,still.at,'a pause that moves');
    const track=id('replay-timeline'),box=await track.boundingBox();await track.click({position:{x:box.width*.4,y:box.height/2}});
    const there=await until(r=>r.at>=1070,'the jump');assert.equal(there.state,'paused');assert(there.windows.every(w=>w.at+10<=there.at),'told before its time');
    await page.locator(`[data-testid=replay-now][data-window="${there.now.at}"]`).waitFor({timeout:15000});
    for(const model of offered.models){await id(`replay-model-${model.id}`).click();const m=there.models[model.id];
      assert.equal(await id('replay-now').getAttribute('data-score'),String(there.now.models[model.id].score??''));
      for(const k of ['both','onlyModel','onlyRules'])assert.equal(await id(`replay-${k}`).textContent(),String(m.comparison[k]))}
    await id('replay-model-isolation-forest').click();await picture(`${recording}-1440`);
    for(const width of [820,390]){await page.setViewportSize({width,height:width===390?844:1180});await delay(300);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`sideways scrolling at ${width}`);await picture(`${recording}-${width}`)}
    await page.setViewportSize({width:1440,height:900});
    await id('replay-toggle').click();await state('playing');await track.focus();await page.keyboard.press('End');const r=await until(r=>r.state==='completed','the end');await state('completed');
    for(const model of offered.models){const cli=line(model.id,recording),m=r.models[model.id];assert.equal(m.error,null);
      assert.deepEqual(r.windows.map(w=>({at:w.at,...w.models[model.id]})),cli.series,'the player and the command line differ');
      assert.deepEqual(m.changed.map(({n,behaviours,...p})=>p),cli.unusual);assert.deepEqual([m.threshold,m.scored,m.marked,m.comparison,r.rules,r.seconds],[cli.threshold,cli.scored,cli.marked,cli.comparison,cli.rules,cli.seconds])}
    await picture(`${recording}-end`);
    report.runs.push({recording,pace:Number(pace.toFixed(2)),windows:r.windows.length,quality:r.quality,timing:r.timing,models:Object.fromEntries(Object.entries(r.models).map(([k,m])=>[k,{scored:m.scored,marked:m.marked,periods:m.periods,comparison:m.comparison,scoreMs:m.scoreMs}]))})}
  await id('replay-restart').click();await state('playing');assert((await told()).at<60);await id('replay-stop').click();await state('stopped');
  assert.equal(await live(),before,'something live changed');
  assert.deepEqual([report.external,report.errors],[0,[]]);
  const csrf=(await get('/api/v1/auth/session')).csrf_token;
  await ctx.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}});await delay(500);await browser.close()}
const done=code=>{const text=JSON.stringify(report,null,1);fs.writeFileSync(path.join(out,'report.json'),text);console.log(text);process.exit(code)};
main().then(()=>done(0),e=>{report.failed=String(e.message).slice(0,400);done(1)});
