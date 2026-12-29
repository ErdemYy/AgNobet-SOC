// Browser side of `states.py ... research` (MASTER-14C): the time-limited research permission inside the packaged
// application. Evidence and table are invented (`research_state.py`) and the traffic is constructed: this shows how the
// permission opens, what the screen says and every way it ends. It says nothing about a real model.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',API='/api/v1/ml/shadow',out=process.argv[2],LABEL='TEST / OFFLINE · kurgulanmış veri ve kanıt, gerçek model değil';
const server=c=>process.stdout.write(`SERVER ${c}\n`),t0=Date.now(),beside=path.dirname(out);
const report={release:null,codeSha256:null,results:[],steps:{},small:[],overflow:[],errors:[],external:0};
const step=k=>{report.steps[k]=`${((Date.now()-t0)/1000).toFixed(1)} s`};
// One line for one of the eleven conditions; `research_permit tests` reads them.
const shown=(check,what,ok)=>{report.results.push({check,what,ok:ok===true});assert.equal(ok,true,`${check}: ${what}`)};
const ADDRESS=/\b\d{1,3}(?:\.\d{1,3}){3}\b|(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}/i,PERCENT=/%\s?\d|\d\s?%/;
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch();
  const signIn=async(role,touch=false)=>{const ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR',reducedMotion:'reduce',hasTouch:touch});
    await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
    const p=await ctx.newPage();p.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
    await p.goto(origin+'/login');await p.getByTestId('login-username').fill(role);await p.getByTestId('login-password').fill(passwords[role]);await p.getByTestId('login-password').press('Enter');
    await p.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});await p.goto(origin+'/ml#shadow');await p.getByTestId('research-card').waitFor({timeout:30000});return p};
  const page=await signIn('admin',true),analyst=await signIn('analyst'),frame=await (await browser.newContext()).newPage();
  const get=async(u,p=page)=>{const r=await p.context().request.get(origin+u);assert.equal(r.status(),200,u);return r.json()};
  const view=()=>get(API),packets=async()=>(await get('/api/v1/windows/ids')).liveCapture?.pipeline?.packets??0,capture=async()=>(await get('/api/v1/windows/live')).state;
  const until=async(what,test,seconds=30)=>{const end=Date.now()+seconds*1000;for(;;){const v=await test().catch(()=>false);if(v)return v;assert(Date.now()<end,`${what} did not come`);await delay(250)}};
  const card=(p=page)=>p.getByTestId('research-card'),band=(p=page)=>p.getByTestId('research-band'),line=(p=page)=>p.getByTestId('live-line');
  const openCard=async(p=page)=>{await card(p).waitFor({timeout:15000});await delay(200);if(!await p.getByTestId('research-checks').isVisible())await card(p).locator('summary').click()};
  const code=async(id,want,p=page,seconds=15)=>{await until(`${id} ${want}`,async()=>{await openCard(p);return await p.getByTestId(id).getAttribute('data-code',{timeout:500})===want},seconds)};
  const shot=async(name,id,sizes=[[1440,900],[820,1180],[390,844]])=>{for(const [width,height] of sizes){await page.setViewportSize({width,height});
      await page.getByTestId(id).evaluate(e=>scrollTo(0,e.getBoundingClientRect().top+scrollY-130));await delay(350);
      const a=await page.evaluate(()=>({over:document.documentElement.scrollWidth-innerWidth,small:innerWidth<821?[...document.querySelectorAll(':is([data-testid=research-band],[data-testid=research-card]) :is(button,summary,label)')].filter(e=>{const b=e.getBoundingClientRect();return b.height>0&&b.height<43.5}).map(e=>`${e.textContent.slice(0,30)} ${Math.round(e.getBoundingClientRect().height)}`):[]}));
      if(a.over>0)report.overflow.push(`${name}-${width}`);report.small.push(...a.small.map(s=>`${name}-${width}: ${s}`));
      const png=await page.screenshot();await frame.setViewportSize({width,height:height+34});
      await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${width}px;height:${height}px"><div style="height:34px;padding:0 12px;font:600 ${width<500?11:14}px/34px system-ui;color:#161100;white-space:nowrap">${LABEL}</div>`);
      await frame.screenshot({path:path.join(out,`${name}-${width}.png`)})}await page.setViewportSize({width:1440,height:900})};
  // The label belongs to the screen, not to a place on it: it is in sight at the top and at the end of the page.
  const inSight=async p=>{for(const y of [0,1e6]){await p.evaluate(v=>scrollTo(0,v),y);await delay(200);
    if(!await p.getByTestId('research-label').evaluate(e=>{const b=e.getBoundingClientRect(),m=document.elementFromPoint(b.left+b.width/2,b.top+b.height/2);return b.top>=0&&b.bottom<=innerHeight&&(m===e||e.contains(m)||m?.contains(e))}))return false}await p.evaluate(()=>scrollTo(0,0));return true};
  const plain=async p=>{const text=(await band(p).innerText())+'\n'+(await line(p).count()?await line(p).innerText():'');
    const alarm=await p.evaluate(()=>{const c=document.createElement('i');c.className='text-danger';document.body.append(c);const red=getComputedStyle(c).color;c.remove();
      return [...document.querySelectorAll('[data-testid=research-band],[data-testid=research-band] *,[data-testid=live-line],[data-testid=live-line] *')].some(e=>{const s=getComputedStyle(e);return s.color===red||s.backgroundColor===red||s.stroke===red||s.fill===red})});
    return !PERCENT.test(text)&&!ADDRESS.test(text)&&!alarm};
  report.release=(await (await page.context().request.get(origin+'/health/ready')).json()).version;

  // 1. Nothing prepared: no score, no chart and no example, with monitoring and without.
  await code('research-reason','no_candidate');assert.equal(await page.getByTestId('research-open-form').count(),0);await shot('01-kapali','research-card');
  const empty=async p=>await line(p).count()===0&&await band(p).count()===0&&await p.locator('[data-testid=trial-chart]').count()===0;
  shown('nothing_stands_in','no monitoring: no score and no chart',await empty(page)&&await empty(analyst)&&!(await view()).series?.length);
  server('normal');await until('packets',async()=>await packets()>200);await delay(6000);
  shown('nothing_stands_in','monitoring without a permission: still no score and no chart',await empty(page)&&await empty(analyst)&&!(await view()).series?.length);
  server('stop');await until('stopped',async()=>!['starting','running'].includes(await capture()));step('closed and empty');

  // 2. Ten of eleven: only the measurement may be opened, and it tells no score.
  server('research-no-hour');await until('ten conditions',async()=>(await view()).research.may==='measure',15);await page.reload();await openCard();const form=page.getByTestId('research-open-form');await form.waitFor({timeout:15000});
  assert.equal(await form.getAttribute('data-purpose'),'measure');assert.equal(await page.getByTestId('research-start').isDisabled(),true);
  await page.getByTestId('research-acknowledge').check();await shot('02-olcum-izni','research-card');await page.getByTestId('research-start').click();await band().waitFor({timeout:15000});
  assert.equal(await band().getAttribute('data-state'),'measuring');assert.notEqual(await capture(),'running','opening started a capture');
  server('normal');await until('a counted window',async()=>{const v=await view();return v.diagnosis.reason==='scores_withheld'&&v.timing.latencyMs.p50!==null},60);
  const blind=JSON.stringify(await view());
  shown('nothing_stands_in','measuring: the score is neither sent nor drawn',!/"score":\s*-?\d/.test(blind)&&!blind.includes('"series"')&&await line().count()===0&&await page.getByTestId('research-measuring').isVisible());
  shown('labelled_as_research','measuring: the label is in sight, no percentage, no alarm colour',await inSight(page)&&await plain(page));await shot('03-olcum','research-band');
  const seen=await packets();await page.getByTestId('research-stop').tap();await code('research-ended','switched_off');await until('monitoring goes on',async()=>await packets()>seen);
  server('stop');step('measured, stopped by touch');

  // 3. All eleven: the administrator opens it with the keyboard alone; the analyst only looks.
  server('research-ready');await until('eleven conditions',async()=>(await view()).research.may==='show',15);await page.reload();await analyst.reload();await openCard();await openCard(analyst);await form.waitFor({timeout:15000});assert.equal(await form.getAttribute('data-purpose'),'show');
  assert.equal(await analyst.getByTestId('research-start').count(),0);assert.equal(await analyst.getByTestId('research-analyst').isVisible(),true);
  const refused=await analyst.evaluate(async([u,mark])=>{const s=await(await fetch('/api/v1/auth/session')).json();return (await fetch(u+'/research/start',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':s.csrf_token},body:JSON.stringify({purpose:'show',minutes:30,model:mark,acknowledged:true})})).status},[API,(await view()).research.model.mark]);assert.equal(refused,403);
  const files=fs.readdirSync(path.join(beside,'research-live')).sort(),until0=await capture();
  await form.getByRole('button',{name:'1 saat'}).focus();await page.keyboard.press('Enter');assert.equal(await form.getByRole('button',{name:'1 saat'}).getAttribute('aria-pressed'),'true');
  await page.getByTestId('research-acknowledge').focus();await page.keyboard.press('Space');await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(()=>document.activeElement.dataset.testid),'research-start');await shot('04-acilabilir','research-card');await page.getByTestId('research-start').focus();await page.keyboard.press('Enter');
  await band().waitFor({timeout:15000});await band(analyst).waitFor({timeout:15000});assert.equal(await analyst.getByTestId('research-stop').count(),0);
  assert.equal(await capture(),until0,'opening started a capture');assert.deepEqual(fs.readdirSync(path.join(beside,'research-live')).sort(),files,'the permission was written down');
  const left=(await view()).research.secondsLeft;assert(left>3500&&left<=3600);
  shown('nothing_stands_in','open but not monitored: the page waits, without a chart',await line().count()===0&&await page.locator('[data-testid=trial-chart]').count()===0);step('opened by keyboard');

  // 4. Usual traffic, then unusual: real numbers of the constructed table, drawn as they come.
  server('normal');await line().waitFor({timeout:75000});const points=async()=>(await view()).series[0].points.length,first=await points();
  await until('the line grows',async()=>await points()>=first+2,45);await until('a usual score',async()=>await line().getAttribute('data-state',{timeout:500})==='under',130);await line(analyst).waitFor({timeout:15000});await shot('05-olagan','live-line');
  shown('labelled_as_research','usual traffic: label in sight for both roles, no percentage, no alarm colour',await inSight(page)&&await inSight(analyst)&&await plain(page)&&await plain(analyst));step('usual');
  server('stop');await until('finished',async()=>(await view()).state==='finished');server('spread');await until('over the limit',async()=>await line().getAttribute('data-state',{timeout:500})==='over',160);
  assert((await page.getByTestId('live-reasons').innerText()).length>60,'no explanation');await shot('06-olagandan-farkli','live-line');
  shown('labelled_as_research','unusual traffic: label in sight, no percentage, no alarm colour',await inSight(page)&&await plain(page));
  await page.context().addCookies([{name:'agnobet-locale',value:'en',url:origin}]);await page.reload();await line().waitFor({timeout:15000});
  shown('labelled_as_research','English: the same',(await band().innerText()).includes('Not an alarm')&&await inSight(page)&&await plain(page));await shot('07-ingilizce','live-line',[[1440,900],[390,844]]);
  await page.context().addCookies([{name:'agnobet-locale',value:'tr',url:origin}]);await page.reload();await band().waitFor({timeout:15000});
  const v=await view(),alerts=JSON.stringify((await get('/api/v1/windows/ids/alerts')).items);assert(!ADDRESS.test(JSON.stringify(v)),'an address left the worker');
  shown('alarms_unchanged','no alert of the running application names the model',!alerts.includes('TEST-ONLY')&&!alerts.includes(v.research.model.mark));step('unusual, two languages');

  // 5. The same packets through the packaged reader: without, with, refused model, dead side process.
  server('stop');await until('finished',async()=>(await view()).state==='finished');server('research-compare');const told=path.join(beside,'research-compare.json');
  await until('the comparison',async()=>fs.existsSync(told)&&fs.readFileSync(told,'utf8').endsWith('}'),90);const c=report.compare=JSON.parse(fs.readFileSync(told,'utf8'));report.codeSha256=c.codeSha256;
  assert(c.signals>0&&c.open.scores>0,'the comparison compared nothing');shown('alarms_unchanged',`${c.signals} signals of the eight rules are the same with the permission open`,c.open.same);
  shown('failure_is_harmless','a refused model changes no signal',c.refused.same&&c.refused.scores===0&&c.refused.reasons.includes('model_digest_mismatch'));
  shown('failure_is_harmless','a dead side process changes no signal',c.crash.same&&c.crash.state==='failed');step('compared');

  // 6. The side process dies while the page looks on.
  server('shadow-broken');server('spread');await until('failed',async()=>(await view()).state==='failed',60);const n=await packets();await until('monitoring goes on',async()=>await packets()>n);
  await until('the page says so',async()=>/durdu|hata|çalışm/i.test(await page.getByTestId('ai-now').innerText()),15);await shot('08-model-durdu','research-band');
  shown('failure_is_harmless','the page says that the model stopped; monitoring goes on; the label stays',await capture()==='running'&&await inSight(page)&&await line().count()===0);
  server('stop');server('shadow-usual');step('side process died');

  // 7. Its time ends by itself, and a sign-out ends it as well.
  server('normal');await line().waitFor({timeout:75000});server('research-late');const late=Date.now();await band().waitFor({state:'detached',timeout:15000});report.endedAfterMs=Date.now()-late;
  await code('research-ended','time_ended');const n2=await packets();await until('monitoring goes on',async()=>await packets()>n2);
  shown('nothing_stands_in','after the end no score and no chart is left',await until('the line goes',async()=>await line().count()===0&&!(await view()).series?.length,15));await shot('09-suresi-doldu','research-card');server('stop');step('time ended');
  await openCard();await page.getByTestId('research-acknowledge').check();await page.getByTestId('research-start').click();await band(analyst).waitFor({timeout:15000});
  await page.getByTestId('nav-more').click();await page.getByRole('button',{name:'Çıkış yap'}).first().click();await page.waitForURL('**/login**',{timeout:20000});await code('research-ended','sign_in_ended',analyst);step('signed out');

  const again=await signIn('admin'),csrf=(await get('/api/v1/auth/session',again)).csrf_token;assert.equal(await band(again).count(),0);
  report.audit=(await get('/api/v1/admin/audit?limit=50',again).catch(()=>({items:[]}))).items?.map(i=>i.action).filter(a=>String(a).startsWith('ml.research'))??[];
  assert.deepEqual(report.overflow,[]);assert.deepEqual(report.small,[]);assert.deepEqual(report.errors,[]);assert.equal(report.external,0);
  report.shutdown=(await again.context().request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}})).status();await browser.close()}
const done=code=>{const text=JSON.stringify(report,null,1);fs.writeFileSync(path.join(out,'report.json'),text);console.log(text);process.exit(code)};
main().then(()=>done(0),e=>{report.failed=String(e.stack).slice(0,900);server('stop');done(1)});
