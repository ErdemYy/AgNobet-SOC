// Browser side of `states.py ... trial` (MASTER-13): real model files on real sample recordings inside the packaged
// application. The page's numbers, the server's result and the command line of this source must agree, and nothing live
// may change. The files are not in the package; without them the page has to say so, and this check fails as not ready.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{execFileSync}=require('child_process'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',URL_='/api/v1/ml/trials',out=process.argv[2],root=path.resolve(__dirname,'../..');
const report={runs:[],errors:[],external:0},RUNS=[['isolation-forest','normal-2'],['lightgbm','mixed-hide-and-seek'],['autoencoder','normal-1']];
const line=(model,recording)=>{const file=path.join(out,`cli-${model}-${recording}.json`);
  execFileSync(path.join(root,'.venv-agnobet/Scripts/python.exe'),['-W','ignore','-m','research.ai.trials','run',model,recording,'--json',file],{cwd:root,stdio:'ignore',timeout:60000,windowsHide:true});
  return JSON.parse(fs.readFileSync(file,'utf8'))};
const plain=r=>{const {timing,...rest}=r;return {...rest,first:timing.firstScoreAfterSeconds}};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch();
  const ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR',reducedMotion:'reduce'});
  await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
  const page=await ctx.newPage();page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
  const get=async u=>{const r=await ctx.request.get(origin+u);assert.equal(r.status(),200,u);return r.json()};
  await page.goto(origin+'/login');await page.getByTestId('login-username').fill('admin');await page.getByTestId('login-password').fill(passwords.admin);await page.getByTestId('login-password').press('Enter');
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});
  const live=async()=>JSON.stringify([(await get('/api/v1/windows/live')).state,(await get('/api/v1/windows/ids/alerts?source=live')).total,await get('/api/v1/ml/shadow')]);
  const before=await live(),offered=await get(URL_);assert(offered.models.every(m=>m.ready)&&offered.recordings.every(m=>m.ready),'the sample files are not on this computer');
  await page.goto(origin+'/model-lab');
  for(const [model,recording] of RUNS){
    await page.getByTestId(`trial-recording-${recording}`).click();await page.getByTestId(`trial-model-${model}`).click();await page.getByTestId('trial-start').click();
    const box=page.locator(`[data-testid=trial-result][data-model="${model}"][data-recording="${recording}"]`);await box.waitFor({timeout:60000});
    const trial=(await get(URL_)).trial,r=trial.result;assert.equal(trial.state,'completed');
    assert.deepEqual(plain(r),plain(line(model,recording)),'the package and the command line differ');
    assert.equal(await box.getAttribute('data-found'),String(r.unusual.length));
    const chart=page.getByTestId('trial-chart');assert.deepEqual([await chart.getAttribute('data-points'),await chart.getAttribute('data-missing')],[String(r.windows),String(r.windows-r.scored)]);
    await page.screenshot({path:path.join(out,`${model}-${recording}.png`),fullPage:true});
    report.runs.push({model,recording,packets:r.packets,windows:r.windows,scored:r.scored,marked:r.marked,unusual:r.unusual.length,ruleAlerts:r.rules.alerts,timing:r.timing})}
  assert.equal(await live(),before,'something live changed');
  assert.deepEqual([report.external,report.errors],[0,[]]);
  const csrf=(await get('/api/v1/auth/session')).csrf_token;
  await ctx.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}});await delay(500);await browser.close()}
const done=code=>{const text=JSON.stringify(report,null,1);fs.writeFileSync(path.join(out,'report.json'),text);console.log(text);process.exit(code)};
main().then(()=>done(0),e=>{report.failed=String(e.message).slice(0,400);done(1)});
