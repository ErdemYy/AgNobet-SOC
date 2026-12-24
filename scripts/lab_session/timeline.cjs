// One clock for a stop (B10): the click, the request, its answer, every text of the top card and of the bottom bar, the server's
// confirmation and the record of the last session. Install the recorder before the page loads, start it before the stop.
// It only listens. What was not seen is NOT_OBSERVED; it is never filled in from another moment.
const NOT_OBSERVED='NOT_OBSERVED';

// Runs in the page, before the product's own scripts.
const recorder=()=>{
  const log=[],now=()=>performance.timeOrigin+performance.now(),last={};let on=false;
  const put=(kind,data)=>{if(on&&log.length<20000)log.push({at:now(),kind,...data})};
  const WATCH={bar:'.sb-state',barStop:'[data-testid=session-bar-stop]',barNote:'[data-testid=session-bar-note]',card:'[data-testid=attack-lab-running]',cardStop:'[data-testid=attack-lab-stop]',
    cardNote:'[data-testid=attack-lab-stop-note]',lastRun:'[data-testid=attack-result-normal]',top:'.lns-banner .lns-mode',session:'[data-testid=session-state]',lastSession:'[data-testid=idle-state]'};
  const read=()=>{for(const [k,s] of Object.entries(WATCH)){const e=document.querySelector(s),v=e?e.textContent.replace(/\s+/g,' ').trim().slice(0,200):null,p=e?.dataset.phase??null,key=v+'|'+p;
    if(last[k]!==key){last[k]=key;put('text',{place:k,text:v,phase:p});requestAnimationFrame(()=>put('painted',{place:k,text:v}))}}};
  const api=u=>{const p=new URL(u,location.href).pathname;return p.includes('/attack-lab')||p.endsWith('/session/stop')||p.endsWith('/live/snapshot')?p:null};
  const state=(path,b)=>path.endsWith('/attack-lab')?{lab:b?.running?b.running.phase:null,verdicts:(b?.scenarios??[]).filter(s=>s.last).map(s=>`${s.id}:${s.last.verdict}:${s.last.startedAt}`)}
    :path.endsWith('/snapshot')?{capture:b?.snapshot?.session?.state??null}:{};
  const fetched=window.fetch;
  window.fetch=async function(input,init){const path=api(typeof input==='string'?input:input.url??String(input)),method=(init?.method??input?.method??'GET').toUpperCase();if(!path)return fetched.apply(this,arguments);
    const id=Math.random().toString(36).slice(2,8);put('request',{id,method,path});
    try{const r=await fetched.apply(this,arguments),seen=now();r.clone().json().catch(()=>null).then(b=>{if(on)log.push({at:seen,kind:'response',id,method,path,status:r.status,...state(path,b)})});return r}
    catch(e){put('failed',{id,method,path});throw e}};
  const Source=window.EventSource;
  if(Source)window.EventSource=class extends Source{constructor(...a){super(...a);this.addEventListener('snapshot',m=>{try{const d=JSON.parse(m.data);put('stream',{capture:(d.snapshot??d).session?.state??null})}catch{}});this.addEventListener('error',()=>put('streamError',{}))}};
  addEventListener('click',e=>{const b=e.target.closest?.('button');if(b)put('click',{button:b.dataset.testid??null,disabled:b.disabled})},true);
  new MutationObserver(()=>{if(on)read()}).observe(document,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['data-phase','data-mode','data-state']});
  window.__timeline={start(){log.length=0;for(const k in last)delete last[k];on=true;put('start',{});read()},stop(){put('end',{});on=false;return log.slice()}};
};

const MONITORING=/^(İzleme sürüyor|Monitoring)\b/,STOPPING=/Durduruluyor|Stopping/,STOPPED=/Durduruldu|Stopped/;

