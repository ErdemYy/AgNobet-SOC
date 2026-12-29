// Browser side of states.py `source` (B18): how the sensor page and the Zeek card show the connection log's state.
// The server is real and offline; only `source_health` of its own answers is set here. `source-before` takes the same
// moment with an earlier package, which does not know the field.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',out=process.argv[2],before=process.argv[3]==='source-before';
const LABEL='TEST / OFFLINE · kurgulanmış durum, gerçek ağ trafiği değil',NOW=Date.now(),at=m=>new Date(NOW-m*60000).toISOString();
const STATES={ok:[null,1],waiting:[null,1],interrupted:[1,1],missing:[12,13],unreadable:[12,13],incomplete:[12,13]},WARN=['missing','unreadable','incomplete'];
const report={before,shots:0,external:0,errors:[],states:{},alarms:null};
let state='ok';
const health=()=>({source:'connection_log',state,warning:WARN.includes(state),since:STATES[state][0]&&at(STATES[state][0]),last_ok_at:at(STATES[state][1])});
const sensor={id:'00000000-0000-4000-8000-0000000000b1',name:'Zeek (TEST)',kind:'zeek',mode:'offline_pcap',status:'inactive',status_reason:'no_recent_data',enabled:true,analyst_visible:true,engine_version:null,config_version:null,description:null,hostname:null,network_scope:null,registered_at:at(600),updated_at:at(13),last_activity_at:at(13),last_traffic_at:at(13),observation_count:120};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d))));
  const browser=await chromium.launch(),frame=await (await browser.newContext()).newPage();
  const save=async(file,png,w,h)=>{await frame.setViewportSize({width:w,height:h+34});
    await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 ${w<500?12:14}px/34px system-ui;color:#161100;white-space:nowrap">${LABEL}</div>`);
    await frame.screenshot({path:path.join(out,file)});report.shots++};
  let cookies=[];
  const open=async(width,height,locale)=>{const touch=width<=820,ctx=await browser.newContext({viewport:{width,height},locale:locale==='en'?'en-US':'tr-TR',reducedMotion:'reduce',hasTouch:touch,isMobile:touch});
    await ctx.addCookies([...cookies,{name:'agnobet-locale',value:locale,url:origin}]);
    await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
    await ctx.route(u=>u.pathname==='/api/v1/sensors',async r=>{if(r.request().method()!=='GET')return r.abort();const got=await r.fetch(),a=await got.json(),items=a.items??a.sensors??a;if(!got.ok())return r.fulfill({response:got});
      if(!report.shape)report.shape=Object.keys(a);if(!items.some(s=>s.id===sensor.id)){items.unshift({...sensor,...(WARN.includes(state)?{}:{status:'active',status_reason:'recent_data',last_activity_at:at(1),last_traffic_at:at(1)})});if(typeof a.total==='number')a.total++}
      if(!before)items[0].source_health=health();return r.fulfill({json:a})});
    await ctx.route(u=>u.pathname==='/api/v1/windows/ids/engines',async r=>{const got=await r.fetch(),a=await got.json();if(!got.ok())return r.fulfill({response:got});a.sensors=a.sensors.filter(s=>s.kind!=='zeek');
      a.sensors.push({sensor_id:sensor.id,name:sensor.name,kind:'zeek',engine_version:null,observation_count:120,last_run:null,...(before?{}:{source_health:health()})});return r.fulfill({json:a})});
    const page=await ctx.newPage();page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));return {ctx,page}};
  const first=await open(1440,900,'tr');
  await first.page.goto(origin+'/login');await first.page.getByTestId('login-username').fill('admin');await first.page.getByTestId('login-password').fill(passwords.admin);await first.page.getByTestId('login-password').press('Enter');
  await first.page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});if(first.page.url().includes('/welcome')){await first.page.getByTestId('welcome-later').click();await first.page.waitForURL(before?'**/command-center':'**/live')}
  cookies=(await first.ctx.cookies()).filter(c=>c.name!=='agnobet-locale');
  const alerts=async()=>JSON.stringify(await first.page.evaluate(async()=>{const r=await fetch('/api/v1/windows/unified/summary');return {status:r.status,body:r.ok?await r.json():null}}));
  const quiet=await alerts();
  for(const [w,h,locale] of [[1440,900,'tr'],[390,844,'tr'],[820,1180,'tr'],[1440,900,'en']]){
    const {ctx,page}=await open(w,h,locale);
    for(state of before?['missing']:Object.keys(STATES)){
      await page.goto(origin+'/sensors');await page.locator('h1').first().waitFor();await delay(1300);
      const notes=page.getByTestId('source-health').filter({visible:true}),count=await notes.count(),text=count?(await notes.first().innerText()).replace(/\s+/g,' '):null;
      const page_=await page.locator('main').innerText();
      report.states[`${state} ${w} ${locale}`]={count,text,over:await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth)};
      if(!before){assert(count>0,`no note: ${state} ${w}`);assert.equal(await notes.first().getAttribute('data-state'),state);
        assert(!/[A-Z]:\\|conn\.log|\bsource_|errno/i.test(page_),'a path, file name or code is visible')}
      if(['missing','ok','waiting'].includes(state)&&(w!==820||state==='missing')){const target=count?notes.first():page.getByText(sensor.name).filter({visible:true}).first();
        await target.scrollIntoViewIfNeeded();await delay(200);await save(`sensors-${state}-${w}x${h}-${locale}.png`,await page.screenshot(),w,h)}
    }
    await ctx.close()}
  report.alarms=quiet===await alerts()?'unchanged':'CHANGED';
  const rq=first.ctx.request,csrf=(await (await rq.get(origin+'/api/v1/auth/session')).json()).csrf_token;
  report.shutdown=(await rq.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{'X-CSRF-Token':csrf,Origin:origin}})).status();await browser.close();
  assert.equal(report.external,0);assert.equal(report.alarms,'unchanged');assert.deepEqual(report.errors,[]);
}
const done=code=>{fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1));console.log(JSON.stringify(report).replace(/[^\x20-\x7e]/g,'?').slice(0,2600));process.exit(code)};
main().then(()=>done(0),e=>{report.failure=String(e?.stack??e).slice(0,900);done(1)});
