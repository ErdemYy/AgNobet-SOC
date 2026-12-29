// Browser side of states.py `touch` (B17): the real touch area of every control in the page's main part, on touch and
// mouse widths, in both languages. The area of a tick box is its label. A target counts only where a point really
// reaches it: something lying over it is found. `touch-before` only reports.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',out=process.argv[2],before=process.argv[3]==='touch-before';
const SIZES=[[360,800],[390,844],[820,1180],[1440,900]],LABEL='TEST / OFFLINE · kurgulanmış ortam, gerçek ağ trafiği değil';
const PAGES=['overview','command-center','live','live/traffic','live/lab','devices','threats','telemetry','orbital','sensors','detections','incidents','intelligence','ml','model-lab','demo','admin/users','admin/audit','admin/tablet'];
const PICTURES=new Set(['home','overview','live','sensors','intelligence','ml','demo']);
const report={before,target:44,shots:0,errors:[],external:0,pages:{},totals:{},taps:{},keyboard:{}};
const audit=async()=>{
  const seen=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return e.checkVisibility({contentVisibilityAuto:true,visibilityProperty:true})&&r.width>1&&r.height>1&&s.visibility!=='hidden'&&s.pointerEvents!=='none'&&!e.closest('.sr-only')};
  const name=e=>(e.getAttribute('data-testid')??(e.textContent||e.getAttribute('aria-label')||e.tagName)).trim().replace(/\s+/g,' ').slice(0,40);
  const area=e=>e.matches('[type=checkbox],[type=radio]')?e.closest('label')??e:e;
  const all=[...new Set([...document.querySelectorAll(':is(main,[role=dialog]) :is(a[href],button,summary,select,input,textarea,[role=button],[role=tab])')].filter(seen).map(area))];
  // A link inside a sentence takes the height of its line (WCAG 2.5.8, inline exception). It is counted, not judged.
  const inline=all.filter(e=>e.matches('a')&&getComputedStyle(e).display==='inline'&&e.closest('p,li')),rest=all.filter(e=>!inline.includes(e));
  const small=[],covered=[],overlap=[];
  const boxes=rest.map(e=>{const r=e.getBoundingClientRect();return {e,l:r.left+scrollX,t:r.top+scrollY,r:r.right+scrollX,b:r.bottom+scrollY}});
  for(const e of rest){const h=e.getBoundingClientRect().height,w=e.getBoundingClientRect().width;if(h<43.5||w<23.5)small.push(`${name(e)} ${Math.round(w)}x${Math.round(h)}`)}
  for(let i=0;i<boxes.length;i++)for(let j=i+1;j<boxes.length;j++){const a=boxes[i],b=boxes[j];if(a.e.contains(b.e)||b.e.contains(a.e))continue;
    const inside=(p,q)=>p.l>=q.l-1&&p.r<=q.r+1&&p.t>=q.t-1&&p.b<=q.b+1;if(inside(a,b)&&b.e.matches('input')||inside(b,a)&&a.e.matches('input'))continue;   // the show button stands in its field
    if(Math.min(a.r,b.r)-Math.max(a.l,b.l)>1&&Math.min(a.b,b.b)-Math.max(a.t,b.t)>1)overlap.push(`${name(a.e)} / ${name(b.e)}`)}
  for(const e of rest){if(e.matches(':disabled'))continue;e.scrollIntoView({block:'center',inline:'center',behavior:'instant'});const r=e.getBoundingClientRect(),x=r.left+Math.min(r.width/2,22),y=r.top+r.height/2;
    for(const dy of [-Math.min(r.height/2-2,20),Math.min(r.height/2-2,20)]){if(y+dy<0||y+dy>innerHeight)continue;const hit=document.elementFromPoint(x,y+dy);if(!hit||!(e.contains(hit)||hit.contains(e)&&getComputedStyle(e).display==='contents')){covered.push(name(e));break}}}
  scrollTo(0,0);
  return {targets:rest.length,inline:inline.length,small,covered,overlap,height:document.documentElement.scrollHeight,over:document.documentElement.scrollWidth-document.documentElement.clientWidth};
};
// Closed sections are measured as well: every one is opened.
const unfold=()=>{const all=[...document.querySelectorAll('main details:not([open])')];for(const d of all)d.open=true;return all.length>0};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d))));
  const browser=await chromium.launch(),frame=await (await browser.newContext()).newPage();
  const save=async(file,png,w,h)=>{await frame.setViewportSize({width:w,height:h+34});
    await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 ${w<500?12:14}px/34px system-ui;color:#161100;white-space:nowrap">${LABEL}</div>`);
    await frame.screenshot({path:path.join(out,file)});report.shots++};
  const open=async(width,height,locale)=>{const touch=width<=820,ctx=await browser.newContext({viewport:{width,height},locale:locale==='en'?'en-US':'tr-TR',reducedMotion:'reduce',hasTouch:touch,isMobile:touch});
    await ctx.addCookies([{name:'agnobet-locale',value:locale,url:origin}]);
    await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
    const page=await ctx.newPage();page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));return {ctx,page}};
  const first=await open(1440,900,'tr');
  await first.page.goto(origin+'/login');await first.page.getByTestId('login-username').fill('admin');await first.page.getByTestId('login-password').fill(passwords.admin);await first.page.getByTestId('login-password').press('Enter');
  await first.page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});if(first.page.url().includes('/welcome')){await first.page.getByTestId('welcome-later').click();await first.page.waitForURL(process.argv[3]==='touch-before'?'**/command-center':'**/live')}
  const cookies=(await first.ctx.cookies()).filter(c=>c.name!=='agnobet-locale');
  const measure=async([width,height],locale)=>{const {ctx,page}=await open(width,height,locale);
    for(const u of ['home',...PAGES]){
      if(u!=='home')await ctx.addCookies(cookies);
      await page.goto(origin+'/'+(u==='home'?'':u));await page.locator('h1').first().waitFor({timeout:15000});await delay(u==='home'?2200:1100);
      // The heading comes before the data: a page whose controls have not come yet must not pass as measured.
      await page.locator('main :is(a[href],button,summary,select,input,textarea)').filter({visible:true}).first().waitFor({timeout:15000});
      const states=[[u,await page.evaluate(audit)]];
      if(await page.evaluate(unfold)){await delay(400);states.push([u+'+open',await page.evaluate(audit)])}
      for(const [state,a] of states){report.pages[`${state} ${width}x${height} ${locale}`]=a;
      const t=report.totals[`${width}x${height} ${locale}`]??={targets:0,small:0,covered:0,overlap:0,over:0};for(const k of ['targets'])t[k]+=a[k];for(const k of ['small','covered','overlap'])t[k]+=a[k].length;t.over+=Math.max(0,a.over)}
      const a=states[0][1];
      if(PICTURES.has(u)&&locale==='tr'&&[390,820].includes(width)){await page.reload();await page.locator('h1').first().waitFor();await delay(1100);const h=Math.min(5000,a.height);await save(`${u}-${width}x${height}.png`,await page.screenshot({fullPage:true,clip:{x:0,y:0,width,height:h}}),width,h)}
    }
    await ctx.close()};
  // Four windows at a time: the server is one small local process. TOUCH_WINDOWS=2 when memory is short, and TOUCH_SIZES=360,390
  // measures only these widths: the four widths may be measured in several short runs, each with every condition below.
  const only=process.env.TOUCH_SIZES?.split(',').map(Number),sizes=SIZES.filter(s=>!only||only.includes(s[0]));assert(sizes.length===(only??SIZES).length,'an unknown width');report.sizes=sizes.map(s=>s[0]);
  const jobs=sizes.flatMap(s=>['tr','en'].map(l=>[s,l]));await Promise.all(Array.from({length:Number(process.env.TOUCH_WINDOWS||4)},async()=>{for(let j;(j=jobs.shift());)await measure(...j)}));

  // A finger near the edge of the area, and the keyboard. Nothing is saved or started here.
  const {ctx,page}=await open(390,844,'tr');await ctx.addCookies(cookies);
  const edge=async(box,place)=>{const e=page.locator(box).first();await e.scrollIntoViewIfNeeded();const r=await e.evaluate(n=>{(n.closest('label')??n).scrollIntoView({block:'center'});const b=(n.closest('label')??n).getBoundingClientRect();return {x:b.left,y:b.top,w:b.width,h:b.height}});await page.touchscreen.tap(r.x+Math.min(12,r.w/2),place==='top'?r.y+3:r.y+r.h-3)};
  // Since MASTER-08 the permission boxes are in the window that the power button opens, and the notice switch is on the threats page.
  for(const [u,box,opener] of [['ml','main input[type=checkbox]:enabled'],['live','[data-testid^=ack-]:enabled',before?null:'[data-testid=monitor-action]'],[before?'live':'threats','[data-testid=ids-notify]:enabled']]){
    await page.goto(origin+'/'+u);await page.locator('h1').first().waitFor();await delay(1500);if(opener){await page.locator(opener).click();await delay(700)}await page.evaluate(unfold);await delay(300);const e=page.locator(box).first(),key=`${u} ${box}`;
    if(!await e.count()){report.taps[key]=opener?false:'not on the page';continue}
    if(box.includes('notify')){report.taps[key]='measured only: it asks the browser for a permission';continue}
    const was=await e.isChecked();await edge(box,'top');const one=await e.isChecked();await edge(box,'bottom');const two=await e.isChecked();report.taps[key]=was!==one&&one!==two;
    await e.focus();await page.keyboard.press('Space');const three=await e.isChecked();await page.keyboard.press('Space');
    report.keyboard[key]={space:three!==two,outline:await e.evaluate(n=>getComputedStyle(n).outlineStyle!=='none'||getComputedStyle(n.closest('label')??n).outlineStyle!=='none')};
  }
  for(const [u,link] of [['overview','.soc-panel-heading a'],['intelligence','main a[href="/detections"]'],['sensors','[data-testid=sensor-row] a, [data-testid=sensor-row] button'],['demo','main a[href="/detections"]']]){
    await page.goto(origin+'/'+u);await page.locator('h1').first().waitFor();await delay(1500);if(!await page.locator(link).count()){report.taps[`${u} ${link}`]='not on the page';continue}
    const url=page.url(),dialogs=await page.locator('[role=dialog]').count();await edge(link,'top');await delay(1200);report.taps[`${u} ${link}`]=page.url()!==url||await page.locator('[role=dialog]').count()!==dialogs;
  }
  const csrf=(await (await ctx.request.get(origin+'/api/v1/auth/session')).json()).csrf_token;
  report.shutdown=(await ctx.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{'X-CSRF-Token':csrf,Origin:origin}})).status();
  fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1));await browser.close();
  console.log(JSON.stringify({totals:report.totals,taps:report.taps,keyboard:report.keyboard,errors:report.errors,external:report.external}).replace(/[^\x20-\x7e]/g,'?'));
  if(!before){assert.deepEqual([report.errors,report.external],[[],0]);for(const [id,a] of Object.entries(report.pages)){assert(a.targets>0,`${id}: no control was measured`);assert.deepEqual([id,a.covered,a.overlap,Math.max(0,a.over)],[id,[],[],0]);if(!id.includes('1440'))assert.deepEqual([id,a.small],[id,[]])}
    for(const v of Object.values(report.taps))assert(v!==false)}
}
main().then(()=>process.exit(0),e=>{fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1));console.log(String(e?.stack??e).slice(0,1800));process.exit(1)});
