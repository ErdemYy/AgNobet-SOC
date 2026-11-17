/* Real Chrome against the isolated stack. Never serialize credential state. */
const {chromium,expect}=require('../apps/web/node_modules/@playwright/test');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
async function main(){
  const state=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
  const account=state.accounts.admin,origin='http://127.0.0.1:3000';
  const browser=await chromium.launch({channel:'chrome',headless:true});
  const context=await browser.newContext({viewport:{width:1600,height:1000}});
  const errors=[],csp=[],screens=[],measurements=[];
  const output=path.resolve('docs/reports/phase-5b-screens');fs.mkdirSync(output,{recursive:true});
  context.on('page',page=>{page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(/content security policy|refused to (apply|load|execute|connect|frame)/i.test(m.text()))csp.push(m.text());});});
  const page=await context.newPage();
  const screenshot=async(name)=>{await page.screenshot({path:path.join(output,name+'.png'),fullPage:true});screens.push(name+'.png');};
  try{
    const login=await context.request.post(origin+'/api/v1/auth/login',{headers:{Origin:origin},data:{username:account.username,password:account.password}});
    if(!login.ok())throw new Error('Isolated QA login failed');
    const readyStart=performance.now();await page.goto(origin+'/sensors/'+state.sensor_id);
    await expect(page.getByTestId('sensor-operations')).toHaveAttribute('data-state','ready');
    const sensor_detail_ready_ms=Math.round(performance.now()-readyStart);
    await page.evaluate(()=>document.fonts.ready);
    const client=await context.newCDPSession(page);await client.send('Performance.enable');
    const start=performance.now();
    for(const locale of ['tr','en']){
      await page.getByRole('button',{name:locale==='en'?'English (EN)':'Türkçe (TR)',exact:true}).click();
      for(const width of [375,768,1024,1440,1600,1920]){
        await page.setViewportSize({width,height:1000});
        await page.getByTestId('sensor-operations').scrollIntoViewIfNeeded();
        await page.evaluate(()=>document.fonts.ready);
        const overflow=await page.evaluate(()=>Math.max(0,document.documentElement.scrollWidth-innerWidth));
        if(overflow)throw new Error(`Horizontal overflow: ${locale} ${width} ${overflow}`);
        await expect(page.getByTestId('sensor-trust-state')).toContainText(locale==='tr'?'mTLS kimliği doğrulandı':'mTLS identity verified');
        const operationText=await page.getByTestId('sensor-operations').innerText();
        if(!operationText.includes('20'))throw new Error('Durable batch counters missing');
        await screenshot(`${locale}-${width}-authenticated-synthetic`);
        measurements.push({locale,width,horizontal_overflow_px:overflow});
      }
      for(const width of [375,1600]){
        await page.setViewportSize({width,height:1000});await page.goto(origin+'/sensors');
        await expect(page.getByTestId('operations-health')).toHaveAttribute('data-state','ready');
        if(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth))throw new Error('Inventory overflow');
        await screenshot(`${locale}-${width}-inventory`);
      }
      await page.goto(origin+'/sensors/'+state.sensor_id);
      await expect(page.getByTestId('sensor-operations')).toHaveAttribute('data-state','ready');
    }
    await page.setViewportSize({width:375,height:1000});
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.getByTestId('sensor-operations').getByRole('button',{name:'Refresh operations',exact:true}).focus();
    await page.keyboard.press('Enter');await page.keyboard.press('Tab');
    const keyboardFocus=await page.evaluate(()=>document.activeElement?.tagName!=='BODY');
    if(!keyboardFocus)throw new Error('Keyboard focus missing');
    await screenshot('en-375-reduced-motion-keyboard');
    const inventory=await (await context.request.get(origin+'/api/v1/sensors')).json();
    for(const sensor of inventory.items.filter(s=>s.id!==state.sensor_id&&s.mode==='remote')){
      const operation=await (await context.request.get(origin+`/api/v1/sensors/${sensor.id}/operations`)).json();
      if(operation.connection_state==='stale'){
        await page.goto(origin+'/sensors/'+sensor.id);await expect(page.getByTestId('sensor-operations')).toHaveAttribute('data-state','ready');
        await screenshot('en-375-real-stale-heartbeat');break;
      }
    }
    await page.goto(origin+'/sensors/'+state.sensor_id);await expect(page.getByTestId('sensor-operations')).toHaveAttribute('data-state','ready');
    await page.getByRole('button',{name:'Türkçe (TR)',exact:true}).click();
    await page.getByLabel('Sertifika parmak izi (SHA-256)',{exact:true}).fill(state.rotation_certificate_sha256);
    await page.getByRole('button',{name:'Parmak izini hazırla',exact:true}).click();
    await page.getByTestId('sensor-trust-confirm').getByRole('button',{name:'Onayla',exact:true}).click();
    await expect(page.getByTestId('sensor-trust-state')).toHaveText('Onay bekliyor');
    await screenshot('tr-375-real-rotation-pending');
    await page.getByRole('button',{name:'Hazırlığı onayla',exact:true}).focus();await page.keyboard.press('Enter');
    await page.getByTestId('sensor-trust-confirm').getByRole('button',{name:'Onayla',exact:true}).click();
    await expect(page.getByTestId('sensor-trust-state')).toHaveText('Hazırlık onaylı');
    await screenshot('tr-375-real-rotation-approved');
    await page.getByRole('button',{name:'Kimlik hazırlığını iptal et',exact:true}).click();
    await page.getByTestId('sensor-trust-confirm').getByRole('button',{name:'Onayla',exact:true}).click();
    await expect(page.getByTestId('sensor-trust-state')).toHaveText('İptal edilmiş');
    await screenshot('tr-375-real-revoked-credential');
    await page.getByRole('button',{name:'English (EN)',exact:true}).click();
    await page.route('**/api/v1/sensors/*/operations',r=>r.abort());
    await page.getByTestId('sensor-operations').getByRole('button',{name:'Refresh operations',exact:true}).click();
    await expect(page.getByTestId('sensor-operations')).toHaveAttribute('data-state','error');
    await screenshot('en-375-operations-error-ui-fixture');
    await page.unroute('**/api/v1/sensors/*/operations');
    await page.goto(origin+'/sensors');
    await expect(page.getByTestId('sensors-state')).toHaveAttribute('data-state','ready');
    await page.route('**/api/v1/sensors',r=>r.fulfill({json:{items:[],active_window_minutes:15}}));
    await page.getByTestId('sensors-refresh').click();
    await expect(page.getByTestId('sensors-empty')).toBeVisible();
    await screenshot('en-375-empty-inventory-ui-fixture');
    const metrics=Object.fromEntries((await client.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
    const report={measured_at:new Date().toISOString(),browser:browser.version(),os:os.type()+' '+os.release(),cpu:os.cpus()[0]?.model,
      fixture:'actual laboratory mTLS enrollment + durable synthetic receipts; error/empty responses explicitly intercepted UI fixtures',
      checks:measurements,keyboard_focus:keyboardFocus,reduced_motion:true,screenshots:screens,page_errors:errors,csp_violations:csp,
      sensor_detail_ready_ms,browser_heap_mib:+(metrics.JSHeapUsedSize/1048576).toFixed(2),audit_duration_ms:Math.round(performance.now()-start)};
    fs.writeFileSync('docs/reports/phase-5b-browser-qa.json',JSON.stringify(report,null,2)+'\n');
    console.log(JSON.stringify({screenshots:screens.length,viewport_checks:measurements.length,page_errors:errors.length,csp_violations:csp.length}));
    if(errors.length||csp.length)throw new Error('Browser errors or CSP violations observed');
  }finally{await browser.close();}
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
