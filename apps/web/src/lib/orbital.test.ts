import { describe,it,expect } from "vitest";
import {buildGraph,parseEvidencePage,query,readOrbitalFilters,validOrbitalRange,writeOrbitalFilters,EMPTY_FILTERS,MAX_HOSTS,MAX_EDGES,type EvidencePage,type Observation} from "./orbital";

const uuid=(n:number)=>`00000000-0000-4000-8000-${n.toString(16).padStart(12,"0")}`;
const observation=(n:number,run=uuid(9000)):Observation=>({id:uuid(n),run_id:run,sensor_id:uuid(9001),origin:"lab_simulation",is_synthetic:true,observed_at:"2026-01-01T00:00:00Z",src_ip:"10.0.0.1",dst_ip:`10.1.${Math.floor(n/250)}.${n%250+1}`,src_class:"laboratory",dst_class:"laboratory",src_port:40000,dst_port:443,transport:"tcp",protocol:"tls",engine:"zeek",kind:"flow",log_file:"conn.log",line_number:n,record_sha256:"a".repeat(64)});
const page=(observations:Observation[]):EvidencePage=>({observations,signals:[],incidents:[],matches:[],flow_links:[],next_cursor:null,limit:500,context_limited:false,geography:"unavailable"});
describe("orbital evidence contract",()=>{
  it("rejects unverified geography, synthetic contradictions, dangling context and malformed evidence",()=>{
    const p=page([observation(1)]);expect(parseEvidencePage(p)).toEqual(p);
    expect(parseEvidencePage({...p,geography:"approximate"})).toBeNull();
    expect(parseEvidencePage({...p,observations:[{...observation(1),src_class:"public_unknown"}]})).toBeNull();
    expect(parseEvidencePage({...p,signals:[{id:uuid(4),severity:"high",title_en:"x",title_tr:"x",event_ids:[uuid(9)]}]})).toBeNull();
    expect(parseEvidencePage({...p,observations:[{...observation(1),record_sha256:"fake"}]})).toBeNull();
  });
  it("aggregates only directed observed relationships, preserves ports and capture boundaries",()=>{
    const a=observation(1),b={...a,id:uuid(2)},c={...a,id:uuid(3),run_id:uuid(8000)};
    const graph=buildGraph(page([a,b,c]));expect(graph.edges).toHaveLength(2);expect(graph.nodes).toHaveLength(4);
    expect(graph.edges.map(e=>e.events.length).sort()).toEqual([1,2]);
    expect(graph.edges.every(e=>e.dst_port===443)).toBe(true);
    const reverse={...a,id:uuid(4),src_ip:a.dst_ip,dst_ip:a.src_ip};
    expect(buildGraph(page([a,reverse])).edges).toHaveLength(2);
  });
  it("uses exact event membership for signal context and never assigns attack probability",()=>{
    const p=page([observation(1),observation(2)]);
    p.signals=[{id:uuid(500),severity:"high",title_tr:"x",title_en:"x",event_ids:[uuid(1)]}];
    const g=buildGraph(p);expect(g.edges.find(e=>e.events.includes(uuid(1)))?.severity).toBe("high");
    expect(g.edges.find(e=>e.events.includes(uuid(2)))?.severity).toBe("unknown");
    expect(JSON.stringify(g)).not.toMatch(/latitude|longitude|probability/);
  });
  it("is replay/order deterministic and bounded for 50,000 observations",()=>{
    const p=page(Array.from({length:50000},(_,i)=>observation(i+1)));
    const a=buildGraph(p),b=buildGraph({...p,observations:[...p.observations].reverse()});
    expect(a).toEqual(b);expect(a.nodes.length).toBeLessThanOrEqual(MAX_HOSTS);expect(a.edges.length).toBeLessThanOrEqual(MAX_EDGES);
    expect(a.represented+a.omitted).toBe(50000);expect(a.omitted).toBeGreaterThan(0);
  });
  it("does not accept oversized API pages and encodes UTC filters and cursors",()=>{
    expect(parseEvidencePage(page(Array.from({length:501},(_,i)=>observation(i+1))))).toBeNull();
    const q=new URLSearchParams(query({...EMPTY_FILTERS,since:"2026-01-01T00:00",protocol:"dns"},"a+b="));
    expect(q.get("since")).toBe("2026-01-01T00:00:00Z");expect(q.get("cursor")).toBe("a+b=");
  });
  it("round-trips incident, sensor and UTC bounds without dropping unrelated URL fields",()=>{
    const url=new URL("http://127.0.0.1/orbital?return=1#evidence");
    const initial=readOrbitalFilters({incident:uuid(7),sensor:uuid(8),protocol:"dns",since:"2026-01-01T03:01:42.123+03:00"});
    expect(initial.since).toBe("2026-01-01T00:01:42.123");
    writeOrbitalFilters(url,initial);
    expect(readOrbitalFilters(Object.fromEntries(url.searchParams))).toEqual(initial);
    expect(url.hash).toBe("#evidence");
    expect(url.searchParams.get("return")).toBe("1");
    writeOrbitalFilters(url,EMPTY_FILTERS);
    expect(url.search).toBe("?return=1");
    expect(validOrbitalRange({...initial,until:"2025-12-31T23:58"})).toBe(false);
    expect(validOrbitalRange({...initial,until:"2028-01-01T00:00"})).toBe(false);
    expect(validOrbitalRange({...initial,until:"2026-02-30T00:00"})).toBe(false);
  });
});

describe("live and lab alert samples",()=>{
  const sample=(n:number,origin="lab_live"):Observation=>({...observation(n),origin,is_synthetic:false,src_ip:"IPv4 peer · cefe5d5e",dst_ip:"IPv4 local · da1d3be3",src_class:"masked",dst_class:"masked",engine:"agnobet-live-ids",kind:"packet_header",log_file:"virtual-lab-ring-buffer",dst_port:20000+n});
  it("accepts masked alert samples only from live, lab and replay alerts",()=>{
    for(const origin of ["lab_live","live","offline_replay"]) expect(parseEvidencePage(page([sample(1,origin)]))).not.toBeNull();
    expect(parseEvidencePage(page([{...sample(1),origin:"lab_simulation",is_synthetic:true}]))).toBeNull();
    expect(parseEvidencePage(page([{...sample(1),origin:"derived"}]))).toBeNull();
    expect(parseEvidencePage(page([{...sample(1),src_class:"private"}]))).toBeNull();
    expect(parseEvidencePage(page([{...sample(1),engine:"zeek"}]))).toBeNull();
    expect(parseEvidencePage(page([{...observation(1),src_class:"masked"}]))).toBeNull();
  });
  it("draws one masked node pair per session and keeps the lab origin",()=>{
    const graph=buildGraph(page([sample(1),sample(2),sample(3)]));
    expect(graph.nodes.map(n=>n.ip).sort()).toEqual(["IPv4 local · da1d3be3","IPv4 peer · cefe5d5e"]);
    expect(graph.nodes.every(n=>n.origin==="lab_live"&&n.classification==="masked")).toBe(true);
    expect(graph.edges).toHaveLength(3);
  });
});
