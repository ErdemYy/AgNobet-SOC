"use client";

import {useCallback,useState} from "react";
import {useSession} from "@/components/auth/session-provider";
import {Button,Chip,Dialog,Notice} from "@/components/ui/primitives";
import {Distribution,MetricCard} from "@/components/ui/soc";
import {useResource} from "@/components/ui/use-resource";
import {formatDateTime} from "@/lib/format";
import {getSensorOperations,getOperationsHealth,mutateTrust,previewRetention,type TrustAction,type RetentionPreview} from "@/lib/sensor-operations";
import type {Sensor} from "@/lib/sensors";
import type {SensorLabels} from "./sensor-status";

type Labels=SensorLabels["operations"];
const number=(value:number|null|undefined)=>value==null?"—":value.toLocaleString();

export function SensorOperationsPanel({sensor,labels}:{sensor:Sensor;labels:Labels}) {
  const {request,isAdmin}=useSession();
  const [revision,setRevision]=useState(0),[fingerprint,setFingerprint]=useState("");
  const [confirm,setConfirm]=useState<TrustAction|null>(null),[busy,setBusy]=useState(false);
  const [notice,setNotice]=useState<"success"|"danger"|null>(null);
  const result=useResource(useCallback((signal:AbortSignal)=>getSensorOperations(request,sensor.id,signal),[request,sensor.id]),revision);
  async function act(action:TrustAction) {
    if(result.status!=="ready")return;
    setBusy(true);setNotice(null);
    const response=await mutateTrust(request,sensor.id,action,fingerprint,result.data.enrollment?.id);
    setBusy(false);setConfirm(null);setNotice(response.ok?"success":"danger");setRevision(n=>n+1);
  }
  return <section className="card-surface min-w-0 space-y-5 p-5 sm:p-7" aria-labelledby="sensor-trust-title" data-testid="sensor-operations" data-state={result.status}>
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 id="sensor-trust-title" className="section-index">{labels.title}</h2><p className="mt-3 max-w-3xl text-sm leading-relaxed text-muted">{labels.lead}</p></div><Button onClick={()=>setRevision(n=>n+1)} disabled={busy}>{labels.refresh}</Button></div>
    {notice&&<Notice tone={notice}>{notice==="success"?labels.saved:labels.actionError}</Notice>}
    {result.status==="loading"&&<p role="status" className="text-sm text-muted">{labels.loading}</p>}
    {result.status==="error"&&<Notice tone="warning">{labels.error}</Notice>}
    {result.status==="ready"&&<>
      <div className="grid min-w-0 gap-4 sm:grid-cols-2"><MetricCard label={labels.state} value={labels.states[result.data.trust_state]} note={labels.disabled} testId="sensor-trust-state"/><MetricCard label={labels.heartbeat} value={labels.notMeasured} note={labels.heartbeatNote}/></div>
      <div className="border-l-2 border-primary/40 pl-4"><p className="text-sm font-medium text-fg">{labels.disabled}</p><p className="mt-2 max-w-3xl text-xs leading-relaxed text-muted">{labels.disabledNote}</p></div>
      <div><h3 className="mb-4 text-sm text-fg">{labels.provenance}</h3><Distribution rows={[{label:labels.synthetic,value:result.data.synthetic_observations},{label:labels.pcap,value:result.data.offline_pcap_observations},{label:labels.unverified,value:result.data.unverified_observations}]} empty={labels.noEvidence}/></div>
      {result.data.enrollment&&<dl className="grid gap-3 text-xs text-muted sm:grid-cols-2"><div><dt>{labels.expires}</dt><dd className="mt-1 font-mono text-fg">{formatDateTime(result.data.enrollment.expires_at)}</dd></div>{isAdmin&&result.data.enrollment.certificate_sha256&&<div className="min-w-0"><dt>{labels.fingerprint}</dt><dd className="mt-1 break-all font-mono text-fg">{result.data.enrollment.certificate_sha256}</dd></div>}</dl>}
      {result.data.credential&&<p className="text-xs text-muted">{labels.credentialExpires}: <span className="font-mono text-fg">{formatDateTime(result.data.credential.expires_at)}</span></p>}
      {isAdmin&&sensor.mode==="remote"&&<div className="space-y-4 border-t border-line pt-5">
        <form onSubmit={e=>{e.preventDefault();setConfirm("prepare");}} className="flex min-w-0 flex-wrap items-end gap-3">
          <label className="block min-w-0 flex-1 basis-72 text-xs text-muted"><span>{labels.fingerprint}</span><input value={fingerprint} onChange={e=>setFingerprint(e.target.value)} required pattern="[a-f0-9]{64}" maxLength={64} autoComplete="off" spellCheck={false} aria-describedby="fingerprint-hint" className="mt-2 block w-full min-w-0 p-3 font-mono text-xs" disabled={!sensor.enabled||busy}/></label>
          <Button type="submit" disabled={!sensor.enabled||busy||!/^[a-f0-9]{64}$/.test(fingerprint)}>{labels.prepare}</Button>
        </form><p id="fingerprint-hint" className="max-w-3xl text-xs leading-relaxed text-muted">{labels.fingerprintHint}</p>
        <div className="flex flex-wrap gap-3">
          {result.data.trust_state==="pending"&&<Button disabled={busy||!sensor.enabled} onClick={()=>setConfirm("approve")}>{labels.approve}</Button>}
          {(result.data.enrollment||result.data.credential)&&<Button variant="danger" disabled={busy||result.data.trust_state==="revoked"} onClick={()=>setConfirm("revoke")}>{labels.revoke}</Button>}
        </div>
      </div>}
      {isAdmin&&<details className="border-t border-line pt-4"><summary className="cursor-pointer py-2 text-xs text-muted">{labels.audit}</summary>{result.data.audit.length?<ol className="mt-3 space-y-3">{result.data.audit.map((r,i)=><li key={i} className="flex flex-wrap justify-between gap-2 border-b border-line py-2 font-mono text-[11px]"><span className="break-all text-fg">{r.action} · {r.outcome}</span><time className="text-muted">{formatDateTime(r.occurred_at)}</time></li>)}</ol>:<p className="mt-3 text-xs text-muted">{labels.auditEmpty}</p>}</details>}
    </>}
    {confirm&&<Dialog title={labels.confirmTitle} onClose={()=>{if(!busy)setConfirm(null);}} testId="sensor-trust-confirm"><p className="text-sm text-fg">{labels[confirm]}</p><p className="mt-3 text-sm leading-relaxed text-muted">{labels.confirmNote}</p><div className="mt-6 flex flex-wrap justify-end gap-3"><Button onClick={()=>setConfirm(null)} disabled={busy}>{labels.cancel}</Button><Button onClick={()=>void act(confirm)} loading={busy}>{labels.confirm}</Button></div></Dialog>}
  </section>;
}

