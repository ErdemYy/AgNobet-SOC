// Text inside an area that scrolls sideways can be reached and is not reported as cut.
// Browser side of states.py `entry`: sign-in, introduction, 404, error and refusal screens (UI-03). `entry-before`
// photographs an earlier package at the same moments and checks nothing. No password is ever visible, printed or kept.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',out=process.argv[2],before=process.argv[3]==='entry-before';
const ALL=[[360,800],[390,844],[820,1180],[1024,768],[1366,768],[1440,900],[1920,1080],[1152,720,'yakinlastirma-125'],[960,600,'yakinlastirma-150']],TWO=[[390,844],[1440,900]];
const LABEL='TEST / OFFLINE · kurgulanmış ortam, gerçek ağ trafiği değil';
const report={before,shots:0,overflow:[],smallTargets:{},cut:{},errors:[],csp:[],external:0,writes:[],checks:{}};
const audit=touch=>{const seen=e=>{const r=e.getBoundingClientRect();return r.width>1&&r.height>1&&getComputedStyle(e).visibility!=='hidden'};
  const name=e=>(e.textContent||e.getAttribute('aria-label')||e.tagName).trim().replace(/\s+/g,' ').slice(0,40);
  return {over:document.documentElement.scrollWidth-document.documentElement.clientWidth,
    cut:[...document.querySelectorAll('main *,header *')].filter(e=>seen(e)&&!e.closest('svg,.sr-only')&&[...e.childNodes].some(n=>n.nodeType===3&&n.data.trim())).filter(e=>{const r=document.createRange();r.selectNodeContents(e);if(r.getBoundingClientRect().right<=innerWidth+1)return false;for(let p=e;p;p=p.parentElement)if(['auto','scroll'].includes(getComputedStyle(p).overflowX)&&p!==document.body&&p!==document.documentElement)return false;return true}).map(name),
    small:touch?[...document.querySelectorAll('main button,main a,main summary,main input')].filter(e=>seen(e)&&!e.closest('p,li,.wl-links')).filter(e=>e.getBoundingClientRect().height<35.5).map(e=>`${name(e)} ${Math.round(e.getBoundingClientRect().height)}`):[]}};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d))));
  const browser=await chromium.launch(),frame=await (await browser.newContext()).newPage();
  const open=async()=>{const ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR',reducedMotion:'reduce'});
    await ctx.route('**/*',r=>{const u=new URL(r.request().url());if(u.hostname!=='127.0.0.1'){report.external++;return r.abort()}
      if(r.request().method()!=='GET'&&!/\/auth\/(login|logout)$/.test(u.pathname)&&u.pathname.startsWith('/api/'))report.writes.push(u.pathname);return r.continue()});
    const page=await ctx.newPage(),cdp=await ctx.newCDPSession(page);page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
    page.on('console',m=>{if(/content security policy|refused to/i.test(m.text()))report.csp.push(m.text().slice(0,160))});return {ctx,page,cdp}};
  const save=async(file,png,w,h)=>{await frame.setViewportSize({width:w,height:h+34});
    await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 ${w<500?12:14}px/34px system-ui;color:#161100;white-space:nowrap">${LABEL}</div>`);
    await frame.screenshot({path:path.join(out,file)});report.shots++};
  const shot=async({page,cdp},name,sizes=TWO)=>{for(const [width,height,suffix] of sizes){const touch=width<=820,id=`${name}-${suffix??`${width}x${height}`}`;
    await cdp.send('Emulation.setTouchEmulationEnabled',{enabled:touch,maxTouchPoints:touch?5:1});await page.setViewportSize({width,height});await page.evaluate(()=>scrollTo(0,0));await delay(250);
    const a=await page.evaluate(audit,touch);if(a.over>0)report.overflow.push(`${id}: ${a.over}`);if(a.small.length)report.smallTargets[id]=a.small.slice(0,8);if(a.cut.length)report.cut[id]=a.cut.slice(0,8);
    await save(id+'.png',await page.screenshot(),width,height)}
    await cdp.send('Emulation.setTouchEmulationEnabled',{enabled:false});await page.setViewportSize({width:1440,height:900})};
  const signIn=async(page,role)=>{await page.getByTestId('login-username').fill(role);await page.getByTestId('login-password').fill(passwords[role]);await page.getByTestId('login-password').press('Enter')};
  const menu=async p=>{if(await p.getByTestId('nav-more').getAttribute('aria-expanded')!=='true')await p.getByTestId('nav-more').click()};
  const signOut=async p=>{if(!before)await menu(p);await p.getByTestId('logout').first().click()};
  const english=ctx=>ctx.addCookies([{name:'agnobet-locale',value:'en',url:origin}]);

  // Before any sign-in
  const a=await open(),{page}=a;
  await page.goto(origin+'/');await delay(2500);await shot(a,'00-ana-sayfa');
  await page.goto(origin+'/login');await page.getByTestId('login-form').waitFor();await delay(400);await shot(a,'01-giris',before?TWO:ALL);
  if(!before){
    assert(await page.getByTestId('login-username').evaluate(e=>e===document.activeElement));
    const order=[];for(let i=0;i<3;i++){await page.keyboard.press('Tab');order.push(await page.evaluate(()=>document.activeElement.dataset.testid??document.activeElement.getAttribute('aria-pressed')))}
    report.checks.tabOrder=order;assert.equal(order[0],'login-password');assert.equal(order[2],'login-submit');
    assert(await page.evaluate(()=>getComputedStyle(document.activeElement).outlineStyle!=='none'));
    const text=await page.locator('body').innerText();assert(!/\d+(\.\d+){3}|rc\.\d/.test(text),'nothing about the system before sign-in');
  }
  // Answers of the sign-in endpoint are replaced in the browser here; the server's own limits are tested elsewhere.
  const answer=async(name,handler,wait)=>{await page.route('**/api/v1/auth/login',handler);await page.getByTestId('login-username').fill('deneme');await page.getByTestId('login-password').fill('yanlis-parola');await page.getByTestId('login-submit').click();await wait();await shot(a,name);await page.unroute('**/api/v1/auth/login')};
  const failed=()=>page.getByTestId('login-error').waitFor(),reply=(status,error,headers={})=>r=>r.fulfill({status,contentType:'application/json',headers,body:JSON.stringify({error})});
  await answer('02-giris-hatali',reply(401,'invalid_credentials'),failed);
  await page.goto(origin+'/login');await answer('03-giris-baglanti-yok',r=>r.abort('connectionrefused'),failed);
  await page.goto(origin+'/login');await answer('04-giris-sinir',reply(429,'too_many_attempts',{'Retry-After':'42'}),failed);
  if(!before){await page.goto(origin+'/login');let release;await answer('05-giris-gecikme',async r=>{await new Promise(x=>release=x);await r.abort().catch(()=>{})},()=>page.getByTestId('login-slow').filter({hasText:/\S/}).waitFor({timeout:8000}));release()}
  await page.goto(origin+'/login?reason=expired&next=%2Fsensors');await page.getByTestId('login-expired').waitFor();await shot(a,'06-giris-oturum-doldu');
  await page.goto(origin+'/olmayan-sayfa');await delay(600);await shot(a,'07-bulunamadi');
  await english(a.ctx);await page.goto(origin+'/login');await page.getByTestId('login-form').waitFor();await shot(a,'01b-giris-en');
  await a.ctx.addCookies([{name:'agnobet-locale',value:'tr',url:origin}]);

  // The analyst's first sign-in, with a deep link
  const b=await open(),q=b.page;
  await q.goto(origin+'/incidents?status=open');await q.waitForURL('**/login?next=*');await signIn(q,'analyst');
  if(before){await q.waitForURL('**/incidents*',{timeout:20000})}
  else{
    await q.waitForURL('**/welcome?step=1&next=*',{timeout:20000});await q.getByTestId('welcome').waitFor();
    assert((await q.getByTestId('welcome-role').textContent()).startsWith('Analist'));await shot(b,'10-tanitim-analist');
    await q.getByTestId('welcome-next').click();await q.waitForURL('**step=2**');await q.reload();await q.getByTestId('welcome-progress').filter({hasText:'2 / 4'}).waitFor();
    await q.getByTestId('welcome-next').click();await q.waitForURL('**step=3**');await q.goBack();await q.waitForURL('**step=2**');
    assert.equal(await q.locator('.wl a[href^="/admin"]').count(),0);
    // Interrupted: sign out, sign in again, go on at step 2 with the same deep link.
    await signOut(q);await q.waitForURL('**/login');await signIn(q,'analyst');await q.waitForURL('**/welcome?step=2*',{timeout:20000});
    await q.goto(origin+'/welcome?step=4&next=%2Fincidents%3Fstatus%3Dopen');await q.getByTestId('welcome-finish').click();await q.waitForURL('**/incidents?status=open');
    await signOut(q);await q.waitForURL('**/login');await signIn(q,'analyst');await q.waitForURL('**/live',{timeout:20000});   // finished: not opened again
    report.checks.analyst='deep link, reload, back, interruption, finish, not reopened';
  }
  await q.goto(origin+'/admin/users');await q.getByTestId('forbidden').waitFor();await shot(b,'08-yetki-yok');
  await q.goto(origin+'/sensors');await q.getByTestId('sensors-refresh').waitFor({timeout:20000});await b.ctx.clearCookies();await q.getByTestId('sensors-refresh').click();await q.getByTestId('session-expired').waitFor({timeout:20000});await shot(b,'09-oturum-bitti');

  // The administrator
  const c=await open(),p=c.page;
  await p.goto(origin+'/login?next='+encodeURIComponent('//evil.example'));await signIn(p,'admin');if(before)await p.waitForURL('**/command-center',{timeout:20000});
  if(!before){
    await p.waitForURL(origin+'/welcome?step=1',{timeout:20000});await p.getByTestId('welcome').waitFor();await shot(c,'11-tanitim-1',ALL);
    await p.keyboard.press('Tab');await p.getByTestId('welcome-next').focus();await p.keyboard.press('Enter');await p.waitForURL('**step=2**');
    await p.waitForFunction(()=>document.activeElement?.id==='welcome-title');
    await p.waitForFunction(()=>!document.querySelector('[data-testid=welcome-readiness] [data-state=checking]'),null,{timeout:20000});
    report.checks.readiness=await p.locator('[data-testid=welcome-readiness] > div').evaluateAll(es=>es.map(e=>`${e.dataset.testid}: ${e.dataset.state}`));
    await shot(c,'12-tanitim-2',ALL);await p.getByTestId('welcome-next').click();await p.waitForURL('**step=3**');await shot(c,'13-tanitim-3',ALL);
    await p.getByTestId('welcome-next').click();await p.waitForURL('**step=4**');await p.locator('.wl-guide summary').click();await shot(c,'14-tanitim-4',ALL);
    await p.goto(origin+'/welcome?step=2');await p.getByTestId('welcome-later').click();await p.waitForURL('**/live');
    await menu(p);await p.locator('[data-testid=nav-welcome]:visible').click();await p.waitForURL('**/welcome');
    await english(c.ctx);await p.goto(origin+'/welcome?step=2');await p.waitForFunction(()=>!document.querySelector('[data-testid=welcome-readiness] [data-state=checking]'));await shot(c,'12b-tanitim-2-en');
    await c.ctx.addCookies([{name:'agnobet-locale',value:'tr',url:origin}]);
    const kept=await p.evaluate(()=>JSON.stringify({...localStorage,...sessionStorage}));assert(!Object.values(passwords).some(x=>kept.includes(x)));assert(!/admin|csrf/i.test(kept));report.checks.storage=Object.keys(JSON.parse(kept)).map(k=>k.replace(/[0-9a-f-]{20,}/,'<id>'));
    const known=report.errors.length;await p.goto(origin+'/telemetry');await p.getByTestId('telemetry-state').waitFor();
    await p.evaluate(()=>{window.__map=Array.prototype.map;Array.prototype.map=()=>{throw new Error('test')}});await p.getByTestId('nav-devices').click().catch(()=>{});
    const broken=await p.getByTestId('error-screen').waitFor({timeout:6000}).then(()=>true,()=>false);await p.evaluate(()=>{Array.prototype.map=window.__map});if(broken){await shot(c,'15-hata');report.checks.errorScreen='shown'}else report.checks.errorScreen='not triggered';
    report.errors.length=known;
    assert.deepEqual(report.writes,[],'the introduction only reads');
  }
  // The same screens as the analyst sees them; what only an administrator may open is refused above (08).
  if(!before){const d=await open();await d.page.goto(origin+'/login');await signIn(d.page,'analyst');await d.page.waitForURL('**/live',{timeout:20000});
    for(const u of ['command-center','live','live/traffic','live/lab','devices','threats','telemetry','orbital','sensors','detections','incidents','intelligence','ml','model-lab','demo']){
      await d.page.goto(origin+'/'+u);await d.page.locator('h1').first().waitFor({timeout:15000});await delay(900);
      if(await d.page.getByTestId('forbidden').count())(report.checks.analystRefused??=[]).push(u);await shot(d,'21-analist-'+u.replace('/','-'))}
    await d.ctx.close()}
  // Every other screen once, to look for remains of the earlier interface.
  for(const u of ['overview','command-center','live','live/traffic','live/lab','devices','threats','telemetry','orbital','sensors','detections','incidents','intelligence','ml','model-lab','demo','admin/users','admin/audit','admin/tablet']){
    await p.goto(origin+'/'+u);await p.locator('h1').first().waitFor({timeout:15000});await delay(900);await shot(c,'20-'+u.replace('/','-'))}
  const csrf=(await (await c.ctx.request.get(origin+'/api/v1/auth/session')).json()).csrf_token;
  report.checks.shutdown=(await c.ctx.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{'X-CSRF-Token':csrf,Origin:origin}})).status();
  report.passwordsInReport=Object.values(passwords).some(x=>JSON.stringify(report).includes(x));assert(!report.passwordsInReport);
  fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1));console.log(JSON.stringify({...report,smallTargets:Object.keys(report.smallTargets).length,cut:Object.keys(report.cut)}).replace(/[^\x20-\x7e]/g,'?'));await browser.close();
  if(!before){assert.deepEqual([report.overflow,report.errors,report.csp,report.external],[[],[],[],0]);assert.deepEqual(report.cut,{})}
}
main().then(()=>process.exit(0),e=>{console.log(JSON.stringify(report.checks));console.log(String(e?.stack??e).slice(0,1500));process.exit(1)});
