import {describe,it,expect} from "vitest";
import {parseSensorOperations,parseOperationsHealth,parseRetentionPreview} from "./sensor-operations";

const id="01234567-89ab-4cde-8123-456789abcdef";
const time="2026-11-17T12:00:00Z";
const sensor={sensor_id:id,trust_state:"approved",connection_state:"not_measured",last_authenticated_heartbeat_at:null,remote_ingestion_enabled:false,synthetic_observations:12,offline_pcap_observations:0,unverified_observations:0,enrollment:{id,expires_at:time,approved_at:time,consumed_at:null,revoked_at:null,certificate_sha256:"a".repeat(64)},credential:null,audit:[]};
describe("sensor operations boundary",()=>{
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
  it("preserves unavailable measurements",()=>expect(parseOperationsHealth(health)?.database_bytes).toBeNull());
  it("refuses enabled cleanup",()=>expect(parseOperationsHealth({...health,cleanup_enabled:true})).toBeNull());
  it("refuses a negative budget",()=>expect(parseOperationsHealth({...health,database_budget_bytes:-1})).toBeNull());
  const preview={evaluated_at:time,cutoff:time,dry_run:true,destructive_cleanup_enabled:false,limit:50,truncated:false,candidates:[{id,persisted_at:time,eligible_for_deletion:false,reason:"evidence_dependency"}]};
  it("keeps retention a non-destructive preview",()=>expect(parseRetentionPreview(preview)?.candidates[0]?.eligible_for_deletion).toBe(false));
  it("refuses deletion eligibility",()=>expect(parseRetentionPreview({...preview,candidates:[{...preview.candidates[0],eligible_for_deletion:true}]})).toBeNull());
  it("refuses unbounded previews",()=>expect(parseRetentionPreview({...preview,candidates:Array(51).fill(preview.candidates[0])})).toBeNull());
});