export function OperationsHealthPanel({labels}:{labels:Labels}) {
  const {request}=useSession();const [revision,setRevision]=useState(0);
  const [preview,setPreview]=useState<RetentionPreview|null>(null),[busy,setBusy]=useState(false),[failed,setFailed]=useState(false);
  const result=useResource(useCallback((signal:AbortSignal)=>getOperationsHealth(request,signal),[request]),revision);
  async function dryRun(){setBusy(true);setFailed(false);setPreview(null);const response=await previewRetention(request);setBusy(false);if(response.ok)setPreview(response.data);else setFailed(true);}
  return <section className="card-surface min-w-0 space-y-5 p-5 sm:p-7" aria-labelledby="operations-health-title" data-testid="operations-health" data-state={result.status}>
    <div className="flex flex-wrap items-center justify-between gap-3"><h2 id="operations-health-title" className="section-index">{labels.health}</h2><Button onClick={()=>setRevision(n=>n+1)}>{labels.refresh}</Button></div>
    <Chip tone="muted">{labels.disabled}</Chip><p className="max-w-3xl text-xs leading-relaxed text-muted">{labels.disabledNote}</p>
    {result.status==="loading"&&<p role="status" className="text-sm text-muted">{labels.loading}</p>}
    {result.status==="error"&&<Notice tone="warning">{labels.error}</Notice>}
    {result.status==="ready"&&<>
      {!result.data.pipeline.stream.reachable&&<Notice tone="warning">{labels.queueUnavailable}</Notice>}
      <div className="grid min-w-0 gap-3 sm:grid-cols-3"><MetricCard label={labels.queueLag} value={number(result.data.pipeline.stream.lag)} note={labels.queueNote}/><MetricCard label={labels.pending} value={number(result.data.pipeline.stream.pending)} note={labels.queueNote}/><MetricCard label={labels.dlq} value={number(result.data.pipeline.stream.dead_letter_length)} note={labels.queueNote}/></div>
      <div className="space-y-3 border-t border-line pt-5"><p className="flex flex-wrap justify-between gap-3 text-sm text-fg"><span>{labels.dbUsage}</span><strong className="font-mono font-normal">{result.data.database_bytes===null?"—":`${(result.data.database_bytes/1048576).toFixed(2)} MiB`}</strong></p><p className="text-xs text-muted">{labels.budget}: {(result.data.database_budget_bytes/1073741824).toFixed(2)} GiB · <span data-testid="storage-state">{labels.storageStates[result.data.storage_state]}</span></p><p className="max-w-3xl text-xs leading-relaxed text-muted">{labels.storageNote}</p></div>
      <details className="border-t border-line pt-4"><summary className="cursor-pointer py-2 text-xs text-fg">{labels.retention}</summary><p className="my-4 max-w-3xl text-xs leading-relaxed text-muted">{labels.retentionNote} · {result.data.observation_retention_days} d</p><Button onClick={()=>void dryRun()} loading={busy}>{labels.preview}</Button>{failed&&<p role="alert" className="mt-3 text-sm text-warning">{labels.actionError}</p>}{preview&&<div role="status" className="mt-4 space-y-2 text-sm text-muted"><p>{labels.candidates}: {preview.candidates.length}</p>{preview.truncated&&<p>{labels.truncated}</p>}<p>{labels.noDeletion}</p></div>}</details>
    </>}
  </section>;
}
