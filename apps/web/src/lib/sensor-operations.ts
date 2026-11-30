import type {RequestFn} from "./api";
import {parseHealth, type TelemetryHealth} from "./telemetry";
import {isRec, oneOf} from "./validate";
import {isUuid} from "./incidents";

export const TRUST_STATES = ["disabled","local_offline","unprepared","pending","approved","credential_prepared","enrolled","expired","revoked"] as const;
export type TrustState = typeof TRUST_STATES[number];
export const CONNECTION_STATES = ["not_measured","verified_recent","stale","credential_unavailable"] as const;
export const CERTIFICATE_STATES=["valid","expiring_soon","expired","revoked","not_verified","unknown"] as const;
const date = (value: unknown): value is string => typeof value === "string" && Number.isFinite(Date.parse(value));
const nullableDate = (value: unknown): value is string|null => value === null || date(value);
const count = (value: unknown): value is number => typeof value === "number" && Number.isSafeInteger(value) && value>=0;
export interface SensorOperations {
  certificate?:{state:typeof CERTIFICATE_STATES[number];expires_at:string|null;remaining_seconds:number|null;warning_seconds:number};
  sensor_id:string;trust_state:TrustState;connection_state:"not_measured"|"verified_recent"|"stale"|"credential_unavailable";last_authenticated_heartbeat_at:string|null;remote_ingestion_enabled:false;
  last_batch_accepted_at?:string|null;last_batch_rejected_at?:string|null;oldest_pending_at?:string|null;
  accepted_batches?:number;rejected_batches?:number;pending_batches?:number;dead_letter_batches?:number;
  synthetic_observations:number;offline_pcap_observations:number;unverified_observations:number;
  enrollment:{id:string;expires_at:string;approved_at:string|null;consumed_at:string|null;revoked_at:string|null;certificate_sha256:string|null}|null;
  credential:{id:string;expires_at:string;revoked_at:string|null;authenticated_at?:string|null;certificate_expires_at?:string|null;certificate_sha256?:string|null}|null;
  audit:{occurred_at:string;action:string;outcome:string}[];
}
export function parseSensorOperations(value:unknown):SensorOperations|null {
  if(!isRec(value)||!isUuid(value.sensor_id)||!oneOf(value.trust_state,TRUST_STATES)||value.remote_ingestion_enabled!==false||!oneOf(value.connection_state,["not_measured","verified_recent","stale","credential_unavailable"])||!nullableDate(value.last_authenticated_heartbeat_at)||![value.synthetic_observations,value.offline_pcap_observations,value.unverified_observations].every(count)||!Array.isArray(value.audit)||value.audit.length>20) return null;
  if((value.connection_state==="not_measured")!==(value.last_authenticated_heartbeat_at===null))return null;
  if(![value.last_batch_accepted_at,value.last_batch_rejected_at,value.oldest_pending_at].every(v=>v===undefined||nullableDate(v))||![value.accepted_batches,value.rejected_batches,value.pending_batches,value.dead_letter_batches].every(v=>v===undefined||count(v)))return null;
  const e=value.enrollment,c=value.credential;
  if(e!==null&&(!isRec(e)||!isUuid(e.id)||!date(e.expires_at)||![e.approved_at,e.consumed_at,e.revoked_at].every(nullableDate)||(e.certificate_sha256!==null&&(typeof e.certificate_sha256!=="string"||!/^[a-f0-9]{64}$/.test(e.certificate_sha256)))))return null;
  if(c!==null&&(!isRec(c)||!isUuid(c.id)||!date(c.expires_at)||!nullableDate(c.revoked_at)))return null;
  if(c!==null&&isRec(c)&&c.authenticated_at!==undefined&&!nullableDate(c.authenticated_at))return null;
  if(c!==null&&isRec(c)&&c.certificate_expires_at!==undefined&&!nullableDate(c.certificate_expires_at))return null;
  if(isRec(c)&&c.certificate_sha256!=null&&(typeof c.certificate_sha256!=="string"||!/^[a-f0-9]{64}$/.test(c.certificate_sha256)))return null;
  const cert=value.certificate;
  if(cert!==undefined){
    if(!isRec(cert)||!oneOf(cert.state,CERTIFICATE_STATES)||!nullableDate(cert.expires_at)||!count(cert.warning_seconds)||(cert.remaining_seconds!==null&&(typeof cert.remaining_seconds!=="number"||!Number.isSafeInteger(cert.remaining_seconds))))return null;
    if((cert.expires_at===null)!==(cert.remaining_seconds===null))return null;
    if(["valid","expiring_soon","expired"].includes(String(cert.state))&&(!isRec(c)||!date(c.authenticated_at)||c.revoked_at!==null||cert.expires_at!==c.certificate_expires_at))return null;
    if(cert.state==="revoked"&&(!isRec(c)||!date(c.revoked_at)))return null;
  }
  if(value.connection_state==="verified_recent"&&(!isRec(c)||!date(c.authenticated_at)||c.revoked_at!==null))return null;
  if(!value.audit.every(r=>isRec(r)&&date(r.occurred_at)&&typeof r.action==="string"&&typeof r.outcome==="string"))return null;
  return value as unknown as SensorOperations;
}
const STORAGE_STATES=["within_budget","near_budget","over_budget","unknown"] as const;
export interface OperationsHealth {
  migration_version?:string|null;pending_receipts?:number|null;needs_review_receipts?:number|null;worker_readiness?:"not_measured";backup_verification?:"not_measured";
  laboratory_database_budget_bytes?:number|null;laboratory_storage_state?:"within_budget"|"near_budget"|"over_budget"|"unknown"|null;
  checked_at:string;remote_ingestion_enabled:false;cleanup_enabled:false;pipeline:TelemetryHealth;database_bytes:number|null;database_budget_bytes:number;storage_state:typeof STORAGE_STATES[number];observation_retention_days:number;
}
export function parseOperationsHealth(value:unknown):OperationsHealth|null {
  if(!isRec(value)||!date(value.checked_at)||value.remote_ingestion_enabled!==false||value.cleanup_enabled!==false||!parseHealth(value.pipeline)||(value.database_bytes!==null&&!count(value.database_bytes))||!count(value.database_budget_bytes)||value.database_budget_bytes===0||!oneOf(value.storage_state,STORAGE_STATES)||!count(value.observation_retention_days))return null;
  const budget=value.laboratory_database_budget_bytes,state=value.laboratory_storage_state;
  if(![value.pending_receipts,value.needs_review_receipts].every(v=>v===undefined||v===null||count(v))||(value.migration_version!==undefined&&value.migration_version!==null&&(typeof value.migration_version!=="string"||!/^[a-zA-Z0-9_]{1,32}$/.test(value.migration_version)))||(value.worker_readiness!==undefined&&value.worker_readiness!=="not_measured")||(value.backup_verification!==undefined&&value.backup_verification!=="not_measured"))return null;
  if(budget!==undefined&&(budget!==null&&(!count(budget)||budget===0)))return null;
  if(state!==undefined&&state!==null&&!oneOf(state,STORAGE_STATES))return null;
  if((budget===undefined)!==(state===undefined)||(budget===null)!==(state===null))return null;
  return value as unknown as OperationsHealth;
}
export interface RetentionPreview {evaluated_at:string;cutoff:string;dry_run:true;destructive_cleanup_enabled:false;limit:50;truncated:boolean;candidates:{id:string;persisted_at:string;eligible_for_deletion:false;reason:string}[]}
export function parseRetentionPreview(value:unknown):RetentionPreview|null {
  if(!isRec(value)||!date(value.evaluated_at)||!date(value.cutoff)||value.dry_run!==true||value.destructive_cleanup_enabled!==false||value.limit!==50||typeof value.truncated!=="boolean"||!Array.isArray(value.candidates)||value.candidates.length>50||!value.candidates.every(c=>isRec(c)&&isUuid(c.id)&&date(c.persisted_at)&&c.eligible_for_deletion===false&&oneOf(c.reason,["evidence_dependency","manual_review_required"])))return null;
  return value as unknown as RetentionPreview;
}
export const getSensorOperations=(request:RequestFn,id:string,signal?:AbortSignal)=>request(`/api/v1/sensors/${encodeURIComponent(id)}/operations`,{parse:parseSensorOperations,...signal?{signal}:{}});
export const getOperationsHealth=(request:RequestFn,signal:AbortSignal)=>request("/api/v1/admin/operations",{parse:parseOperationsHealth,signal});
export const previewRetention=(request:RequestFn)=>request("/api/v1/admin/operations/retention/preview",{method:"POST",parse:parseRetentionPreview});
export type TrustAction="prepare"|"approve"|"revoke";
export const mutateTrust=(request:RequestFn,id:string,action:TrustAction,fingerprint:string,enrollmentId:string|undefined)=>{
  const root=`/api/v1/admin/sensors/${encodeURIComponent(id)}`;
  if(action==="prepare")return request(root+"/enrollments",{method:"POST",body:{certificate_sha256:fingerprint},parse:v=>isRec(v)&&isUuid(v.enrollment_id)?v:null});
  return request(root+(action==="approve"?"/enrollments/approve":"/credentials/revoke"),{method:"POST",...action==="approve"?{body:{enrollment_id:enrollmentId}}:{},parse:()=>true});
};
