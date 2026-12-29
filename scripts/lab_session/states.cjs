// Browser side of states.py: signs in, asks the server for a state, photographs it and checks its layout.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',out=process.argv[2],baseline=process.argv[3]==='baseline';
const MAIN=[[1920,1080],[1440,900],[820,1180],[390,844]],ALL=[...MAIN,[1366,768],[1280,800],[1024,768],[768,1024],[360,800]];
const ZOOM=[[1152,720,'yakinlastirma-125'],[960,600,'yakinlastirma-150']];   // what 1440x900 becomes at 125 % and 150 % browser zoom
const LABEL='TEST / OFFLINE · kurgulanmış veri, gerçek ağ trafiği değil';
const server=c=>process.stdout.write(`SERVER ${c}\n`);
const report={baseline,shots:0,overflow:[],outside:[],clipped:{},scrolled:{},smallTargets:{},errors:[],streams:0,maxOpenStreams:0,external:0};
// Runs in the page: what leaves its panel, what is cut off, which touch targets are under 44 px.
const audit=touch=>{const seen=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'};
  const name=e=>(e.textContent||e.getAttribute('aria-label')||e.tagName).trim().replace(/\s+/g,' ').slice(0,40);
  const all=[...document.querySelectorAll('main *')].filter(seen);
  // Text can be cut by any ancestor, not only by the element that holds it (missed in UI-02B.1). An area that scrolls is
  // reported apart: its text can be reached. SVG and the off-screen chart labels are not text blocks.
  const words=[...document.querySelectorAll('main *,.soc-sidebar *')].filter(e=>seen(e)&&getComputedStyle(e).clipPath!=='inset(50%)'&&!e.closest('svg,.sr-only,option,select')&&[...e.childNodes].some(n=>n.nodeType===3&&n.data.trim()));
  const over=(e,kinds)=>{const r=document.createRange();r.selectNodeContents(e);const t=r.getBoundingClientRect();for(let p=e;p&&p!==document.body;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(['auto','scroll'].includes(o))return kinds==='scroll'&&t.right>p.getBoundingClientRect().right+1;if(kinds==='cut'&&['hidden','clip'].includes(o)&&t.right>p.getBoundingClientRect().right+1)return true}return false};
  const cut=e=>over(e,'cut');
  return {over:document.documentElement.scrollWidth-document.documentElement.clientWidth,
    outside:all.filter(e=>e.matches('.ts-x span,.ts-y span,.cc-xaxis span,.cc-yaxis span,.topo *')).filter(e=>{const p=e.closest('section')?.getBoundingClientRect(),r=e.getBoundingClientRect();return p&&(r.right>p.right+1||r.left<p.left-1)}).map(name)
      .concat([...document.querySelectorAll('.dh-row > summary')].filter(seen).filter(e=>{const n=e.querySelector('.dh-name').getBoundingClientRect(),s=e.querySelector('.dh-state').getBoundingClientRect();return n.right>s.left+1&&n.left<s.right-1&&n.bottom>s.top+1&&n.top<s.bottom-1}).map(e=>'overlap '+name(e))),
    scrolled:[...new Set(words.filter(e=>over(e,'scroll')).map(name))],
    clipped:words.filter(cut).map(name),
    small:touch?all.filter(e=>e.matches('button,a,summary,select,input')&&!e.closest('p,li,.sr-only')).map(e=>e.matches('[type=checkbox],[type=radio]')?e.closest('label')??e:e).filter(e=>e.getBoundingClientRect().height<43.5).map(e=>`${name(e)} ${Math.round(e.getBoundingClientRect().height)}`):[]}};
