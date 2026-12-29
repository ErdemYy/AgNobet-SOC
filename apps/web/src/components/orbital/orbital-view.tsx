"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Button, Notice } from "@/components/ui/primitives";
import { MetricCard } from "@/components/ui/soc";
import { useResource } from "@/components/ui/use-resource";
import { EventDetailDrawer } from "@/components/telemetry/event-detail";
import { SignalDetailDialog } from "@/components/detections/signal-detail";
import type { Dictionary } from "@/i18n/dictionaries/tr";
import { listSensors } from "@/lib/sensors";
import { listIncidents, EMPTY_FILTERS as CASE_FILTERS, titleOf, isUuid } from "@/lib/incidents";
import { endpointName } from "@/lib/command-center";
import { fromControl, toControl } from "@/lib/clock-zone";
import { formatDateTime } from "@/lib/format";
import { buildGraph, COLORS, EMPTY_FILTERS, getObservations, isAlertEvidence, ORBITAL_PROTOCOLS, validOrbitalRange, writeOrbitalFilters, type Filters, type Graph, type EvidencePage } from "@/lib/orbital";
import type { CameraAction } from "./orbital-scene";

const Scene=dynamic(()=>import("./orbital-scene"),{ssr:false});
const EMPTY: EvidencePage={observations:[],signals:[],incidents:[],matches:[],flow_links:[],next_cursor:null,limit:500,context_limited:false,geography:"unavailable"};
type Mode="topology"|"globe"|"incident";

function StaticGraph({graph,globe,label,selected,detailed,onSelect}:{graph:Graph;globe:boolean;label:string;selected:string;detailed:boolean;onSelect:(id:string)=>void}) {
  const nodes=new Map(graph.nodes.map(n=>[n.id,n]));
  const xy=(id:string):[number,number]=>{const [x,y,z]=nodes.get(id)!.position;return [400+(x*.85-z*.53)*55,245+y*43+(x*.53+z*.85)*18];};
  const activeEdge=graph.edges.find(e=>e.id===selected);
  return <svg viewBox="0 0 800 490" className="orb-static" role="img" aria-label={label} data-testid="orbital-static">
    {globe?<><defs><radialGradient id="orb-planet" cx="30%" cy="25%"><stop stopColor="#365d98"/><stop offset=".5" stopColor="#0e1d39"/><stop offset=".9" stopColor="#060c18"/><stop offset="1" stopColor="#274989"/></radialGradient></defs>
      <ellipse cx="400" cy="245" rx="270" ry="90" fill="none" stroke="#1c2f52"/><circle cx="400" cy="245" r="116" fill="url(#orb-planet)" stroke="#325a95"/>
      {Array.from({length:5},(_,i)=><ellipse key={i} cx="400" cy="245" rx={20+i*21} ry="116" fill="none" stroke="#233c6c" opacity=".4"/>)}</>:<>
      <defs><marker id="orb-arrow" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M1 1l5 3-5 3" fill="none" stroke="context-stroke"/></marker></defs>
      {graph.edges.map(e=>{
        const [x,y]=xy(e.source),[x2,y2]=xy(e.target);
        const focus=e.id===selected||e.source===selected||e.target===selected;
        const path=e.source===e.target?`M${x},${y} C${x+28},${y-35} ${x-28},${y-35} ${x-5},${y-5}`:`M${x},${y} Q400,245 ${x2+(400-x2)*.025},${y2+(245-y2)*.025}`;
        return <path key={e.id} d={path} fill="none" stroke={COLORS[e.severity]} strokeWidth={(focus?2:1)+Math.min(2,Math.log2(e.events.length)*.3)} markerEnd="url(#orb-arrow)" opacity={focus?.95:selected?.14:detailed?.76:.52} onClick={()=>onSelect(e.id)}><title>{nodes.get(e.source)!.ip} → {nodes.get(e.target)!.ip} · {e.protocol} · {e.events.length}</title></path>;
      })}
      {graph.nodes.map(n=>{
        const [x,y]=xy(n.id),focus=selected===n.id||activeEdge?.source===n.id||activeEdge?.target===n.id;
        return <g key={n.id} onClick={()=>onSelect(n.id)}>{focus&&<circle cx={x} cy={y} r="10" fill="none" stroke="#dffbf8"/>}<circle cx={x} cy={y} r="5" fill={COLORS[n.severity]}/><title>{n.ip}</title></g>;
      })}
    </>}
  </svg>;
}

