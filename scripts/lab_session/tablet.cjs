// Browser side of `states.py ... tablet`: how long the live page is while a test runs, for an old and a new package alike (B16, B9).
// Same constructed records, role, language, window and user path on both. The lab's answers are given here; no test is started.
// Since MASTER-08 the readings are on /live/traffic and the test on /live/lab; both are measured, an earlier package only on /live.
// Nothing is folded or opened by this script except what a user's click does; every section keeps the product's own default.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',out=process.argv[2],before=process.argv[3]==='tablet-before';
const SIZES=[[360,800],[390,844],[768,1024],[820,1180],[1024,768],[1366,768],[1440,900],[1920,1080],[656,944,'820x1180-125'],[547,787,'820x1180-150'],[1093,614,'1366x768-125'],[911,512,'1366x768-150']];
const LAB='/api/v1/windows/live/attack-lab',LABEL='TEST / OFFLINE · kurgulanmış veri, gerçek ağ trafiği değil';
const server=c=>process.stdout.write(`SERVER ${c}\n`);
const report={before,heights:{},sections:{},rows:{},first:{},reach:{},overflow:[],clipped:{},covered:[],small:{},focus:{},errors:[],external:0};
// Runs in the page. Sections are the blocks that a reader sees; a section inside another one is not counted twice.
const measure=()=>{const h=e=>Math.round(e.getBoundingClientRect().height),seen=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&(!e.checkVisibility||e.checkVisibility({contentVisibilityAuto:true}))};
  const pick={banner:'.lns-banner',kpis:'.lns-kpis',quality:'#quality',events:'[data-testid=security-events]',timeline:'[data-testid=timeline]',pps:'section[aria-labelledby=lns-pps]',bps:'[data-testid=panel-bps]',protocols:'[data-testid=protocols]',devices:'[data-testid=devices]',pairs:'[data-testid=pairs]',connections:'[data-testid=connections]',measurements:'[data-testid=measurement-history]',capture:'#capture',engines:'[data-testid=engine-status]',detectors:'#detectors',alerts:'#alerts',lab:'#lab',research:'[data-testid=research-details]'};
  const sections={};for(const [k,s] of Object.entries(pick)){const e=document.querySelector(s);sections[k]=e&&seen(e)?h(e):null}
  const inView=e=>{const r=e.getBoundingClientRect(),bar=document.querySelector('.sb')?.getBoundingClientRect().top??innerHeight;return seen(e)&&r.top>=0&&r.bottom<=Math.min(innerHeight,bar)+1};
  return {height:document.documentElement.scrollHeight,sections,
    rows:[...document.querySelectorAll('main tbody tr, main .lns-bars li, main [data-testid=detector-row]')].filter(seen).length,
    first:[...document.querySelectorAll('main :is(a,button,summary,select,input):not([tabindex="-1"])')].filter(inView).length,
    firstReadings:[...document.querySelectorAll('main .lns-kpi, main .ts, main [data-testid=quality-facts] div')].filter(inView).length,
    closed:[...document.querySelectorAll('main details:not([open])')].filter(seen).map(d=>d.dataset.testid||d.closest('[data-testid]')?.dataset.testid||'?')}};
