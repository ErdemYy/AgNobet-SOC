// Browser side of `stability.py`: one page on /live for the whole run. Counts stream events, gaps and page memory.
const path=require('path'),readline=require('readline'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',errors=[];let external=0,done=false;
(async()=>{
  const lines=readline.createInterface({input:process.stdin})[Symbol.asyncIterator](),passwords=JSON.parse((await lines.next()).value);
  const browser=await chromium.launch(),ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR'});
  await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname==='127.0.0.1')return r.continue();external++;return r.abort()});
  await ctx.addInitScript(()=>{const Real=EventSource,s=window.__s={opened:0,events:0,errors:0,maxGapMs:0,last:0};
    window.EventSource=class extends Real{constructor(...a){super(...a);s.opened++;this.addEventListener('snapshot',()=>{const n=performance.now();if(s.last)s.maxGapMs=Math.max(s.maxGapMs,Math.round(n-s.last));s.last=n;s.events++});this.addEventListener('error',()=>s.errors++)}}});
  const page=await ctx.newPage();page.on('pageerror',e=>errors.push(String(e.message).slice(0,160)));
  await page.goto(origin+'/login?next=%2Flive');await page.getByTestId('login-username').fill('analyst');await page.getByTestId('login-password').fill(passwords.analyst);await page.getByTestId('login-submit').click();
  await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});await page.goto(origin+'/live');
  const cdp=await ctx.newCDPSession(page);await cdp.send('Performance.enable');await cdp.send('HeapProfiler.enable');
  const memory=[],t0=Date.now();
  const sample=async()=>{await cdp.send('HeapProfiler.collectGarbage');const m=Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(x=>[x.name,x.value]));
    memory.push({minute:+((Date.now()-t0)/6e4).toFixed(1),heapMiB:+(m.JSHeapUsedSize/2**20).toFixed(1),nodes:m.Nodes,listeners:m.JSEventListeners})};
  lines.next().then(()=>{done=true});
  await delay(5000);
  for(let i=0;!done;i++){if(i%60===0)await sample();await delay(1000)}
  await sample();
  console.log(JSON.stringify({stream:await page.evaluate(()=>window.__s),url:new URL(page.url()).pathname,errors,external,memory}));
  await browser.close();process.exit(errors.length||external?1:0);
})().catch(e=>{console.error(String(e).slice(0,400));process.exit(2)});
