/* Isolated real-Chrome QA. Credential state must stay git-ignored. */
const {chromium,expect}=require('../apps/web/node_modules/@playwright/test');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),crypto=require('node:crypto');
async function main(){
  if(!process.argv[2])throw new Error('An isolated git-ignored account state is required.');
  const account=JSON.parse(fs.readFileSync(process.argv[2],'utf8')).accounts.admin;
  const browser=await chromium.launch({channel:'chrome',headless:true});
  const context=await browser.newContext({viewport:{width:1600,height:1000}});
  const errors=[],csp=[];
  context.on('page',p=>{p.on('pageerror',e=>errors.push(e.message));p.on('console',m=>{if(/content security policy|refused to (apply|load|execute|connect|frame)/i.test(m.text()))csp.push(m.text());});});
  const page=await context.newPage(),origin='http://127.0.0.1:3000';
  const output=path.resolve('docs/reports/phase-5a-screens');fs.mkdirSync(output,{recursive:true});
  const pictures=[];const screenshot=async(name,fullPage=false)=>{await page.screenshot({path:path.join(output,name+'.png'),fullPage});pictures.push(name+'.png');};
  try{
    const authStart=performance.now();
    const login=await context.request.post(origin+'/api/v1/auth/login',{headers:{Origin:origin},data:{username:account.username,password:account.password}});
    if(!login.ok())throw new Error('Isolated laboratory login failed.');
    const login_http_ms=Math.round(performance.now()-authStart),session=await login.json();
    const headers={Origin:origin,'X-CSRF-Token':session.csrf_token};
    const start=performance.now();await page.goto(origin+'/sensors');
    await expect(page.getByTestId('sensors-state')).toHaveAttribute('data-state','ready');
    await expect(page.getByTestId('operations-health')).toHaveAttribute('data-state','ready');
    const inventory_ready_ms=Math.round(performance.now()-start);
    await page.evaluate(()=>document.fonts.ready);
    const offlineHref=await page.locator('[data-mode="offline_pcap"]').getByTestId('sensor-name-link').first().getAttribute('href');
    if(!offlineHref)throw new Error('No isolated offline sensor exists.');
    const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');
    const metrics=async()=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
    const before=await metrics();await page.waitForTimeout(1000);const after=await metrics();
    const latency=[];
    for(let i=0;i<20;i++){const time=performance.now();const response=await context.request.get(origin+'/api/v1/admin/operations');if(!response.ok())throw new Error('Operations sample failed.');latency.push(performance.now()-time);}
    latency.sort((a,b)=>a-b);
    for(const locale of ['tr','en']){
      await page.getByRole('button',{name:locale==='en'?'English (EN)':'Türkçe (TR)'}).click();
      await expect(page.locator('html')).toHaveAttribute('lang',locale);
      for(const width of [375,768,1024,1440,1600,1920]){
        await page.setViewportSize({width,height:1000});await page.goto(origin+'/sensors');
        await expect(page.getByTestId('sensors-state')).toHaveAttribute('data-state','ready');
        await expect(page.getByTestId('operations-health')).toHaveAttribute('data-state','ready');
        await page.evaluate(()=>scrollTo(0,0));await screenshot(`${locale}-${width}-inventory`);
        if(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth))throw new Error('Inventory overflow');
        await page.goto(origin+offlineHref);await expect(page.getByTestId('sensor-operations')).toHaveAttribute('data-state','ready');
        await page.getByTestId('sensor-operations').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));
        await screenshot(`${locale}-${width}-detail`);
        if(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth))throw new Error('Detail overflow');
      }
    }
    await page.setViewportSize({width:1600,height:1000});await page.getByRole('button',{name:'Türkçe (TR)'}).click();
    await page.goto(origin+'/sensors');await expect(page.getByTestId('operations-health')).toHaveAttribute('data-state','ready');
    await page.getByTestId('operations-health').scrollIntoViewIfNeeded();await screenshot('tr-1600-health');
    await page.getByTestId('operations-health').locator('summary').click();await page.getByRole('button',{name:'Dry-run çalıştır',exact:true}).click();
    await expect(page.getByTestId('operations-health')).toContainText('Silme yetkisi verilmedi');await screenshot('tr-1600-retention-preview');
    const created=await context.request.post(origin+'/api/v1/admin/sensors',{headers,data:{name:'5A Visual '+crypto.randomBytes(4).toString('hex'),kind:'zeek',mode:'remote'}});
    if(created.status()!==201)throw new Error('Isolated remote inventory preparation failed.');
    const sensor=await created.json();await page.goto(origin+'/sensors/'+sensor.id);await expect(page.getByTestId('sensor-operations')).toHaveAttribute('data-state','ready');
    const certificate=crypto.createHash('sha256').update('non-sensitive-visual-metadata-'+sensor.id).digest('hex');
    await page.getByLabel('Sertifika parmak izi (SHA-256)',{exact:true}).fill(certificate);
    await page.getByRole('button',{name:'Parmak izini hazırla',exact:true}).click();await screenshot('tr-1600-preparation-confirm');
    await page.getByTestId('sensor-trust-confirm').getByRole('button',{name:'Onayla',exact:true}).click();await expect(page.getByTestId('sensor-trust-state')).toHaveText('Onay bekliyor');
    await page.getByTestId('sensor-operations').scrollIntoViewIfNeeded();await screenshot('tr-1600-pending');
    await page.getByRole('button',{name:'Hazırlığı onayla',exact:true}).click();await page.getByTestId('sensor-trust-confirm').getByRole('button',{name:'Onayla',exact:true}).click();
    await expect(page.getByTestId('sensor-trust-state')).toHaveText('Hazırlık onaylı');await screenshot('tr-1600-approved');
    await page.setViewportSize({width:375,height:1000});await page.emulateMedia({reducedMotion:'reduce'});await page.getByTestId('sensor-operations').scrollIntoViewIfNeeded();await screenshot('tr-375-approved-reduced-motion',true);
    await page.getByRole('button',{name:'Kimlik hazırlığını iptal et',exact:true}).click();await page.getByTestId('sensor-trust-confirm').getByRole('button',{name:'Onayla',exact:true}).click();await expect(page.getByTestId('sensor-trust-state')).toHaveText('İptal edilmiş');await screenshot('tr-375-revoked',true);
    await page.goto(origin+'/sensors');await expect(page.getByTestId('operations-health')).toHaveAttribute('data-state','ready');
    await page.route('**/api/v1/admin/operations',r=>r.abort());await page.getByTestId('operations-health').getByRole('button',{name:'Operasyon bilgisini yenile'}).click();await expect(page.getByTestId('operations-health')).toHaveAttribute('data-state','error');await page.getByTestId('operations-health').scrollIntoViewIfNeeded();await screenshot('tr-375-operations-error');
    await page.route('**/api/v1/sensors',r=>r.fulfill({json:{items:[],active_window_minutes:15}}));await page.getByTestId('sensors-refresh').click();await expect(page.getByTestId('sensors-empty')).toBeVisible();await page.getByTestId('sensors-empty').scrollIntoViewIfNeeded();await screenshot('tr-375-empty-ui-fixture');
    const report={measured_at:new Date().toISOString(),browser:browser.version(),machine:{os:os.type()+' '+os.release(),cpu:os.cpus()[0]?.model,logical_cpus:os.cpus().length},viewport:'1600x1000',fixture:'isolated synthetic lab; 2191 historical observations; no remote admission',login_http_ms,inventory_ready_ms,idle:{sample_seconds:1,main_thread_ms:Math.round((after.TaskDuration-before.TaskDuration)*1000)},js_heap_mib:+(after.JSHeapUsedSize/1048576).toFixed(2),operations_get:{samples:20,median_ms:+latency[10].toFixed(2),p95_ms:+latency[18].toFixed(2)},remote_authentication_benchmark:'NOT IMPLEMENTED',accepted_remote_events_per_second:'NOT IMPLEMENTED',screenshots:pictures,page_errors:errors,csp_violations:csp};
    fs.writeFileSync('docs/reports/phase-5a-performance.json',JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
    await context.request.post(origin+'/api/v1/auth/logout',{headers});
    if(errors.length||csp.length)throw new Error('Browser errors or CSP violations were observed.');
  }finally{await browser.close();}
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