function Select({label,value,onChange,children}:{label:string;value:string;onChange:(value:string)=>void;children:React.ReactNode}) {
  return <label className="orb-field"><span>{label}</span><select value={value} onChange={e=>onChange(e.target.value)}>{children}</select></label>;
}

export function OrbitalView({labels,locale,initial}:{labels:Dictionary;locale:string;initial:Filters}) {
  const t=labels.orbital;const {request,expire}=useSession();
  const [mode,setMode]=useState<Mode>(initial.incident_id?"incident":"topology");
  const [draft,setDraft]=useState<Filters>(initial),[filters,setFilters]=useState<Filters>(initial),[cursor,setCursor]=useState(""),[revision,setRevision]=useState(0),[invalid,setInvalid]=useState(false);
  const [selected,setSelected]=useState(""),[event,setEvent]=useState(""),[signal,setSignal]=useState("");
  const [detailed,setDetailed]=useState(false);
  const contexts=useRef<Partial<Record<Mode,{filters:Filters;cursor:string;selected:string}>>>({});
  const [staticView,setStatic]=useState(false),[sceneState,setSceneState]=useState<"ready"|"unavailable"|"lost"|"loading">("loading"),[epoch,setEpoch]=useState(0);
  const [reduced,setReduced]=useState(true),[fullscreen,setFullscreen]=useState(false);
  const [action,setAction]=useState<{name:CameraAction;serial:number}>({name:"reset",serial:0});
  const stage=useRef<HTMLDivElement>(null);
  const select=useCallback((id:string)=>setSelected(id),[]);
  async function openDetail(setDetail:(id:string)=>void,id:string) {
    if(document.fullscreenElement&&document.fullscreenElement===stage.current)await document.exitFullscreen().catch(()=>{});
    setDetail(id);
  }
  useEffect(()=>{const m=matchMedia("(prefers-reduced-motion: reduce)");const update=()=>setReduced(m.matches);update();m.addEventListener("change",update);return ()=>m.removeEventListener("change",update);},[]);
  useEffect(()=>{const update=()=>setFullscreen(document.fullscreenElement===stage.current);document.addEventListener("fullscreenchange",update);return ()=>document.removeEventListener("fullscreenchange",update);},[]);
  const result=useResource(useCallback((s:AbortSignal)=>getObservations(request,filters,cursor,s),[request,filters,cursor]),revision);
  const sensors=useResource(useCallback((s:AbortSignal)=>listSensors(request,s),[request]),revision);
  const cases=useResource(useCallback((s:AbortSignal)=>listIncidents(request,CASE_FILTERS,0,s),[request]),revision);
  const page=result.status==="ready"&&!(mode==="incident"&&!filters.incident_id)?result.data:EMPTY;
  const graph=useMemo(()=>buildGraph(page),[page]);
  // Only what is drawn and listed gets the written endpoint name; evidence is still matched on the stored value.
  const shown=useMemo(()=>({...graph,nodes:graph.nodes.map(n=>({...n,ip:endpointName(n.ip,locale)}))}),[graph,locale]);
  const nodes=useMemo(()=>new Map(graph.nodes.map(n=>[n.id,n])),[graph]);
  const scopedCase=page.incidents.find(i=>i.id===filters.incident_id);
  const host=nodes.get(selected),edge=graph.edges.find(e=>e.id===selected);
  const eventIds=useMemo(()=>new Set(host?.events??edge?.events??[]),[host,edge]);
  const evidence=useMemo(()=>page.observations.filter(o=>eventIds.has(o.id)),[page,eventIds]);
  const signals=useMemo(()=>page.signals.filter(s=>s.event_ids.some(id=>eventIds.has(id))),[page,eventIds]);
  const signalIds=new Set(signals.map(s=>s.id));
  const incidents=page.incidents.filter(i=>i.signal_ids.some(id=>signalIds.has(id)));
  const matches=page.matches.filter(m=>eventIds.has(m.observation_id));
  const fallback=staticView||sceneState==="unavailable"||sceneState==="lost";
  const connected=host?graph.edges.filter(e=>e.source===host.id||e.target===host.id):[];
  const roles=host?[...new Set(evidence.flatMap(o=>[
    ...(o.src_ip===host.ip?[t.source]:[]),
    ...(o.dst_ip===host.ip?[t.destination]:[]),
  ]))]:[];
  const protocols=[...new Set(evidence.map(o=>o.protocol))].sort();
  const origins=[...new Set(evidence.map(o=>o.origin))];
  const originLabel=(o:string)=>(t.originLabels as Record<string,string>)[o]??o;
  const alertOrigins=[...new Set(page.observations.filter(isAlertEvidence).map(o=>o.origin))];
  const engines=[...new Set(evidence.map(o=>o.engine))].sort();
  const sensorIds=[...new Set(evidence.map(o=>o.sensor_id))];
  const evidenceBounds=evidence.map(o=>o.observed_at).sort();
  const sensorName=(id:string)=>sensors.status==="ready"?sensors.data.items.find(s=>s.id===id)?.name??id:id;
  const endpoint=(id:string,port:number|null)=>{
    const ip=endpointName(nodes.get(id)!.ip,locale);
    return port===null?ip:`${ip.includes(":")?`[${ip}]`:ip}:${port}`;
  };
  function updateScope(next:Filters) {
    setFilters(next);
    setEvent("");setSignal("");
    const url=new URL(window.location.href);
    writeOrbitalFilters(url,next);
    if(url.href!==window.location.href)window.history.replaceState(null,"",url);
  }
  function apply(e:React.FormEvent) {
    e.preventDefault();
    if(!validOrbitalRange(draft) || (draft.incident_id&&!isUuid(draft.incident_id))) {setInvalid(true);return;}
    setInvalid(false);updateScope({...draft,incident_id:mode==="topology"?"":draft.incident_id});setCursor("");setSelected("");setRevision(n=>n+1);
  }
  function switchMode(next:Mode){
    if(next===mode)return;
    // Globe is a presentation of the current evidence scope; keep its filters and selection.
    contexts.current[mode]={filters:{...filters},cursor,selected};
    const restore=contexts.current[next];
    if(next!=="globe"&&mode!=="globe"||next==="incident"&&filters.incident_id!==restore?.filters.incident_id||next==="topology"&&!!filters.incident_id){
      const target=restore??{filters:{...filters,incident_id:next==="incident"&&isUuid(draft.incident_id)?draft.incident_id:""},cursor:"",selected:""};
      updateScope(target.filters);setDraft(target.filters);setCursor(target.cursor);setSelected(target.selected);
    }
    setInvalid(false);setMode(next);
  }
  const command=(name:CameraAction)=>setAction(a=>({name,serial:a.serial+1}));
  const bounds=page.observations.map(o=>o.observed_at).sort();
  const display=(n:number)=>result.status === "loading" ? "…" : result.status === "error" ? "—" : n.toLocaleString(locale);
  const cameraButton=(name:CameraAction)=>{
    const text=name==="reset"?t.resetCamera:name==="in"?t.zoomIn:name==="out"?t.zoomOut:t[name];
    const icon={reset:"↺",fit:"⤢",focus:"◎",left:"↶",right:"↷",up:"↑",down:"↓",panLeft:"←",panRight:"→",in:"+",out:"−"}[name];
    const disabled=fallback||sceneState!=="ready"||(name==="focus"&&(mode==="globe"||!host&&!edge));
    return <span className="orb-tool" key={name}><button type="button" onClick={()=>command(name)} disabled={disabled} aria-label={text}><span aria-hidden="true">{icon}</span>{name==="reset"&&<span>{t.homeCamera}</span>}</button><span className="orb-tooltip" aria-hidden="true">{text}</span></span>;
  };
  return <div className="orbital-view" data-testid="orbital-view" data-state={result.status}>
    <p className="orb-scope">{t.scope}</p>
    <div className="orb-modes" role="group" aria-label={t.title}>{(["topology","globe","incident"] as const).map(m=><button key={m} type="button" aria-pressed={mode===m} onClick={()=>switchMode(m)}>{t[m]}</button>)}</div>
    <form onSubmit={apply} className="orb-filters card-surface" aria-label={t.filters}>
      <Select label={t.protocol} value={draft.protocol} onChange={protocol=>setDraft(f=>({...f,protocol}))}><option value="">{t.all}</option>{ORBITAL_PROTOCOLS.map(p=><option key={p}>{p}</option>)}</Select>
      <Select label={t.sensor} value={draft.sensor_id} onChange={sensor_id=>setDraft(f=>({...f,sensor_id}))}><option value="">{t.all}</option>{draft.sensor_id&&!(sensors.status==="ready"&&sensors.data.items.some(s=>s.id===draft.sensor_id))&&<option value={draft.sensor_id}>{draft.sensor_id}</option>}{sensors.status==="ready"&&sensors.data.items.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</Select>
      <Select label={t.severity} value={draft.severity} onChange={severity=>setDraft(f=>({...f,severity}))}><option value="">{t.all}</option>{Object.keys(labels.detections.severity).map(s=><option key={s} value={s}>{labels.detections.severity[s as keyof typeof labels.detections.severity]}</option>)}</Select>
      {(["since","until"] as const).map(key=><label key={key} className="orb-field"><span>{t[key]}</span><input type="datetime-local" step="any" value={toControl(draft[key])} onChange={e=>setDraft(f=>({...f,[key]:fromControl(e.target.value)}))}/></label>)}
      <Button type="submit">{t.apply}</Button><Button onClick={()=>{setDraft({...EMPTY_FILTERS});updateScope({...EMPTY_FILTERS});setCursor("");setSelected("");setInvalid(false);}}>{t.reset}</Button>
      {mode==="incident"&&<div className="orb-case-picker"><Select label={t.cases} value={draft.incident_id} onChange={incident_id=>{setDraft(f=>({...f,incident_id}));updateScope({...filters,incident_id});setCursor("");setSelected("");setInvalid(false);}}><option value="">{t.choose}</option>{isUuid(draft.incident_id)&&!(cases.status==="ready"&&cases.data.items.some(i=>i.id===draft.incident_id))&&<option value={draft.incident_id}>{scopedCase?titleOf(scopedCase,locale):draft.incident_id}</option>}{cases.status==="ready"&&cases.data.items.map(i=><option key={i.id} value={i.id}>{titleOf(i,locale)}</option>)}</Select><label className="orb-field"><span>{t.cases} ID</span><input value={draft.incident_id} onChange={e=>setDraft(f=>({...f,incident_id:e.target.value}))} placeholder="UUID"/></label><p>{t.caseHint}</p></div>}
      {(sensors.status==="error"||cases.status==="error")&&<p role="status">{t.error}</p>}
    </form>
    {invalid&&<Notice tone="warning">{t.invalid}</Notice>}
    {result.status==="error"&&<Notice tone="danger"><span>{t.error}</span> <Button onClick={()=>setRevision(n=>n+1)}>{t.refresh}</Button></Notice>}
    {result.status==="loading"&&<p role="status">{t.loading}</p>}
    {alertOrigins.length>0&&<Notice tone="info" testId="orbital-alert-scope"><span>{alertOrigins.map(originLabel).join(" · ")}</span> — {t.liveScope}</Notice>}
    <div className="soc-metric-grid"><MetricCard label={t.hosts} value={display(graph.nodes.length)} note={t.abstract}/><MetricCard label={t.edges} value={display(graph.edges.length)} note={t.connection}/><MetricCard label={t.records} value={display(page.observations.length)} note={t.sample}/><MetricCard label={t.sharedFlows} value={display(page.flow_links.length)} note={t.sharedFlowsNote} testId="orbital-shared-flows"/></div>
    <div className="orb-page-bar">
      {(graph.omitted>0||page.context_limited)?<details className="orb-limit" data-testid="orbital-limit"><summary>{t.omitted}: <strong>{graph.omitted.toLocaleString(locale)}</strong>{page.context_limited&&<span> · {t.contextLimit}</span>}</summary><p>{t.limited}</p></details>:<p className="orb-page-note">{t.sample}</p>}
      <div className="orb-pagination"><Button disabled={!cursor} onClick={()=>{setCursor("");setSelected("");}}>{t.first}</Button><Button disabled={!page.next_cursor} onClick={()=>{setCursor(page.next_cursor!);setSelected("");}}>{t.next} <span aria-hidden="true">→</span></Button></div>
    </div>
    {mode==="incident"&&scopedCase&&<Link className="inline-block text-sm text-primary underline" data-testid="orbital-case-link" href={`/incidents/${scopedCase.id}`}>{t.openIncident}: {titleOf(scopedCase,locale)}</Link>}
    <div className="orb-workspace" ref={stage}>
      <div className="orb-main">
        <div className="orb-stage" data-testid="orbital-stage" data-renderer={fallback?"static":sceneState}>
          {!staticView&&<Scene graph={shown} globe={mode==="globe"} reduced={reduced} epoch={epoch} selected={selected} detailed={detailed} action={action} label={mode==="globe"?t.illustrative:t.abstract} countLabel={t.count} onSelect={select} onState={setSceneState}/>}
          {fallback&&<StaticGraph graph={shown} globe={mode==="globe"} selected={selected} detailed={detailed} label={mode==="globe"?t.illustrative:t.abstract} onSelect={select}/>}
          <div className="orb-stage-head"><span>{mode==="globe"?"DEMO · "+t.illustrative:t.abstract}</span></div>
          <div className="orb-stage-caption"><p>{mode==="globe"?t.geo:t.runNote}</p></div>
          {mode!=="globe"&&page.observations.length===0&&result.status==="ready"&&<div className="orb-empty">{mode==="incident"&&!filters.incident_id?t.choose:t.noData}</div>}
        </div>
        <div className="orb-camera" role="group" aria-label={t.controls}>
          <div className="orb-control-group" role="group" aria-label={t.navigation}>{(["reset","fit","focus","out","in"] as const).map(cameraButton)}</div>
          <details className="orb-advanced"><summary>{t.moreCamera}</summary><div className="orb-control-group" role="group" aria-label={t.rotation}>{(["left","right","up","down"] as const).map(cameraButton)}</div><div className="orb-control-group" role="group" aria-label={t.pan}>{(["panLeft","panRight"] as const).map(cameraButton)}</div></details>
          <div className="orb-control-group orb-view-controls">
          <button type="button" aria-pressed={staticView} onClick={()=>setStatic(s=>!s)}>{staticView?t.webgl:t.static}</button>
          <button type="button" onClick={()=>{if(!stage.current)return;if(document.fullscreenElement)void document.exitFullscreen().catch(()=>{});else if(stage.current.requestFullscreen)void stage.current.requestFullscreen().catch(()=>{});}}>{fullscreen?t.exitFullscreen:t.fullscreen}</button>
          </div>
        </div>
        <div className="orb-explore">
          <Select label={t.quickSelect} value={host||edge?selected:""} onChange={select}><option value="">{t.select}</option><optgroup label={t.nodeList}>{shown.nodes.map(n=><option key={n.id} value={n.id}>{n.ip} · {n.events.length} · {n.run.slice(0,8)}</option>)}</optgroup><optgroup label={t.edgeList}>{graph.edges.map(e=><option key={e.id} value={e.id}>{endpoint(e.source,e.src_port)} → {endpoint(e.target,e.dst_port)} · {e.protocol}</option>)}</optgroup></Select>
          <button type="button" className="orb-evidence-jump" data-testid="orbital-evidence-jump" disabled={!host&&!edge} onClick={()=>{const target=stage.current?.querySelector<HTMLElement>('.orb-detail h2');target?.scrollIntoView({block:"start",behavior:reduced?"instant":"smooth"});target?.focus({preventScroll:true});}}>{t.inspect} <span aria-hidden="true">↗</span></button>
          <button type="button" aria-pressed={detailed} onClick={()=>setDetailed(v=>!v)}>{t.connections}</button>
        </div>
        <p className="orb-disclosure-note">{t.disclosure}</p>
        <p className="orb-help">{t.controls}</p>
        {fallback&&<Notice tone="info">{t.fallback} <Button onClick={()=>{setStatic(false);setSceneState("loading");setEpoch(n=>n+1);}}>{t.retry}</Button></Notice>}
        <div className="orb-legend" aria-label={t.legend}><strong>{t.severity}</strong><span><i style={{background:COLORS.unknown}}/>{t.neutral}</span>{(["info","low","medium","high","critical"] as const).map(s=><span key={s}><i style={{background:COLORS[s]}}/>{labels.detections.severity[s]}</span>)}</div>
        <div className="orb-time"><span>{t.timeline}</span><strong>{bounds.length?`${formatDateTime(bounds[0])} → ${formatDateTime(bounds.at(-1))}`:"—"}</strong></div>
        <details className="orb-access card-surface"><summary>{t.nodeList} · {graph.nodes.length}</summary><div className="orb-node-list">{shown.nodes.map(n=><button type="button" key={n.id} aria-pressed={selected===n.id} onClick={()=>select(n.id)} title={`${n.ip} · ${n.run}`}>{n.ip}<small>{n.events.length} · {t[n.classification]}</small></button>)}</div></details>
        <details className="orb-access card-surface"><summary>{t.edgeList} · {graph.edges.length}</summary><div className="orb-edge-list">{graph.edges.map(e=><button type="button" key={e.id} aria-pressed={selected===e.id} onClick={()=>select(e.id)}>{endpoint(e.source,e.src_port)} → {endpoint(e.target,e.dst_port)} · {e.protocol} · {e.events.length}</button>)}</div></details>
      </div>
      <aside className="orb-detail card-surface" data-testid="orbital-selection" aria-labelledby="orbital-detail-title">
        <div aria-live="polite"><p className="orb-eyebrow">{t.selected}</p><h2 id="orbital-detail-title" tabIndex={-1}>{host?endpointName(host.ip,locale):(edge?edge.protocol:t.select)}</h2></div>
        {!host&&!edge?<p>{t.selectHint}</p>:<>
          {host&&<p>{t[host.classification]} · {roles.join(" / ")}</p>}
          {edge&&<div className="orb-endpoints" aria-label={t.direction}><button type="button" onClick={()=>select(edge.source)}><small>{t.source}</small>{endpoint(edge.source,edge.src_port)}</button><span aria-hidden="true">→</span><button type="button" onClick={()=>select(edge.target)}><small>{t.destination}</small>{endpoint(edge.target,edge.dst_port)}</button></div>}
          <dl className="orb-facts">
            <div><dt>{t.count}</dt><dd>{eventIds.size.toLocaleString(locale)}</dd></div>
            <div><dt>{t.protocol}</dt><dd>{protocols.join(", ")}{edge&&edge.transport!==edge.protocol?` (${edge.transport})`:""}</dd></div>
            <div><dt>{t.timeline}</dt><dd>{formatDateTime(evidenceBounds[0])} → {formatDateTime(evidenceBounds.at(-1))}</dd></div>
            <div><dt>{t.engine}</dt><dd>{engines.join(", ")}</dd></div>
            <div><dt>{t.sensor}</dt><dd>{sensorIds.map(sensorName).join(", ")}</dd></div>
            <div><dt>{t.origin}</dt><dd data-testid="orbital-origins">{origins.map(o=>originLabel(o)).join(", ")}</dd></div>
            <div><dt>{t.run}</dt><dd><code>{host?.run??nodes.get(edge!.source)!.run}</code></dd></div>
          </dl>
          <h3>{t.evidence}</h3><ol className="orb-evidence">{evidence.map(o=><li key={o.id}>{isAlertEvidence(o)
            // Alert samples live in the incident evidence, not in engine telemetry: nothing to open there.
            ?<div className="orb-evidence-sample" data-testid="orbital-alert-sample">{formatDateTime(o.observed_at)}<span>{o.engine} · {o.protocol} · {o.log_file}:{o.line_number}</span><span>{t.packetEvidence}</span><code>{o.id}</code></div>
            :<button type="button" onClick={()=>void openDetail(setEvent,o.id)}>{formatDateTime(o.observed_at)}<span>{o.engine} · {o.protocol} · {o.log_file}:{o.line_number}</span><code>{o.id}</code></button>}<details><summary>SHA-256 / {t.source}</summary><code>{o.record_sha256}</code><p>{t.sensor}: {o.sensor_id}</p><p>{t.origin}: {originLabel(o.origin)}</p><p>{t.run}: {o.run_id}</p></details></li>)}</ol>
          {host&&<><h3>{t.connected}</h3><ul className="orb-neighbors">{connected.map(e=><li key={e.id}><button type="button" className="orb-context-link" onClick={()=>select(e.id)}>{endpoint(e.source,e.src_port)} → {endpoint(e.target,e.dst_port)}<span>{e.protocol} · {e.events.length.toLocaleString(locale)} {t.count}</span></button></li>)}</ul></>}
          <h3>{t.signals}</h3>{signals.length?signals.map(s=><button type="button" key={s.id} className="orb-context-link" onClick={()=>void openDetail(setSignal,s.id)}>{titleOf(s,locale)} <span>{labels.detections.severity[s.severity]}</span></button>):<p>{t.noContext}</p>}
          <h3>{t.incidents}</h3>{incidents.length?incidents.map(i=><Link className="orb-context-link" key={i.id} href={`/incidents/${i.id}`}>{titleOf(i,locale)}<span>{t.risk}: {i.risk_score.toLocaleString(locale)} / 100 · {labels.incidents.severity[i.severity]}</span></Link>):<p>{t.emptyContext}</p>}
          <h3>{t.intelligence}</h3><p>{t.intelNote}</p>{matches.map(m=><Link key={m.id} className="orb-context-link" href={`/intelligence/indicators/${m.indicator_id}`}>{m.value}<span>{m.field} · {m.status==="active"?t.active:t.withdrawn} · {m.providers.join(", ")}</span></Link>)}
        </>}
      </aside>
    </div>
    {event&&<EventDetailDrawer key={event} eventId={event} labels={labels.telemetry} telemetryLinkLabel={t.openTelemetry} onClose={()=>setEvent("")} onUnauthorized={expire}/>}
    {signal&&<SignalDetailDialog key={signal} id={signal} labels={labels.detections} locale={locale} onClose={()=>setSignal("")}/>}
  </div>;
}
