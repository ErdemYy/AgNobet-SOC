// Pictures for the README, the slides and the visual review: `states.py <kit> <new profile> <new folder> gallery`.
// Twice the pixel density, Turkish and English. Constructed data only; the strip is added below the finished picture.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',out=process.argv[2],report={shots:{},errors:[],external:0};
const LABEL={tr:'TEST / OFFLINE · kurgulanmış veri, gerçek ağ trafiği değil',en:'TEST / OFFLINE · constructed data, not real network traffic'};
const server=c=>process.stdout.write(`SERVER ${c}\n`);
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch();
  const open=async(width,height)=>{const ctx=await browser.newContext({viewport:{width,height},deviceScaleFactor:2,hasTouch:width<900,locale:'tr-TR',reducedMotion:'reduce'});
    await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname==='127.0.0.1')return r.continue();report.external++;return r.abort()});
    const page=await ctx.newPage();page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));return page};
  const page=await open(1440,900),frame=await (await browser.newContext({deviceScaleFactor:2})).newPage();
  const save=async(name,lang,png,w,h)=>{await frame.setViewportSize({width:w,height:h+34});
    await frame.setContent(`<body style="margin:0;background:#f5b942"><img src="data:image/png;base64,${png.toString('base64')}" style="display:block;width:${w}px;height:${h}px"><div style="height:34px;padding:0 12px;font:600 ${w<500?12:14}px/34px system-ui;color:#161100;white-space:nowrap;overflow:hidden">${LABEL[lang]}</div>`);
    await frame.screenshot({path:path.join(out,`${name}-${lang}.png`)});report.shots[`${name}-${lang}`]=[w,h]};
  const shot=async(name,lang,{p=page,part}={})=>{await delay(400);
    if(part){const e=p.locator(part).first();await e.waitFor({timeout:20000});const b=await e.boundingBox();return save(name,lang,await e.screenshot(),Math.round(b.width),Math.round(b.height))}
    const v=p.viewportSize();return save(name,lang,await p.screenshot(),v.width,v.height)};
  const to=async(lang,p=page)=>{const b=p.getByRole('button',{name:lang==='tr'?/^TR$|Türkçe/:/^EN$|English/}).first();if(await b.count())await b.click();else await p.evaluate(l=>{document.cookie=`agnobet-locale=${l};path=/`},lang);await p.waitForFunction(l=>document.documentElement.lang===l,lang,{timeout:15000})};
  const signIn=async(p,user='admin')=>{await p.locator('[data-testid=login-submit]:enabled').waitFor({timeout:20000});await p.getByTestId('login-username').fill(user);await p.getByTestId('login-password').fill(passwords[user]);await p.getByTestId('login-password').press('Enter');await p.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000})};
  const top=(p,sel)=>p.locator(sel).first().evaluate(e=>scrollTo(0,e.getBoundingClientRect().top+scrollY-84));
  await page.goto(origin+'/login?next=%2Fcommand-center');await page.getByTestId('login-username').waitFor();
  for(const l of ['en','tr']){await to(l);await shot('01-giris',l)}
  await signIn(page);await page.waitForURL('**/welcome**',{timeout:30000});
  for(const l of ['en','tr']){await to(l);await shot('02-tanitim',l)}
  await page.getByTestId('welcome-later').click();await page.waitForURL('**/command-center',{timeout:30000});
  server('signal');server('normal');await delay(75000);                        // the chart needs a filled part and the slow detectors a window
  const phone=await open(390,844),tablet=await open(820,1180);
  // A second sign-in with one account ends the first and stops the monitoring: the small screens share one analyst session.
  await phone.goto(origin+'/login?next=%2Fcommand-center');await signIn(phone,'analyst');await tablet.context().addCookies(await phone.context().cookies());
  for(const p of [phone,tablet]){await p.goto(origin+'/command-center');await delay(6000)}
  for(const l of ['en','tr']){
    await page.goto(origin+'/command-center');await to(l);await page.locator('.topo').first().waitFor({timeout:20000});await delay(5000);await shot('03-komuta',l);
    await page.goto(origin+'/live');await page.getByTestId('chart-pps').waitFor({timeout:20000});await delay(5000);await shot('04-canli',l);
    await top(page,'[data-testid=chart-pps]');await shot('05-grafikler',l);
    await page.locator('[data-testid=detector-row]').first().waitFor();await page.evaluate(()=>document.getElementById('detectors')?.scrollIntoView());await shot('06-dedektorler',l);
    await page.goto(origin+'/detections');await page.getByTestId('signal-open').first().click({timeout:20000});await page.getByTestId('detail-condition').first().waitFor({timeout:20000});await delay(600);await shot('07-alarm',l);
    await page.goto(origin+'/detections');await page.getByTestId('threat-coverage').waitFor({timeout:20000});await top(page,'[data-testid=threat-coverage]');await shot('10-kapsam',l);
    await page.goto(origin+'/sensors');await page.getByTestId('sensor-name-link').first().waitFor({timeout:20000});await delay(800);await shot('08-sensorler',l);
    await page.goto(origin+'/ml#shadow');await page.getByTestId('shadow-panel').waitFor({timeout:20000});await delay(800);await top(page,'[data-testid=shadow-panel]');await shot('09-ai',l);
    await page.goto(origin+'/orbital');await delay(4000);await shot('13-yorunge',l);
    for(const [p,name] of [[phone,'11-mobil'],[tablet,'12-tablet']]){await to(l,p).catch(()=>{});await p.goto(origin+'/command-center');await delay(3500);await shot(name,l,{p})}
  }
  server('stop');assert.equal(report.external,0);assert.deepEqual(report.errors,[]);
  const csrf=(await (await page.context().request.get(origin+'/api/v1/auth/session')).json()).csrf_token;
  assert.equal((await page.context().request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}})).status(),204);
  fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,1)+'\n');console.log(JSON.stringify(report));await browser.close();
}
main().then(()=>process.exit(0)).catch(e=>{console.error(String(e).slice(0,700));process.exit(1)});
