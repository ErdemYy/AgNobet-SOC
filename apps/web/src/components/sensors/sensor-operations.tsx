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

export function SensorOperationsPanel({sensor,labels,identityLabel}:{sensor:Sensor;labels:Labels;identityLabel:string}) {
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
      <div data-testid="certificate-status" className="space-y-3 border-b border-line pb-5"><h3 className="text-sm text-fg">{labels.certificateStatus}</h3><Chip tone={result.data.certificate?.state==="valid"?"success":"warning"}>{labels.certificateStates[result.data.certificate?.state??"unknown"]}</Chip><p className="max-w-3xl text-xs leading-relaxed text-muted">{labels.certificateNote}</p>{result.data.certificate?.remaining_seconds!=null&&<p className="font-mono text-xs text-muted">{labels.remainingSeconds}: {number(result.data.certificate.remaining_seconds)}</p>}</div>
      {result.data.certificate&&["expiring_soon","expired","revoked","not_verified"].includes(result.data.certificate.state)&&<Notice tone="warning">{labels.certificateWarning}</Notice>}
      <div className="grid min-w-0 gap-4 sm:grid-cols-2"><MetricCard label={labels.state} value={labels.states[result.data.trust_state]} note={labels.disabled} testId="sensor-trust-state"/><MetricCard label={labels.heartbeat} value={labels.connectionStates[result.data.connection_state]} note={result.data.last_authenticated_heartbeat_at?formatDateTime(result.data.last_authenticated_heartbeat_at):labels.heartbeatNote}/></div>
      {(result.data.connection_state==="stale"||result.data.connection_state==="credential_unavailable")&&<Notice tone="warning">{labels.connectionWarning}</Notice>}
      {result.data.accepted_batches!==undefined&&<div className="space-y-4 border-t border-line pt-5"><h3 className="text-sm text-fg">{labels.labAdmission}</h3><p className="max-w-3xl text-xs leading-relaxed text-muted">{labels.labAdmissionNote}</p><div className="grid min-w-0 grid-cols-2 gap-3 lg:grid-cols-4"><MetricCard label={labels.acceptedBatches} value={number(result.data.accepted_batches)} note={null}/><MetricCard label={labels.rejectedBatches} value={number(result.data.rejected_batches)} note={null}/><MetricCard label={labels.pendingBatches} value={number(result.data.pending_batches)} note={null}/><MetricCard label={labels.deadLetterBatches} value={number(result.data.dead_letter_batches)} note={null}/></div><dl className="grid min-w-0 gap-4 text-xs sm:grid-cols-2"><div><dt className="text-muted">{labels.lastBatch}</dt><dd className="mt-1 break-words font-mono text-fg">{result.data.last_batch_accepted_at?formatDateTime(result.data.last_batch_accepted_at):labels.none}</dd></div><div><dt className="text-muted">{labels.oldestPending}</dt><dd className="mt-1 break-words font-mono text-fg">{result.data.oldest_pending_at?formatDateTime(result.data.oldest_pending_at):labels.none}</dd></div></dl></div>}
      <div className="border-l-2 border-primary/40 pl-4"><p className="text-sm font-medium text-fg">{labels.disabled}</p><p className="mt-2 max-w-3xl text-xs leading-relaxed text-muted">{labels.disabledNote}</p></div>
      <details className="border-t border-line pt-4"><summary className="cursor-pointer py-2 text-sm text-fg">{labels.provenance}</summary><div className="mt-4"><Distribution rows={[{label:labels.synthetic,value:result.data.synthetic_observations},{label:labels.pcap,value:result.data.offline_pcap_observations},{label:labels.unverified,value:result.data.unverified_observations}]} empty={labels.noEvidence}/></div></details>
      <details className="border-t border-line pt-4"><summary className="cursor-pointer py-2 text-sm text-fg">{labels.metadata}</summary><div className="mt-4 space-y-3">
      {result.data.enrollment&&<dl className="grid gap-3 text-xs text-muted sm:grid-cols-2"><div><dt>{labels.expires}</dt><dd className="mt-1 font-mono text-fg">{formatDateTime(result.data.enrollment.expires_at)}</dd></div>{isAdmin&&result.data.enrollment.certificate_sha256&&<div className="min-w-0"><dt>{labels.fingerprint}</dt><dd className="mt-1 break-all font-mono text-fg">{result.data.enrollment.certificate_sha256}</dd></div>}</dl>}
      {result.data.credential&&<p className="text-xs text-muted">{labels.credentialExpires}: <span className="font-mono text-fg">{formatDateTime(result.data.credential.expires_at)}</span></p>}
      {isAdmin && result.data.credential && <dl className="space-y-2 text-xs text-muted">
        <div><dt>{identityLabel}</dt><dd className="break-all font-mono text-fg">{result.data.credential.id}</dd></div>
        {result.data.credential.certificate_sha256 && <div><dt>{labels.fingerprint}</dt><dd className="break-all font-mono text-fg">{result.data.credential.certificate_sha256}</dd></div>}
      </dl>}
      {result.data.credential?.authenticated_at&&<p className="text-xs text-muted">{labels.certificateVerified}: <span className="font-mono text-fg">{formatDateTime(result.data.credential.authenticated_at)}</span></p>}
      {result.data.credential?.certificate_expires_at&&<p className="text-xs text-muted">{labels.certificateExpires}: <span className="font-mono text-fg">{formatDateTime(result.data.credential.certificate_expires_at)}</span></p>}
      </div></details>
      {isAdmin&&sensor.mode==="remote"&&<div className="space-y-4 border-t border-line pt-5">
        <form onSubmit={e=>{e.preventDefault();setConfirm("prepare");}} className="flex min-w-0 flex-wrap items-end gap-3">
          <label className="block min-w-0 flex-1 basis-72 text-xs text-muted"><span>{labels.fingerprint}</span><input value={fingerprint} onChange={e=>setFingerprint(e.target.value)} required pattern="[a-f0-9]{64}" maxLength={64} autoComplete="off" spellCheck={false} aria-describedby="fingerprint-hint" className="mt-2 block w-full min-w-0 p-3 font-mono text-xs" disabled={!sensor.enabled||busy}/></label>
          <Button type="submit" disabled={!sensor.enabled||busy||!/^[a-f0-9]{64}$/.test(fingerprint)}>{labels.prepare}</Button>
        </form><p id="fingerprint-hint" className="max-w-3xl text-xs leading-relaxed text-muted">{labels.fingerprintHint}</p><p className="max-w-3xl text-xs leading-relaxed text-muted">{labels.rotationNote}</p>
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
      {result.data.pipeline.database!=="up"&&<Notice tone="warning">{labels.databaseUnavailable}</Notice>}
      <details className="border-t border-line pt-4"><summary className="cursor-pointer py-2 text-sm text-fg">{labels.recoverySummary}</summary><dl className="mt-4 grid gap-4 text-xs sm:grid-cols-2">{[[labels.migrationVersion,result.data.migration_version??labels.unknownMeasurement],[labels.pendingBatches,number(result.data.pending_receipts)],[labels.deadLetterBatches,number(result.data.needs_review_receipts)],[labels.workerReadiness,labels.unknownMeasurement],[labels.backupVerification,labels.unknownMeasurement]].map(([label,value])=><div key={label}><dt className="text-muted">{label}</dt><dd className="mt-2 font-mono text-fg">{value}</dd></div>)}</dl></details>
      {result.data.laboratory_database_budget_bytes!=null&&<p className="text-xs text-muted">{labels.labStorageLimit}: {(result.data.laboratory_database_budget_bytes/1048576).toFixed(0)} MiB · {labels.storageStates[result.data.laboratory_storage_state??"unknown"]}</p>}
      {(result.data.laboratory_storage_state==="near_budget"||result.data.laboratory_storage_state==="over_budget")&&<Notice tone="warning">{labels.labStorageWarning}</Notice>}
      <div className="grid min-w-0 gap-3 sm:grid-cols-3"><MetricCard label={labels.queueLag} value={number(result.data.pipeline.stream.lag)} note={labels.queueNote}/><MetricCard label={labels.pending} value={number(result.data.pipeline.stream.pending)} note={labels.queueNote}/><MetricCard label={labels.dlq} value={number(result.data.pipeline.stream.dead_letter_length)} note={labels.queueNote}/></div>
      <div className="space-y-3 border-t border-line pt-5"><p className="flex flex-wrap justify-between gap-3 text-sm text-fg"><span>{labels.dbUsage}</span><strong className="font-mono font-normal">{result.data.database_bytes===null?"—":`${(result.data.database_bytes/1048576).toFixed(2)} MiB`}</strong></p><p className="text-xs text-muted">{labels.budget}: {(result.data.database_budget_bytes/1073741824).toFixed(2)} GiB · <span data-testid="storage-state">{labels.storageStates[result.data.storage_state]}</span></p><p className="max-w-3xl text-xs leading-relaxed text-muted">{labels.storageNote}</p></div>
      <details className="border-t border-line pt-4"><summary className="cursor-pointer py-2 text-xs text-fg">{labels.retention}</summary><p className="my-4 max-w-3xl text-xs leading-relaxed text-muted">{labels.retentionNote} · {result.data.observation_retention_days} d</p><Button onClick={()=>void dryRun()} loading={busy}>{labels.preview}</Button>{failed&&<p role="alert" className="mt-3 text-sm text-warning">{labels.actionError}</p>}{preview&&<div role="status" className="mt-4 space-y-2 text-sm text-muted"><p>{labels.candidates}: {preview.candidates.length}</p>{preview.truncated&&<p>{labels.truncated}</p>}<p>{labels.noDeletion}</p></div>}</details>
    </>}
  </section>;
}