async function main(){
  const password=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d).admin)));
  const browser=await chromium.launch(),ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR',reducedMotion:'reduce'});
  let noStream=false;
  await ctx.route('**/*',r=>{const u=new URL(r.request().url());if(u.hostname!=='127.0.0.1'){report.external++;return r.abort()}return noStream&&r.request().resourceType()==='eventsource'?r.abort():r.continue()});
  // Counts the streams that are open at the same time in this tab.
  await ctx.addInitScript(()=>{const Real=EventSource;let open=0;window.__streams={made:0,max:0};
    window.EventSource=class extends Real{constructor(...a){super(...a);window.__streams.made++;window.__streams.max=Math.max(window.__streams.max,++open)}close(){if(!this.done){this.done=true;open--}super.close()}}});
  const page=await ctx.newPage(),cdp=await ctx.newCDPSession(page);
  // The strip is added under the finished picture, so it never covers the page.
  const frame=await (await browser.newContext()).newPage();
  page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
  await page.goto(origin+'/login?next=%2Fcommand-center');await page.getByTestId('login-username').fill('admin');await page.getByTestId('login-password').fill(password);await page.getByTestId('login-password').press('Enter');
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});if(page.url().includes('/welcome'))await page.getByTestId('welcome-later').click();   // a new account's introduction (UI-03)
  await page.waitForURL('**/command-center',{timeout:30000});
  const get=async u=>(await ctx.request.get(origin+u)).json(),ids=()=>get('/api/v1/windows/ids');
  const csrf=(await get('/api/v1/auth/session')).csrf_token;
  const items=async()=>(await ids()).liveCapture.pipeline?.detectors.items;
  const save=async(file,png,w,h)=>{await frame.setViewportSize({width:w,height:h+34});
    await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 ${w<500?12:14}px/34px system-ui;color:#161100;white-space:nowrap">${LABEL}</div>`);
    await frame.screenshot({path:path.join(out,file)});report.shots++};
  const shot=async(name,{target,row,sizes=MAIN,full=[]}={})=>{for(const [width,height,suffix] of sizes){const touch=width<=820;
    await cdp.send('Emulation.setTouchEmulationEnabled',{enabled:touch,maxTouchPoints:touch?5:1});await page.setViewportSize({width,height});await delay(250);
    if(row&&width<900)await page.locator(row).evaluate(e=>e.scrollIntoView({block:'center'}));else if(target)await page.locator(target).first().evaluate(e=>e.scrollIntoView({block:'start'}));else await page.evaluate(()=>scrollTo(0,0));
    await delay(200);const a=await page.evaluate(audit,touch),id=`${name}-${suffix??`${width}x${height}`}`;
    if(a.over>0)report.overflow.push(`${id}: ${a.over}`);if(a.outside.length)report.outside.push(`${id}: ${a.outside.slice(0,4).join(' | ')}`);
    if(a.clipped.length)report.clipped[id]=[...new Set(a.clipped)].slice(0,8);if(a.scrolled.length)report.scrolled[id]=a.scrolled.slice(0,8);if(a.small.length)report.smallTargets[id]=[...new Set(a.small)].slice(0,12);
    await save(id+'.png',await page.screenshot(),width,height);
    if(full.includes(width)){const h=Math.min(6000,await page.evaluate(()=>document.documentElement.scrollHeight));report[`pageHeight:${id}`]=h;await save(id+'-tam.png',await page.screenshot({fullPage:true,clip:{x:0,y:0,width,height:h}}),width,h)}}
    await cdp.send('Emulation.setTouchEmulationEnabled',{enabled:false});await page.setViewportSize({width:1440,height:900})};
  const state=(id,s)=>page.locator(`[data-testid=detector-row][data-detector=${id}][data-state=${s}]`).waitFor({timeout:20000});
  const visit=async u=>{const s=await page.evaluate(()=>window.__streams).catch(()=>null);if(s){report.streams+=s.made;report.maxOpenStreams=Math.max(report.maxOpenStreams,s.max)}await page.goto(origin+u)};
  // LIVE-04A: quiet seconds are drawn as zero and nothing is called lost; on a phone the section being read is marked.
  const window04a=async()=>{const c=page.getByTestId('chart-pps');report.chart=await c.evaluate(e=>({points:e.dataset.points,zeros:e.dataset.zeros,missing:e.dataset.missing,note:e.querySelector('.ts-note')?.textContent??null}));
    assert.equal(report.chart.missing,'0');assert.equal(report.chart.note,null);assert.equal(await page.getByTestId('endpoint-summary').getAttribute('data-capped'),'false');
    await page.setViewportSize({width:390,height:844});await delay(600);await page.evaluate(()=>document.getElementById('alerts').scrollIntoView());
    await page.locator('[data-testid=live-sections] a[href="#alerts"][aria-current=true]').waitFor({timeout:5000});
    report.navInView=await page.locator('[data-testid=live-sections] a[href="#alerts"]').evaluate(e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth});assert(report.navInView);
    await page.setViewportSize({width:1440,height:900});await page.evaluate(()=>scrollTo(0,0))};
  const live=()=>page.locator('[data-testid=detector-summary][data-state=running]').waitFor({timeout:20000});

  await page.getByTestId('monitor-idle').waitFor({timeout:20000});await page.getByTestId('detector-summary').waitFor();await delay(1000);await shot('07-izleme-kapali',{sizes:ALL,full:[390]});
  await visit('/live');await page.locator('[data-testid=detector-health][data-state=idle]').waitFor({timeout:20000});await delay(500);await shot('07b-canli-izleme-kapali',{full:[1440]});
  server('normal');const began=Date.now();
  await state('udp_icmp_flood','warming');await delay(6000);assert((await items()).udp_icmp_flood.warmup.observedSeconds<30);
  await page.locator('[data-detector=udp_icmp_flood] > summary').click();await shot('05-isinma',{target:'#detectors',row:'[data-detector=udp_icmp_flood]'});
  await visit('/command-center');await live();await delay(1500);await shot('01b-komuta-isinma',{sizes:[[1440,900]]});
  while(Date.now()-began<50000)await delay(500);
  await visit('/live');await state('udp_icmp_flood','ok');await delay(1500);
  if(!baseline)await window04a();
  await shot('02-canli-trafik',{sizes:ALL,full:[1440,390]});await shot('03-sensor-sagligi',{target:'#quality'});await shot('04-dedektor-sagligi',{target:'#detectors'});
  if(!baseline){await visit('/live#lab');await page.locator('[data-testid=attack-lab-scenarios][open]').waitFor({timeout:20000});await delay(500);await shot('13-laboratuvar',{target:'#lab'});
    await page.setViewportSize({width:390,height:844});await delay(300);const tall=()=>page.evaluate(()=>document.documentElement.scrollHeight),open=await tall();await page.locator('[data-testid=attack-lab-scenarios] > summary').click();await delay(300);report.scenarios={open,closed:await tall()};await page.setViewportSize({width:1440,height:900})}
  await visit('/command-center');await live();await delay(2000);await shot('01-komuta-merkezi',{sizes:[...ALL,...ZOOM],full:[1440,820,390]});
  report.normal=Object.fromEntries(Object.entries(await items()).map(([k,v])=>[k,{windows:v.windows,degraded:v.degradedWindows,loss:v.capacityEvents}]));
  report.normalAlerts=(await get('/api/v1/windows/ids/alerts?source=lab_live')).total;
  if(!baseline){   // keyboard: an endpoint is reached with Tab, selected with Enter and shown with its detail
    const node=page.getByTestId('topo-node').nth(1);await page.getByTestId('topo-node').first().focus();await page.keyboard.press('Tab');
    assert(await node.evaluate(e=>e===document.activeElement&&getComputedStyle(e).outlineStyle!=='none'));await page.keyboard.press('Enter');
    assert.equal(await node.getAttribute('aria-pressed'),'true');assert((await page.getByTestId('topo-detail').textContent()).includes('paket'));report.keyboard='ok'}
  else await page.locator('.cc-node').nth(1).click();
  await shot('09-topoloji-secili',{sizes:[[1440,900],[390,844]],target:'[data-testid=panel-topology]'});
  await ctx.addCookies([{name:'agnobet-locale',value:'en',url:origin}]);await visit('/command-center');await live();await delay(1500);await shot('10-ingilizce',{sizes:[[1440,900],[1280,800],[1024,768],[390,844]]});
  await visit('/live');await delay(1500);await shot('10b-ingilizce-canli',{sizes:[[1440,900]]});await ctx.addCookies([{name:'agnobet-locale',value:'tr',url:origin}]);
  noStream=true;await visit('/command-center');await live();await delay(baseline?3000:500);if(!baseline)await page.getByTestId('cc-fallback').waitFor({timeout:20000});await shot('11-http-yedek');noStream=false;
  server('signal');await delay(2000);await visit('/command-center');await live();if(!baseline)await page.getByTestId('priority-review').waitFor({timeout:20000});await delay(3000);await shot('12-oncelikli-inceleme',{full:[1440,390]});
  server('stop');await visit('/live');await page.locator('[data-testid=detector-health][data-state=ended]').waitFor({timeout:20000});await shot('06b-son-oturum',{target:'#detectors',sizes:[[1440,900]]});
  await visit('/command-center');await page.getByTestId('monitor-idle').waitFor({timeout:20000});await delay(1000);await shot('07c-son-oturum-ozeti',{sizes:ALL});
  server('pressure');await visit('/live');await state('beacon_periodicity','loss');await delay(11000);
  await page.locator('[data-detector=beacon_periodicity] > summary').click();await shot('06-kapasite-kaybi',{target:'#detectors',row:'[data-detector=beacon_periodicity]'});
  await visit('/command-center');await page.locator('[data-testid=detector-summary] [data-value=loss]').waitFor({timeout:20000});await delay(1500);if(!baseline){report.capped=await page.getByTestId('kpi-devices').textContent();assert(report.capped.includes('8+'))}await shot('06c-komuta-kapasite-kaybi',{sizes:[[1440,900],[390,844]]});
  assert.equal((await ctx.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}})).status(),204);
  await page.locator('[data-testid=command-center][data-live=unavailable]').waitFor({timeout:30000});
  await page.locator('[data-testid=kpi-incidents][data-state=error]').waitFor({timeout:10000});await delay(1000);
  report.afterShutdown=await page.evaluate(()=>['kpi-incidents','kpi-sensors','kpi-registered','detector-summary','sidebar-capture-status','sidebar-sensor-status'].map(t=>[t,document.querySelector(`[data-testid=${t}]`)?.textContent]));
  await shot('08-baglanti-kesintisi',{sizes:ALL});
  assert.equal(report.maxOpenStreams,1);assert.deepEqual([report.external,report.errors],[0,[]]);
  if(!baseline)assert.deepEqual([report.overflow,report.outside,report.clipped,report.smallTargets],[[],[],{},{}]);
  await browser.close()}
const done=code=>{fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1));console.log(JSON.stringify(report));process.exit(code)};
main().then(()=>done(0),e=>{report.failed=String(e.message).slice(0,500);done(1)});