/** `observationGoesOn`: an observation that the test does not own still runs, so "monitoring" is then true. */
function analyse(log,{observationGoesOn=false}={}){
  const events=[...log].sort((a,b)=>a.at-b.at),start=events.find(e=>e.kind==='start'),end=events.at(-1);
  const click=events.find(e=>e.kind==='click'&&/stop/.test(e.button??''));
  if(!start||!click)return {valid:false,why:!start?'recording was not started':'no stop click in the recording'};
  const after=e=>e.at>=click.at,rel=e=>e?Math.round(e.at-click.at):NOT_OBSERVED,find=f=>events.find(e=>after(e)&&f(e));
  const posts=events.filter(e=>after(e)&&e.kind==='request'&&e.method==='POST'&&/\/stop$/.test(e.path)),answer=find(e=>['response','failed'].includes(e.kind)&&e.method==='POST'&&/\/stop$/.test(e.path));
  const labEnd=find(e=>e.kind==='response'&&e.method==='GET'&&e.path.endsWith('/attack-lab')&&e.lab===null&&(!posts[0]||e.at>posts[0].at));
  const captureEnd=find(e=>['stream','response'].includes(e.kind)&&'capture' in e&&e.capture!==null&&!['starting','running','stopping'].includes(e.capture));
  const texts=place=>events.filter(e=>e.kind==='text'&&e.place===place);
  // The time that a wrong sentence stood in the bar: from the change that wrote it to the change that replaced it.
  const wrong=[],bar=texts('bar');
  if(!observationGoesOn)bar.forEach((e,i)=>{const until=bar[i+1]?.at??end.at;if(e.text&&MONITORING.test(e.text)&&until>click.at)wrong.push({fromMs:Math.round(Math.max(e.at,click.at)-click.at),forMs:Math.round(until-Math.max(e.at,click.at)),text:e.text,
    painted:events.some(p=>p.kind==='painted'&&p.place==='bar'&&p.text===e.text&&p.at>=Math.max(e.at,click.at)&&p.at<=until+1)})});
  const early=events.find(e=>after(e)&&e.kind==='text'&&/Stop|Note/.test(e.place)&&e.text&&STOPPED.test(e.text)&&!/durdurulmadı|not stopped/i.test(e.text)&&!(labEnd&&e.at>=labEnd.at)&&!(captureEnd&&e.at>=captureEnd.at));
  const known=events.filter(x=>x.kind==='response'&&x.at<click.at&&x.verdicts).at(-1)?.verdicts;   // without a status before the click nothing can be called new
  const lastRun=known&&find(e=>e.verdicts&&e.verdicts.some(v=>!known.includes(v)));
  return {valid:start.at<click.at,startedBeforeClickMs:Math.round(click.at-start.at),clicks:events.filter(e=>after(e)&&e.kind==='click'&&/stop/.test(e.button??'')).length,posts:posts.length,
    ms:{request:rel(posts[0]),answer:rel(answer),cardSaysStopping:rel(find(e=>e.kind==='text'&&/^card/.test(e.place)&&STOPPING.test(e.text??''))),barSaysStopping:rel(find(e=>e.kind==='text'&&/^bar/.test(e.place)&&STOPPING.test(e.text??''))),
      serverConfirmedTest:rel(labEnd),serverConfirmedCapture:rel(captureEnd),lastRunRecorded:rel(lastRun),cardGone:rel(find(e=>e.kind==='text'&&e.place==='card'&&e.text===null)),barGone:rel(find(e=>e.kind==='text'&&e.place==='bar'&&e.text===null)),
      lastSessionShown:rel(find(e=>e.kind==='text'&&e.place==='lastSession'&&e.text))},
    answerStatus:answer?answer.status??'connection_lost':NOT_OBSERVED,
    falseMonitoring:observationGoesOn?'NOT_APPLICABLE':wrong,saidStoppedEarly:!!early,
    texts:events.filter(e=>after(e)&&e.kind==='text').map(e=>({ms:Math.round(e.at-click.at),place:e.place,text:e.text,phase:e.phase}))};
}
module.exports={recorder,analyse,NOT_OBSERVED};
