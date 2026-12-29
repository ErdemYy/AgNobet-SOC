// Browser side of states.py `link`: a tablet is added to the packaged application with the code of the PC and follows it through the real
// link (TLS, one-time code, device cookie, its own sign-in, forwarding, event stream). Tailscale is a double and the link listens on
// loopback here, never on a network. This is a browser at tablet size, not a physical tablet and not the tablet application.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const pc='http://127.0.0.1:47631',tab='https://127.0.0.1:47643',out=process.argv[2];
const PAGES=['live','live/traffic','live/lab','devices','threats','command-center','telemetry','orbital','sensors','detections','incidents','intelligence','ml','model-lab','demo','overview','welcome','admin/audit'];
const LABEL='TEST / OFFLINE · kurgulanmış veri, tablet ölçüsünde tarayıcı',report={shots:0,errors:[],external:0,pages:{},refused:{}};
const json=async r=>[r.status(),(await r.json().catch(()=>({}))).error];
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch(),frame=await (await browser.newContext()).newPage();
  const open=async(options,origin)=>{const ctx=await browser.newContext({locale:'tr-TR',reducedMotion:'reduce',...options});await ctx.addCookies([{name:'agnobet-locale',value:'tr',url:origin}]);
    await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname==='127.0.0.1')return r.continue();report.external++;return r.abort()});
    const page=await ctx.newPage();page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));return page};
  const shot=async(page,name)=>{const {width:w,height:h}=page.viewportSize(),png=await page.screenshot();await frame.setViewportSize({width:w,height:h+34});
    await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 14px/34px system-ui;color:#161100">${LABEL}</div>`);
    await frame.screenshot({path:path.join(out,`${name}-${w}x${h}.png`)});report.shots++};
  const closed=()=>fetch('http://127.0.0.1:47643/').then(()=>false,e=>e.cause?.code==='ECONNREFUSED');
  const desk=await open({viewport:{width:1440,height:900}},pc);
  await desk.goto(pc+'/login?next=%2Fadmin%2Ftablet');await desk.locator('[data-testid=login-submit]:enabled').waitFor({timeout:20000});
  await desk.getByTestId('login-username').fill('admin');await desk.getByTestId('login-password').fill(passwords.admin);await desk.getByTestId('login-password').press('Enter');
  await desk.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});await desk.goto(pc+'/admin/tablet');
  await desk.getByTestId('tablet-add').waitFor({timeout:20000});await shot(desk,'01-bilgisayar-tablet-yok');
  report.closedBefore=await closed();assert.ok(report.closedBefore,'nothing may listen before a tablet is added');
  await desk.getByTestId('tablet-add').click();const digits=(await desk.getByTestId('tablet-code').textContent({timeout:30000})).replace(/\D/g,'');assert.equal(digits.length,16);
  await shot(desk,'02-bilgisayar-kod');process.stdout.write('SERVER signal\n');process.stdout.write('SERVER normal\n');

  const upright=await open({viewport:{width:820,height:1180},hasTouch:true,isMobile:true,ignoreHTTPSErrors:true},tab),ctx=upright.context();
  report.unknown=await json(await ctx.request.get(tab+'/live'));assert.deepEqual(report.unknown,[401,'tablet_not_paired']);
  const send=code=>ctx.request.post(tab+'/__tablet/pair',{form:{code},maxRedirects:0});
  assert.deepEqual(await json(await send('00000000')),[401,'code_invalid']);assert.equal((await send(digits.slice(7,15))).status(),303);
  await desk.getByTestId('tablet-done').waitFor({timeout:10000});await shot(desk,'03-bilgisayar-eklendi');
  // No password: the first page is the monitoring page, signed in as the administrator, next to the sign-in of the PC.
  await upright.goto(tab+'/');assert.equal(new URL(upright.url()).pathname,'/live');
  const wide=await ctx.newPage();await wide.setViewportSize({width:1180,height:820});await wide.goto(tab+'/login');assert.equal(new URL(wide.url()).pathname,'/live');
  assert.equal((await desk.context().request.get(pc+'/api/v1/auth/session')).status(),200,'the PC stays signed in');
  for(const [t,name] of [[upright,'dik'],[wide,'yatay']]){
    await t.locator('[data-testid=monitor]:is([data-phase=on],[data-phase=test])').waitFor({timeout:40000});await delay(6000);await shot(t,`04-izleme-${name}`);
    for(const p of PAGES){const r=await t.goto(`${tab}/${p}`);await t.locator('main h1').first().waitFor({timeout:20000});await delay(700);
      const s=await t.evaluate(()=>({over:document.documentElement.scrollWidth-document.documentElement.clientWidth,h1:document.querySelector('main h1').textContent.trim(),pcOnly:document.querySelectorAll('[data-testid=quit],[data-testid=nav-users],[data-testid=nav-tablet]').length}));
      report.pages[`${name}:${p}`]={status:r.status(),...s};assert.equal(r.status(),200,p);assert.ok(s.over<=0,`${p} is ${s.over} px too wide`);assert.equal(s.pcOnly,0,`${p} offers what stays on the PC`);
      if(['devices','threats','ml'].includes(p))await shot(t,`05-${p}-${name}`)}}
  await wide.goto(tab+'/live');
  report.stream=await wide.evaluate(async()=>{const ctl=new AbortController(),r=await fetch('/api/v1/live/stream',{headers:{Accept:'text/event-stream'},signal:ctl.signal}),rd=r.body.getReader(),at=[];const end=Date.now()+4500;
    while(Date.now()<end){const {done}=await rd.read();if(done)break;at.push(Date.now())}ctl.abort();return {status:r.status,pieces:at.length,spread:at.at(-1)-at[0]}});
  assert.ok(report.stream.status===200&&report.stream.pieces>=3&&report.stream.spread>1500,JSON.stringify(report.stream));
  report.refused=await wide.evaluate(async()=>{const {csrf_token}=await (await fetch('/api/v1/auth/session')).json(),o={};
    for(const [m,u] of [['POST','/api/v1/auth/login'],['POST','/api/v1/auth/logout'],['POST','/api/v1/admin/tablet/remove'],['POST','/api/v1/windows/shutdown'],['POST','/api/v1/admin/users'],['PATCH','/api/v1/admin/users/x']]){
      const r=await fetch(u,{method:m,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf_token},body:'{}'});o[`${m} ${u}`]=[r.status,(await r.json()).error]}return o});
  for(const [k,v] of Object.entries(report.refused))assert.deepEqual(v,[403,'computer_only'],k);
  // The administrator stops monitoring from the tablet; the PC sees it.
  await wide.locator('[data-testid=monitor-action]:enabled').click();await wide.locator('[data-testid=monitor][data-phase=off]').waitFor({timeout:20000});
  await desk.goto(pc+'/live');await desk.locator('[data-testid=monitor][data-phase=off]').waitFor({timeout:20000});report.stoppedFromTablet=true;

  await desk.goto(pc+'/admin/tablet');await desk.locator('[data-testid=tablet-remove]:enabled').click({timeout:20000});await desk.getByTestId('tablet-done').waitFor({timeout:10000});
  for(let i=0;i<40&&!await closed();i++)await delay(250);report.closedAfter=await closed();assert.ok(report.closedAfter,'the link closes with the last tablet');
  assert.equal(report.external,0);assert.deepEqual(report.errors,[]);
  const csrf=(await (await desk.context().request.get(pc+'/api/v1/auth/session')).json()).csrf_token;
  assert.equal((await desk.context().request.post(pc+'/api/v1/windows/shutdown',{data:{},headers:{Origin:pc,'X-CSRF-Token':csrf}})).status(),204);
  fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1)+'\n');console.log(JSON.stringify({shots:report.shots,pages:Object.keys(report.pages).length,stream:report.stream,refused:Object.keys(report.refused).length,stopped:report.stoppedFromTablet,closedAfter:report.closedAfter,external:report.external,errors:report.errors}));await browser.close();
}
main().then(()=>process.exit(0)).catch(e=>{console.error(String(e).slice(0,700));fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1)+'\n');process.exit(1)});