const audit=touch=>{const seen=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'},name=e=>(e.textContent||e.tagName).trim().replace(/\s+/g,' ').slice(0,40);
  const words=[...document.querySelectorAll('main *')].filter(e=>seen(e)&&getComputedStyle(e).clipPath!=='inset(50%)'&&!e.closest('svg,.sr-only,option,select')&&[...e.childNodes].some(n=>n.nodeType===3&&n.data.trim()));
  const cut=e=>{const r=document.createRange();r.selectNodeContents(e);const t=r.getBoundingClientRect();for(let p=e;p&&p!==document.body;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(['auto','scroll'].includes(o))return false;if(['hidden','clip'].includes(o)&&t.right>p.getBoundingClientRect().right+1)return true}return false};
  const panels=[...document.querySelectorAll('main .lns-panel, main .soc-panel')].filter(seen).map(e=>[e,e.getBoundingClientRect()]),laps=[];
  for(let i=0;i<panels.length;i++)for(let j=i+1;j<panels.length;j++){const [a,p]=panels[i],[b,q]=panels[j];if(!a.contains(b)&&!b.contains(a)&&p.right>q.left+1&&q.right>p.left+1&&p.bottom>q.top+1&&q.bottom>p.top+1)laps.push(name(a)+' × '+name(b))}
  return {over:document.documentElement.scrollWidth-document.documentElement.clientWidth,clipped:[...new Set(words.filter(cut).map(name))].concat(laps),
    small:touch?[...document.querySelectorAll('main :is(button,a,summary,select,input), .sb button')].filter(e=>seen(e)&&!e.closest('p,li,.sr-only')).map(e=>e.matches('[type=checkbox],[type=radio]')?e.closest('label')??e:e).filter(e=>e.getBoundingClientRect().height<43.5).map(name):[]}};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch();let testing=false;
  const ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR',reducedMotion:'reduce'});
  await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
  await ctx.route('**'+LAB,async r=>{const s=await(await r.fetch()).json();if(testing)s.running={scenario:'normal',phase:'attacking',startedAt:new Date().toISOString(),expectedSeconds:25};return r.fulfill({json:s})});
  await ctx.route('**'+LAB+'/run',r=>{testing=true;return r.fulfill({status:202,json:{}})});   // the user's own click, answered here
  const page=await ctx.newPage(),cdp=await ctx.newCDPSession(page),frame=await (await browser.newContext()).newPage();page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
  await page.goto(origin+'/login?next=%2Flive');await page.getByTestId('login-username').fill('admin');await page.getByTestId('login-password').fill(passwords.admin);await page.getByTestId('login-password').press('Enter');
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});if(page.url().includes('/welcome'))await page.getByTestId('welcome-later').click();await page.waitForURL('**/live',{timeout:30000});
  const save=async(file,png,w,h)=>{await frame.setViewportSize({width:w,height:h+34});await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 ${w<500?12:14}px/34px system-ui;color:#161100;white-space:nowrap">${LABEL}</div>`);await frame.screenshot({path:path.join(out,file)})};
  const size=async(width,height)=>{await cdp.send('Emulation.setTouchEmulationEnabled',{enabled:width<=1024,maxTouchPoints:width<=1024?5:1});await page.setViewportSize({width,height})};
  const note=async(id,touch)=>{const m=await page.evaluate(measure),a=await page.evaluate(audit,touch);report.heights[id]=m.height;report.sections[id]=m.sections;report.rows[id]=m.rows;report.first[id]={controls:m.first,readings:m.firstReadings};
    if(a.over>0)report.overflow.push(`${id}: ${a.over}`);if(a.clipped.length)report.clipped[id]=a.clipped.slice(0,8);if(a.small.length)report.small[id]=[...new Set(a.small)].slice(0,8);return m};
  const READ=before?'/live':'/live/traffic',LABPAGE=before?'/live':'/live/lab';
  server('normal');if(!before)await page.goto(origin+READ);await page.locator(before?'[data-testid=kpi-packets]':'[data-testid=mode-badge][data-mode=isolated_lab]').waitFor({timeout:30000});await delay(20000);   // charts and tables are filled
  const scenarios=page.getByTestId('attack-lab-scenarios'),open=()=>scenarios.evaluate(e=>e.open);
  for(const [locale,sizes] of [['tr',SIZES],['en',[[390,844],[820,1180],[1440,900]]]]){
    await ctx.addCookies([{name:'agnobet-locale',value:locale,url:origin}]);
    for(const [width,height,suffix] of sizes){const id=`${locale}-${suffix??`${width}x${height}`}`,compact=width<1024;testing=false;await size(width,height);
      const stopInReach=async at=>{for(const part of [0,.5,1]){await page.evaluate(p=>scrollTo(0,document.documentElement.scrollHeight*p),part);await delay(120);
          if(!await page.evaluate(()=>{const e=document.querySelector('[data-testid=session-bar-stop]'),b=e.getBoundingClientRect();return b.top>=0&&b.bottom<=innerHeight&&e.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))}))report.covered.push(`${at}@${part}`)}
        const under=await page.evaluate(()=>document.querySelector('.soc-footer p:last-child').getBoundingClientRect().bottom-document.querySelector('.sb').getBoundingClientRect().top);if(under>0)report.covered.push(`${at} footer ${Math.round(under)}`)};
      await page.goto(origin+READ);await page.locator('[data-testid=detector-row]').first().waitFor({timeout:20000});await delay(900);
      await note(`${id} izleme`,compact);
      if(!before&&compact){await page.getByTestId('session-bar-stop').waitFor({timeout:10000});await stopInReach(`${id} izleme`);await page.evaluate(()=>scrollTo(0,0))}
      if(!before)await page.goto(origin+LABPAGE);await page.getByTestId('attack-lab').waitFor({timeout:20000});await delay(500);
      await scenarios.locator('> summary').click();assert(await open());await page.getByTestId('attack-run-normal').click();   // the real path: open, start
      await page.getByTestId('attack-lab-running').waitFor({timeout:10000});await delay(700);
      if(compact)assert.equal(await open(),false,`${id}: the list did not fold`);
      await page.evaluate(()=>scrollTo(0,0));await delay(400);const m=await note(id,compact);report.reach[id]={closedSections:m.closed,clicksToAnyDetail:1};
      if(width===820&&!suffix||width===390||width===1440){await save(`${id}-ilk-ekran.png`,await page.screenshot(),width,height);const h=await page.evaluate(()=>document.documentElement.scrollHeight);await save(`${id}-tam.png`,await page.screenshot({fullPage:true}),width,h)}
      if(compact){   // stop is in reach everywhere and hides nothing at the end
        await stopInReach(id);
        // The user opens the list again: it stays open through the next readings, and the last row can be reached.
        await scenarios.locator('> summary').focus();await page.keyboard.press('Enter');assert(await open());await delay(3500);assert(await open(),`${id}: a reading closed it`);
        report.focus[id]=await scenarios.locator('> summary').evaluate(e=>e===document.activeElement);
        await note(`${id} yeniden açık`,compact);
        const last=scenarios.locator('tbody tr').last(),free=()=>last.evaluate(e=>{const r=e.getBoundingClientRect(),b=document.querySelector('.sb').getBoundingClientRect();return r.bottom<=b.top+1||r.top<b.top});await last.scrollIntoViewIfNeeded();
        // A short page counts the row as visible behind the bar and does not move; the reader then scrolls on.
        if(!await free()){await page.evaluate(()=>scrollTo(0,document.documentElement.scrollHeight));await delay(150);if(!await free())report.covered.push(`${id} last row`)}}
    }}
  const csrf=(await(await ctx.request.get(origin+'/api/v1/auth/session')).json()).csrf_token;server('stop');
  assert.equal((await ctx.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}})).status(),204);
  assert.deepEqual([report.external,report.errors],[0,[]]);if(!before)assert.deepEqual([report.overflow,report.clipped,report.covered,report.small],[[],{},[],{}]);
  await browser.close()}
const done=code=>{fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1));console.log(JSON.stringify({heights:report.heights,overflow:report.overflow,clipped:report.clipped,covered:report.covered,small:report.small,failed:report.failed}));process.exit(code)};
main().then(()=>done(0),e=>{report.failed=String(e.message).slice(0,600);done(1)});
