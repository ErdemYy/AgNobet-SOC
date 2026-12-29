// Browser side of `states.py ... codes` (B15): looks for server codes in what a person can read, hear or point at.
// Every page of both roles in both languages is opened with constructed records, with every fold open. Codes that are
// technical identities on purpose are listed below with the element that shows them; anything else is a fault.
const assert=require('assert/strict'),fs=require('fs'),path=require('path'),{setTimeout:delay}=require('timers/promises');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.resolve(__dirname,'../../apps/web')]}));
const origin='http://127.0.0.1:47631',out=process.argv[2],server=c=>process.stdout.write(`SERVER ${c}\n`);
const PAGES=['/command-center','/live','/live/traffic','/live/lab','/devices','/threats','/demo','/model-lab','/ml','/orbital','/sensors','/incidents','/detections','/telemetry','/intelligence','/overview','/admin/users','/admin/audit','/admin/tablet','/welcome','/no-such-page'];
const report={pages:0,found:{},intended:{},errors:[],external:0};
// Runs in the page: visible words, headings, accessible names, titles and placeholders with a snake_case code.
const look=()=>{const code=/(?<![\w/.-])[a-z][a-z0-9]*(?:_[a-z0-9]+)+(?![\w/.-]*\.[a-z]{2,4}\b)/g,hits=[];
  const add=(e,kind,text)=>{for(const m of text.match(code)??[]){
    const own=e.closest('code,[data-testid=ids-alert-fingerprint]')?'code element':e.closest('.font-mono,.ak-code')?'mono identity':null;
    const at=e.closest('[data-testid]')?.dataset.testid??e.closest('section')?.id??e.tagName.toLowerCase();hits.push({code:m,kind,at,own:kind==='text'?own:null})}};
  const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  for(let n;(n=walk.nextNode());){const e=n.parentElement;if(!e||e.closest('script,style,noscript')||!e.checkVisibility?.({visibilityProperty:true}))continue;add(e,'text',n.data)}
  for(const e of document.querySelectorAll('[aria-label],[title],[placeholder],[alt]'))for(const a of ['aria-label','title','placeholder','alt'])if(e.hasAttribute(a))add(e,a,e.getAttribute(a));
  add(document.body,'page title',document.title);return hits};
async function main(){
  const passwords=await new Promise(r=>process.stdin.once('data',d=>r(JSON.parse(d)))),browser=await chromium.launch();
  const roles={};
  for(const role of ['admin','analyst']){const ctx=await browser.newContext({viewport:{width:1440,height:900},locale:'tr-TR',reducedMotion:'reduce'});
    await ctx.route('**/*',r=>{if(new URL(r.request().url()).hostname!=='127.0.0.1'){report.external++;return r.abort()}return r.continue()});
    const page=await ctx.newPage();page.on('pageerror',e=>report.errors.push(String(e.message).slice(0,160)));
    await page.goto(origin+'/login');await page.getByTestId('login-username').fill(role);await page.getByTestId('login-password').fill(passwords[role]);await page.getByTestId('login-password').press('Enter');
    await page.waitForURL(u=>!u.pathname.startsWith('/login'),{timeout:30000});roles[role]={ctx,page}}
  const sweep=async(state,list=PAGES)=>{await Promise.all(Object.entries(roles).map(async([role,{ctx,page}])=>{for(const lang of ['tr','en']){
    await ctx.addCookies([{name:'agnobet-locale',value:lang,url:origin}]);
    for(const u of list){await page.goto(origin+u);await delay(1800);
      for(let i=0;i<3;i++){await page.evaluate(()=>document.querySelectorAll('details:not([open])').forEach(d=>{d.open=true}));await delay(150)}
      report.pages++;
      for(const h of await page.evaluate(look)){const box=h.own?report.intended:report.found,key=`${h.code} · ${h.kind} · ${h.at}`;(box[key]??=new Set()).add(`${state} ${role} ${lang} ${u}`)}}}}))};
  await sweep('idle');
  server('normal');await delay(4000);await sweep('running',['/command-center','/live','/live/traffic','/devices','/sensors','/overview']);
  server('signal');await delay(4000);await sweep('signal',['/command-center','/live','/threats','/incidents','/detections','/ml','/demo']);
  // One incident and its evidence, opened as a user would.
  for(const {ctx,page} of Object.values(roles)){const list=await(await ctx.request.get(origin+'/api/v1/incidents')).json(),id=(list.items??[])[0]?.id;
    if(id){await page.goto(origin+'/incidents/'+encodeURIComponent(id));await delay(2000);for(const h of await page.evaluate(look)){const box=h.own?report.intended:report.found;(box[`${h.code} · ${h.kind} · ${h.at}`]??=new Set()).add('incident detail')}report.incident='seen'}}
  server('stop');await delay(3000);await sweep('stopped',['/command-center','/live','/live/traffic']);
  assert.deepEqual([report.external,report.errors],[0,[]]);assert.deepEqual(Object.keys(report.found),[]);
  const {ctx}=roles.admin,csrf=(await(await ctx.request.get(origin+'/api/v1/auth/session')).json()).csrf_token;
  await ctx.request.post(origin+'/api/v1/windows/shutdown',{data:{},headers:{Origin:origin,'X-CSRF-Token':csrf}});await browser.close()}
const done=code=>{const plain=JSON.stringify(report,(k,v)=>v instanceof Set?[...v].slice(0,6):v,1);fs.writeFileSync(path.join(out,'report.json'),plain);console.log(plain);process.exit(code)};
main().then(()=>done(0),e=>{report.failed=String(e.message).slice(0,300);done(1)});
