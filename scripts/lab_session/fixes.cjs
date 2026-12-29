// Browser side of `states.py ... fixes`: the four rc.2 fixes on constructed records, for an old and a new package alike.
// The lab panel's status is answered here ("a test runs"); no test is started and the server never hears of one.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',out=process.argv[2],before=process.argv[3]==='fixes-before';
const SIZES=[[1920,1080],[1440,900],[820,1180],[390,844],[360,800]],LABEL='TEST / OFFLINE · kurgulanmış veri, gerçek ağ trafiği değil';
const LAB='/api/v1/windows/live/attack-lab',server=c=>process.stdout.write(`SERVER ${c}\n`);
const report={before,heights:{},stop:{},capacity:{},overflow:[],small:{},covered:[],errors:[],external:0};
const sum=()=>[...document.querySelectorAll('[data-testid=detector-summary] [data-value]')].filter(e=>e.dataset.value!=='stale').map(e=>`${e.dataset.value}:${parseInt(e.textContent)}`).sort().join(' ');
const full=()=>{const n={};for(const e of document.querySelectorAll('[data-testid=detector-row]'))n[e.dataset.state]=(n[e.dataset.state]||0)+1;return Object.entries(n).map(([k,v])=>`${k}:${v}`).sort().join(' ')};
async function main(){
  const password=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d).admin)));
  const browser=await chromium.launch(),ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR',reducedMotion:'reduce'});
  let testing=false,labStop='ok',stopPosts=0,last=null,reads={};
  await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
  await ctx.route('**'+LAB,async r=>{const s=await(await r.fetch()).json();
    if(testing){s.running={scenario:'normal',phase:'attacking',startedAt:new Date().toISOString(),expectedSeconds:25}}
    if(last)s.scenarios.find(x=>x.id==='normal').last=last;return r.fulfill({json:s})});
  await ctx.route('**'+LAB+'/stop',async r=>{stopPosts++;await delay(600);if(labStop==='refused')return r.fulfill({status:409,json:{error:'lab_capture_not_running'}});if(labStop==='lost')return r.abort();
    setTimeout(()=>{testing=false;last={scenario:'normal',verdict:'cancelled',startedAt:new Date().toISOString(),durationSeconds:9,isolation:true,generator:{},error:null,expected:[],detected:[],missed:[],unexpected:[],capturedPackets:0}},4000);
    return r.fulfill({json:{}})});
  const page=await ctx.newPage(),frame=await (await browser.newContext()).newPage();
  page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
  await page.goto(origin+'/login?next=%2Fcommand-center');await page.getByTestId('login-username').fill('admin');await page.getByTestId('login-password').fill(password);await page.getByTestId('login-password').press('Enter');
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});if(page.url().includes('/welcome'))await page.getByTestId('welcome-later').click();   // a new account's introduction (UI-03)
  await page.waitForURL('**/command-center',{timeout:30000});
  const save=async(file,png,w,h)=>{await frame.setViewportSize({width:w,height:h+34});
    await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 ${w<500?12:14}px/34px system-ui;color:#161100;white-space:nowrap">${LABEL}</div>`);
    await frame.screenshot({path:path.join(out,file)})};
  const shot=async(name,{target,sizes=SIZES,tall=[],p=page}={})=>{for(const [width,height] of sizes){const id=`${name}-${width}x${height}`;
    await p.setViewportSize({width,height});await delay(250);if(target)await p.locator(target).first().evaluate(e=>e.scrollIntoView({block:'center'}));else await p.evaluate(()=>scrollTo(0,0));await delay(200);
    const a=await p.evaluate(touch=>({over:document.documentElement.scrollWidth-innerWidth,small:touch?[...document.querySelectorAll('.sb button,.sb a')].filter(e=>e.tagName==='BUTTON'&&e.getBoundingClientRect().height<44).length:0}),width<1024);
    if(a.over>0)report.overflow.push(id);if(a.small)report.small[id]=a.small;
    await save(id+'.png',await p.screenshot(),width,height);
    if(tall.includes(width)){const h=await p.evaluate(()=>document.documentElement.scrollHeight);report.heights[id]=h;await save(id+'-tam.png',await p.screenshot({fullPage:true}),width,h)}}
    await p.setViewportSize({width:1440,height:900})};
  // 1. Two windows side by side: how long do they disagree while detectors change state?
  server('normal');const other=await ctx.newPage();
  for(const [k,p] of [['command',page],['live',other]]){reads[k]=0;p.on('request',r=>{if(new URL(r.url()).pathname==='/api/v1/windows/ids')reads[k]++})}
  await Promise.all([page.goto(origin+'/command-center'),other.goto(origin+'/live')]);
  await page.locator('[data-testid=detector-summary][data-state=running]').waitFor({timeout:30000});await other.locator('[data-testid=detector-row]').first().waitFor({timeout:20000});
  const t0=Date.now();reads.command=reads.live=0;let since=0,longest=0,total=0,changes=0,prev='';
  while(Date.now()-t0<45000){const [a,b]=await Promise.all([page.evaluate(sum),other.evaluate(full)]),now=Date.now();
    if(b!==prev){changes++;prev=b}
    if(a!==b){since||=now;longest=Math.max(longest,now-since)}else if(since){total+=now-since;since=0}
    await delay(100)}
  report.sync={seconds:45,stateChanges:changes,longestDisagreementMs:longest,totalDisagreementMs:total,requests:{...reads}};
  if(!before){const at=p=>p.getByTestId('detector-read-at').getAttribute('data-read-at');const [a,b]=await Promise.all([at(page),at(other)]);report.sync.readAtDifferenceMs=Math.abs(a-b)}
  await Promise.all([page.setViewportSize({width:1440,height:900}),other.setViewportSize({width:1440,height:900})]);
  await shot('01-komuta-merkezi',{tall:[390]});
  await shot('02-dedektorler',{target:'#detectors',p:other});
  // 2. The beacon table with very few records.
  const beacon=other.locator('[data-detector=beacon_periodicity]');await beacon.locator('> summary').click();
  report.capacity.live=(await beacon.locator('[data-cell=capacity]').textContent()).trim();await shot('03-beacon-kapasitesi',{target:'[data-detector=beacon_periodicity]',p:other});await other.close();
  const real=await(await ctx.request.get(origin+'/api/v1/windows/ids')).json();report.capacity.api=real.liveCapture.pipeline.detectors.items.beacon_periodicity.ownTable;
  await page.goto(origin+'/live');
  for(const [name,own] of [['zero',{kind:'x',items:0,limit:4096}],['tiny',{kind:'x',items:1,limit:4096}],['unmeasured',undefined],['unreadable',{items:'?',limit:4096}]]){
    const h=async r=>{const s=await(await r.fetch()).json(),d=s.liveCapture.pipeline.detectors.items.beacon_periodicity;if(own)d.ownTable=own;else delete d.ownTable;return r.fulfill({json:s})};
    await page.route('**/api/v1/windows/ids',h);await page.reload();await page.locator('[data-detector=beacon_periodicity]').waitFor();
    report.capacity[name]=(await page.locator('[data-detector=beacon_periodicity] [data-cell=capacity]').textContent()).trim();
    await page.unroute('**/api/v1/windows/ids',h)}
  // 3. The live page on a phone while a test runs.
  testing=true;await page.goto(origin+'/live');await page.getByTestId('attack-lab-running').waitFor();await delay(1500);
  await shot('04-canli-test-surerken',{tall:[1440,820,390,360]});
  if(!before)for(const [width,height] of [[390,844],[360,800],[820,1180]]){await page.setViewportSize({width,height});   // reachable at every scroll position, and nothing hides under it at the end
    for(const part of [0,.5,1]){await page.evaluate(p=>scrollTo(0,document.documentElement.scrollHeight*p),part);await delay(150);
      const ok=await page.evaluate(()=>{const b=document.querySelector('[data-testid=session-bar-stop]').getBoundingClientRect();return b.bottom<=innerHeight&&b.top>=0&&document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)?.closest('[data-testid=session-bar-stop]')!=null});if(!ok)report.covered.push(`${width}@${part}`)}
    const under=await page.evaluate(()=>document.querySelector('.soc-footer p:last-child').getBoundingClientRect().bottom-document.querySelector('.sb').getBoundingClientRect().top);if(under>0)report.covered.push(`footer ${width}: ${under}`)}
  // 4. Stop: refused, connection lost, then confirmed.
  const text=async()=>(await page.getByTestId('attack-lab').textContent()).replace(/\s+/g,' ').slice(0,420),stop=()=>page.getByTestId('attack-lab-stop');
  const phone=[[390,844],[1440,900]],T='[data-testid=attack-lab-summary]';
  if(!before)for(const kind of ['refused','lost']){labStop=kind;await page.setViewportSize({width:1440,height:900});await stop().click();await page.locator(`[data-testid=attack-lab-stop-note][data-phase=${kind}]`).waitFor();await shot(`05-durdurma-${kind}`,{target:T,sizes:phone});report.stop[kind]=await page.getByTestId('attack-lab-stop-note').textContent()}
  labStop='ok';stopPosts=0;await page.setViewportSize({width:1440,height:900});const clicked=Date.now();await stop().click();
  if(!before){await page.waitForFunction(()=>document.querySelector('[data-testid=attack-lab-stop]').textContent.includes('Durduruluyor'));report.stop.textAfterMs=Date.now()-clicked}
  await stop().click({force:true,timeout:500}).catch(()=>{});await stop().click({force:true,timeout:500}).catch(()=>{});
  await delay(300);report.stop.during=await text();await shot('06-durduruluyor',{target:T,sizes:phone});report.stop.posts=stopPosts;
  report.stop.saidStoppedEarly=testing&&/Durduruldu/.test(await text());
  await page.getByTestId('attack-lab-running').waitFor({state:'detached',timeout:20000});await shot('07-durduruldu',{target:T,sizes:phone});report.stop.after=await text();if(!before){report.stop.bar=await page.getByTestId('bar-facts').textContent();assert(!report.stop.bar.includes('Test sürüyor'))}
  // The observation's own stop button, against the real server on constructed records.
  await page.getByTestId('stop-capture').click();if(!before){await page.locator('[data-testid=stop-capture-note]').waitFor();report.stop.capture=await page.getByTestId('stop-capture-note').textContent()}
  await page.locator('[data-testid=live-network-studio][data-mode=idle]').waitFor({timeout:20000});if(!before)await page.locator('[data-testid=stop-capture-note][data-phase=stopped]').waitFor({timeout:5000});
  await shot('08-gozlem-durduruldu',{sizes:[[390,844],[1440,900]],tall:[390]});
  const csrf=(await(await ctx.request.get(origin+'/api/v1/auth/session')).json()).csrf_token;
  assert.equal((await ctx.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}})).status(),204);
  assert.deepEqual([report.external,report.errors],[0,[]]);if(!before)assert.deepEqual([report.overflow,report.small,report.covered,report.stop.posts,report.stop.saidStoppedEarly],[[],{},[],1,false]);
  await browser.close()}
const done=code=>{fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1));console.log(JSON.stringify(report));process.exit(code)};
main().then(()=>done(0),e=>{report.failed=String(e.message).slice(0,600);done(1)});
