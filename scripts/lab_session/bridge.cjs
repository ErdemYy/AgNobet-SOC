// Browser side of states.py `bridge`: a tablet follows the packaged application through the real read-only bridge (TLS, pairing code,
// device cookie, forwarding, event stream). The bridge listens on loopback here, never on a network. This is a browser at tablet size,
// not a physical tablet.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const pc='http://127.0.0.1:47631',tab='https://127.0.0.1:47643',out=process.argv[2];
const PAGES=['command-center','live','telemetry','orbital','sensors','detections','incidents','intelligence','ml','model-lab','demo','overview','welcome'],ADMIN=['admin/users','admin/audit','admin/tablet'];
const LABEL='TEST / OFFLINE · kurgulanmış veri, tablet ölçüsünde tarayıcı',report={shots:0,errors:[],external:0,pages:{},refused:{},stream:{}};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch(),frame=await (await browser.newContext()).newPage();
  const open=async(options,origin)=>{const ctx=await browser.newContext({locale:'tr-TR',reducedMotion:'reduce',...options});await ctx.addCookies([{name:'agnobet-locale',value:'tr',url:origin}]);
    await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname==='127.0.0.1')return r.continue();report.external++;return r.abort()});
    const page=await ctx.newPage();page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));return page};
  const shot=async(page,name)=>{const {width:w,height:h}=page.viewportSize(),png=await page.screenshot();await frame.setViewportSize({width:w,height:h+34});
    await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 14px/34px system-ui;color:#161100">${LABEL}</div>`);
    await frame.screenshot({path:path.join(out,`${name}-${w}x${h}.png`)});report.shots++};
  const signIn=async(page,user)=>{await page.locator('[data-testid=login-submit]:enabled').waitFor({timeout:20000});await page.getByTestId('login-username').fill(user);await page.getByTestId('login-password').fill(passwords[user]);await page.getByTestId('login-password').press('Enter');await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000})};
  // The administrator opens the bridge on the PC.
  const desk=await open({viewport:{width:1440,height:900}},pc);await desk.goto(pc+'/login?next=%2Fadmin%2Ftablet');await signIn(desk,'admin');await desk.goto(pc+'/admin/tablet');
  assert.equal(await desk.getByTestId('tablet-notice').count(),0,'the PC must not call itself a tablet');
  await desk.getByTestId('tablet-start').click();assert.equal(await desk.getByTestId('tablet-address').textContent({timeout:30000}),'127.0.0.1:47643');
  let old='';   // the used code stays on the page until the new one arrives
  const code=async()=>{await desk.getByTestId('tablet-pair').click();for(let i=0;;i++){const c=desk.getByTestId('tablet-code'),v=await c.count()?(await c.textContent()).replace(/\D/g,''):'';if(v.length===8&&v!==old)return old=v;assert(i<50,'no new pairing code');await delay(200)}};
  process.stdout.write('SERVER signal\n');process.stdout.write('SERVER normal\n');
  for(const [user,viewport] of [['analyst',{width:820,height:1180}],['admin',{width:1180,height:820}]]){
    const t=await open({viewport,hasTouch:true,isMobile:true,ignoreHTTPSErrors:true},tab);
    await t.goto(tab+'/overview');assert.equal(new URL(t.url()).pathname,'/__tablet/pair','an unpaired tablet sees only the pairing page');if(user==='analyst')await shot(t,'01-eslestirme');
    await t.locator('input[name=code]').fill('00000000');await t.locator('button').click();await t.locator('.e').waitFor();
    await t.locator('input[name=code]').fill(await code());await t.locator('button').click();await t.getByTestId('login-username').waitFor({timeout:20000});
    assert.equal(new URL(t.url()).searchParams.get('next'),'/command-center');if(user==='analyst')await shot(t,'02-giris');
    await signIn(t,user);if(user==='analyst'){await t.waitForURL('**/welcome**',{timeout:20000});await t.getByTestId('welcome-later').click()}await t.waitForURL('**/command-center',{timeout:20000});   // the introduction opens on an account's first sign-in only
    // One session per account: the administrator on the tablet ends the one on the PC, and with it the monitoring.
    if(user==='admin'){report.pcSessionAfterAdminTablet=(await desk.context().request.get(pc+'/api/v1/auth/session')).status();assert.equal(report.pcSessionAfterAdminTablet,401);process.stdout.write('SERVER normal\n')}
    // The installed v1.4.0 viewer starts on the old page by itself.
    const old=await t.context().newPage();await old.goto(tab+'/overview');report[`oldViewer:${user}`]=new URL(old.url()).pathname;assert.equal(report[`oldViewer:${user}`],'/command-center');await old.close();
    await t.locator('.topo').first().waitFor({timeout:40000});await delay(user==='analyst'?30000:8000);await shot(t,`03-komuta-${user}`);
    for(const p of [...PAGES,...(user==='admin'?ADMIN:[])]){
      const r=await t.goto(`${tab}/${p}`);await t.locator('main h1').first().waitFor({timeout:20000});await delay(900);
      const state=await t.evaluate(()=>({over:document.documentElement.scrollWidth-document.documentElement.clientWidth,h1:document.querySelector('main h1')?.textContent.trim(),notice:document.querySelectorAll('[data-testid=tablet-notice]').length}));
      report.pages[`${user}:${p}`]={status:r.status(),...state};assert.equal(r.status(),200,p);assert.ok(state.over<=0,`${p} is ${state.over} px too wide`);assert.equal(state.notice,1,`${p} has no read-only notice`);
      if(['live','detections','ml'].includes(p))await shot(t,`04-${p}-${user}`)}
    // Two seconds of the live stream arrive piece by piece, and every action is refused by the bridge itself.
    report.stream[user]=await t.evaluate(async()=>{const ctl=new AbortController(),r=await fetch('/api/v1/live/stream',{headers:{Accept:'text/event-stream'},signal:ctl.signal}),rd=r.body.getReader(),at=[];const end=Date.now()+4500;
      while(Date.now()<end){const {done}=await rd.read();if(done)break;at.push(Date.now())}ctl.abort();return {status:r.status,pieces:at.length,spread:at.at(-1)-at[0]}});
    assert.ok(report.stream[user].status===200&&report.stream[user].pieces>=3&&report.stream[user].spread>1500,JSON.stringify(report.stream[user]));
    report.refused[user]=await t.evaluate(async()=>{const o={};for(const [m,u] of [['POST','/api/v1/live/authorizations'],['POST','/api/v1/admin/tablet/start'],['POST','/api/v1/windows/shutdown'],['PATCH','/api/v1/incidents/x'],['DELETE','/api/v1/admin/users/x']]){const r=await fetch(u,{method:m,headers:{'Content-Type':'application/json'},body:'{}'});o[`${m} ${u}`]=[r.status,(await r.json()).error]}return o});
    for(const [k,v] of Object.entries(report.refused[user]))assert.equal(v[1],'tablet_read_only',k);
    if(user==='admin'){await desk.goto(pc+'/login?next=%2Fadmin%2Ftablet');await signIn(desk,'admin');await desk.goto(pc+'/admin/tablet');await desk.locator('[data-testid=tablet-revoke]:enabled').click({timeout:20000});await delay(1500);await t.goto(tab+'/command-center');assert.equal(new URL(t.url()).pathname,'/__tablet/pair','a revoked tablet is locked out');report.revoked=true}
  }
  process.stdout.write('SERVER stop\n');await desk.getByTestId('tablet-stop').click();await delay(1500);report.closed=await fetch('http://127.0.0.1:47643/').then(()=>false,()=>true);assert.ok(report.closed);
  assert.equal(report.external,0);assert.deepEqual(report.errors,[]);
  const csrf=(await (await desk.context().request.get(pc+'/api/v1/auth/session')).json()).csrf_token;
  assert.equal((await desk.context().request.post(pc+'/api/v1/windows/shutdown',{data:{},headers:{Origin:pc,'X-CSRF-Token':csrf}})).status(),204);
  fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1)+'\n');console.log(JSON.stringify({shots:report.shots,pages:Object.keys(report.pages).length,stream:report.stream,oldViewer:report['oldViewer:admin'],revoked:report.revoked,external:report.external,errors:report.errors}));await browser.close();
}
main().then(()=>process.exit(0)).catch(e=>{console.error(String(e).slice(0,700));fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1)+'\n');process.exit(1)});
