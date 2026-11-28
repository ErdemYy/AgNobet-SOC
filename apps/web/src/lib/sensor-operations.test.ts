import {describe,it,expect} from "vitest";
import {parseSensorOperations,parseOperationsHealth,parseRetentionPreview} from "./sensor-operations";

const id="01234567-89ab-4cde-8123-456789abcdef";
const time="2026-11-17T12:00:00Z";
const sensor={sensor_id:id,trust_state:"approved",connection_state:"not_measured",last_authenticated_heartbeat_at:null,remote_ingestion_enabled:false,synthetic_observations:12,offline_pcap_observations:0,unverified_observations:0,enrollment:{id,expires_at:time,approved_at:time,consumed_at:null,revoked_at:null,certificate_sha256:"a".repeat(64)},credential:null,audit:[]};
describe("sensor operations boundary",()=>{
  it("keeps certificate expiry independent of a recent heartbeat",()=>{
    const credential={id,expires_at:time,revoked_at:null,authenticated_at:time,certificate_expires_at:time};
    const input={...sensor,trust_state:"enrolled",connection_state:"verified_recent",last_authenticated_heartbeat_at:time,credential,certificate:{state:"expired",expires_at:time,remaining_seconds:0,warning_seconds:86400}};
    expect(parseSensorOperations(input)?.certificate?.state).toBe("expired");
    expect(parseSensorOperations({...input,certificate:{...input.certificate,state:"online"}})).toBeNull();
    expect(parseSensorOperations({...input,credential:{...credential,authenticated_at:null}})).toBeNull();
    expect(parseSensorOperations({...input,certificate:{...input.certificate,remaining_seconds:Infinity}})).toBeNull();
  });
  it("preserves unknown certificate metadata without a fabricated expiry",()=>{
    const input={...sensor,certificate:{state:"unknown",expires_at:null,remaining_seconds:null,warning_seconds:86400}};
    expect(parseSensorOperations(input)?.certificate?.remaining_seconds).toBeNull();
    expect(parseSensorOperations({...input,certificate:{...input.certificate,remaining_seconds:0}})).toBeNull();
  });
  const verified={...sensor,trust_state:"enrolled",connection_state:"verified_recent",last_authenticated_heartbeat_at:time,credential:{id,expires_at:time,revoked_at:null,authenticated_at:time,certificate_expires_at:time},accepted_batches:2,rejected_batches:1,pending_batches:1,dead_letter_batches:0,last_batch_accepted_at:time,last_batch_rejected_at:time,oldest_pending_at:time};
  it("requires certificate-bound evidence for a recent heartbeat",()=>{
    expect(parseSensorOperations(verified)?.connection_state).toBe("verified_recent");
    expect(parseSensorOperations({...verified,credential:null})).toBeNull();
    expect(parseSensorOperations({...verified,credential:{...verified.credential,authenticated_at:null}})).toBeNull();
    expect(parseSensorOperations({...verified,credential:{...verified.credential,revoked_at:time}})).toBeNull();
  });
  it("preserves stale and revoked connection evidence without calling it online",()=>{
    expect(parseSensorOperations({...verified,connection_state:"stale"})?.last_authenticated_heartbeat_at).toBe(time);
    expect(parseSensorOperations({...verified,connection_state:"credential_unavailable",credential:{...verified.credential,revoked_at:time}})).not.toBeNull();
  });
  for(const [field,value] of [["accepted_batches",-1],["pending_batches",1.5],["last_batch_accepted_at","invalid"],["oldest_pending_at",42],["dead_letter_batches",Infinity]] as const){
    it(`rejects invalid measured ${field}`,()=>expect(parseSensorOperations({...verified,[field]:value})).toBeNull());
  }
  it("keeps approval separate from connection evidence",()=>{
    expect(parseSensorOperations(sensor)?.connection_state).toBe("not_measured");
    expect(parseSensorOperations(sensor)?.last_authenticated_heartbeat_at).toBeNull();
  });
  for(const [key,value] of [["remote_ingestion_enabled",true],["connection_state","online"],["last_authenticated_heartbeat_at",time],["synthetic_observations",-1],["trust_state","active"],["enrollment",{}]] as const){
    it(`refuses forged ${key}`,()=>expect(parseSensorOperations({...sensor,[key]:value})).toBeNull());
  }
  it("accepts analyst metadata without exposing a fingerprint",()=>expect(parseSensorOperations({...sensor,enrollment:{...sensor.enrollment,certificate_sha256:null}})).not.toBeNull());
  it("rejects invalid audit and credential timestamps",()=>{
    expect(parseSensorOperations({...sensor,audit:[{occurred_at:"invalid",action:"sensor.register",outcome:"success"}]})).toBeNull();
    expect(parseSensorOperations({...sensor,credential:{id,expires_at:"invalid",revoked_at:null}})).toBeNull();
  });
});
const health={checked_at:time,remote_ingestion_enabled:false,cleanup_enabled:false,pipeline:{state:"degraded",database:"up",stream:{reachable:false,length:null,lag:null,pending:null,consumers:null,dead_letter_length:null},total_events:0,last_persisted_at:null,mode:"offline_pcap"},database_bytes:null,database_budget_bytes:10737418240,storage_state:"unknown",observation_retention_days:90};
describe("governance boundary",()=>{
  it("keeps the laboratory cap separate from the general storage budget",()=>{
    const parsed=parseOperationsHealth({...health,laboratory_database_budget_bytes:268435456,laboratory_storage_state:"near_budget"});
    expect(parsed?.laboratory_database_budget_bytes).toBe(268435456);
    expect(parsed?.database_budget_bytes).toBe(10737418240);
    expect(parseOperationsHealth({...health,laboratory_database_budget_bytes:null,laboratory_storage_state:null})).not.toBeNull();
  });
  it("refuses unpaired or invalid laboratory policy metadata",()=>{
    expect(parseOperationsHealth({...health,laboratory_database_budget_bytes:0,laboratory_storage_state:"unknown"})).toBeNull();
    expect(parseOperationsHealth({...health,laboratory_database_budget_bytes:268435456})).toBeNull();
    expect(parseOperationsHealth({...health,laboratory_database_budget_bytes:268435456,laboratory_storage_state:"connected"})).toBeNull();
  });
  it("preserves unavailable measurements",()=>expect(parseOperationsHealth(health)?.database_bytes).toBeNull());
  it("refuses enabled cleanup",()=>expect(parseOperationsHealth({...health,cleanup_enabled:true})).toBeNull());
  it("refuses a negative budget",()=>expect(parseOperationsHealth({...health,database_budget_bytes:-1})).toBeNull());
  const preview={evaluated_at:time,cutoff:time,dry_run:true,destructive_cleanup_enabled:false,limit:50,truncated:false,candidates:[{id,persisted_at:time,eligible_for_deletion:false,reason:"evidence_dependency"}]};
  it("keeps retention a non-destructive preview",()=>expect(parseRetentionPreview(preview)?.candidates[0]?.eligible_for_deletion).toBe(false));
  it("refuses deletion eligibility",()=>expect(parseRetentionPreview({...preview,candidates:[{...preview.candidates[0],eligible_for_deletion:true}]})).toBeNull());
  it("refuses unbounded previews",()=>expect(parseRetentionPreview({...preview,candidates:Array(51).fill(preview.candidates[0])})).toBeNull());
});
