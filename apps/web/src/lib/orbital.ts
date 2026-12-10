import type { RequestFn } from "./api";
import { isRec, str, num, bool, oneOf } from "./validate";
import { isUuid } from "./incidents";
import { SEVERITIES, type Severity } from "./detections";
import { utcInputToIso, utcQueryBound } from "./utc-range";

/** `masked`: a per-session masked endpoint from a live, lab or replay alert sample; never an address or location. */
export type AddressClass = "laboratory" | "private" | "reserved" | "public_unknown" | "masked";
export const ALERT_ORIGINS = ["live", "lab_live", "offline_replay"] as const;
export const isAlertEvidence = (o: Pick<Observation, "origin" | "engine">) => (ALERT_ORIGINS as readonly string[]).includes(o.origin) && o.engine === "agnobet-live-ids";
export interface Observation {
  id: string; run_id: string; sensor_id: string; origin: string; is_synthetic: boolean;
  observed_at: string; src_ip: string; dst_ip: string; src_class: AddressClass; dst_class: AddressClass;
  src_port: number | null; dst_port: number | null; transport: string; protocol: string;
  engine: string; kind: string; log_file: string; line_number: number; record_sha256: string;
}
export interface Signal {id: string; severity: Severity; title_tr: string; title_en: string; event_ids: string[]}
export interface Case {id: string; severity: Severity; risk_score: number; title_tr: string; title_en: string; signal_ids: string[]}
export interface Match {id: string; observation_id: string; indicator_id: string; value: string; field: string; status: string; providers: string[]}
/** One flow (Community ID within one run) recorded by more than one engine; the records stay separate. */
export interface FlowLink {run_id: string; community_id: string; engines: string[]; observation_ids: string[]}
export interface EvidencePage {
  observations: Observation[]; signals: Signal[]; incidents: Case[]; matches: Match[]; flow_links: FlowLink[];
  next_cursor: string | null; limit: number; context_limited: boolean; geography: "unavailable";
}
const strings = (x: unknown): x is string[] => Array.isArray(x) && x.every(v=>typeof v === "string");
const ids = (x: unknown): x is string[] => strings(x) && x.every(isUuid);
const classes = ["laboratory","private","reserved","public_unknown","masked"] as const;
export function parseEvidencePage(v: unknown): EvidencePage | null {
  if (!isRec(v) || v.geography !== "unavailable" || !Array.isArray(v.observations) || v.observations.length > 500 || !Array.isArray(v.signals) || v.signals.length > 256 || !Array.isArray(v.incidents) || v.incidents.length > 512 || !Array.isArray(v.matches) || v.matches.length > 512 || num(v.limit) === null || !Number.isInteger(v.limit) || (v.limit as number)<1 || (v.limit as number)>500 || bool(v.context_limited) === null || (v.next_cursor !== null && str(v.next_cursor) === null)) return null;
  for (const o of v.observations) {
    if (!isRec(o) || ![o.id,o.run_id,o.sensor_id].every(isUuid) || ![o.src_ip,o.dst_ip,o.origin,o.protocol,o.transport,o.engine,o.kind,o.log_file].every(x=>typeof x === "string") || !oneOf(o.src_class,classes) || !oneOf(o.dst_class,classes) || bool(o.is_synthetic) === null || o.is_synthetic !== (o.origin === "lab_simulation") || (o.is_synthetic && (o.src_class !== "laboratory" || o.dst_class !== "laboratory")) || typeof o.observed_at !== "string" || !Number.isFinite(Date.parse(o.observed_at)) || ![o.src_port,o.dst_port].every(p=>p === null || (typeof p === "number" && Number.isInteger(p) && p>=0 && p<=65535)) || typeof o.record_sha256 !== "string" || !/^[a-f0-9]{64}$/.test(o.record_sha256) || !Number.isInteger(o.line_number) || (o.line_number as number)<1) return null;
    // Masked endpoints exist only on live, lab and replay alert samples, and such samples are always masked.
    const masked = o.src_class === "masked" || o.dst_class === "masked";
    const alertSample = isAlertEvidence(o as unknown as Observation);
    if (masked !== alertSample || (alertSample && (o.src_class !== "masked" || o.dst_class !== "masked"))) return null;
  }
  const eventIds=new Set(v.observations.map(o=>o.id));
  if(eventIds.size !== v.observations.length)return null;
  for(const s of v.signals) if(!isRec(s) || !isUuid(s.id) || !oneOf(s.severity,SEVERITIES) || typeof s.title_en !== "string" || typeof s.title_tr !== "string" || !ids(s.event_ids) || !s.event_ids.every(id=>eventIds.has(id))) return null;
  const signalIds=new Set(v.signals.map(s=>s.id));
  for(const i of v.incidents) if(!isRec(i) || !isUuid(i.id) || !oneOf(i.severity,SEVERITIES) || num(i.risk_score) === null || typeof i.title_en !== "string" || typeof i.title_tr !== "string" || !ids(i.signal_ids) || !i.signal_ids.every(id=>signalIds.has(id))) return null;
  for(const m of v.matches) if(!isRec(m) || ![m.id,m.observation_id,m.indicator_id].every(isUuid) || !eventIds.has(m.observation_id) || ![m.value,m.field].every(x=>typeof x === "string") || !oneOf(m.status,["active","withdrawn"]) || !strings(m.providers)) return null;
  const links = v.flow_links === undefined ? [] : v.flow_links;
  if (!Array.isArray(links)) return null;
  for (const l of links) if (!isRec(l) || !isUuid(l.run_id) || typeof l.community_id !== "string" || !strings(l.engines) || l.engines.length < 2 || !ids(l.observation_ids) || !l.observation_ids.every(id=>eventIds.has(id))) return null;
  return {...(v as unknown as EvidencePage), flow_links: links as FlowLink[]};
}
export interface Filters {sensor_id: string; incident_id: string; protocol: string; severity: string; since: string; until: string}
export const EMPTY_FILTERS: Filters = {sensor_id:"",incident_id:"",protocol:"",severity:"",since:"",until:""};
export const ORBITAL_PROTOCOLS = ["tcp","udp","icmp","dns","http","tls","ssh"];
const urlKeys: Record<keyof Filters, string> = {
  incident_id: "incident", sensor_id: "sensor", protocol: "protocol", severity: "severity",
  since: "since", until: "until",
};

export function validOrbitalRange({since, until}: Filters) {
  const start = since ? utcInputToIso(since) : "";
  const end = until ? utcInputToIso(until) : "";
  return start !== null && end !== null &&
    (!start || !end || (start <= end && Date.parse(end) - Date.parse(start) <= 366 * 86400000));
}

export function readOrbitalFilters(params: Record<string, string | string[] | undefined>): Filters {
  const read = (key: keyof Filters) => {
    const value = params[urlKeys[key]];
    return typeof value === "string" ? value : "";
  };
  const utc = (value: string) => {
    const iso = utcQueryBound(value);
    return iso.endsWith("Z") && utcInputToIso(iso.slice(0, -1)) ? iso.slice(0, -1) : "";
  };
  const incident = read("incident_id"), sensor = read("sensor_id");
  const protocol = read("protocol"), severity = read("severity");
  const filters = {
    incident_id: isUuid(incident) ? incident : "",
    sensor_id: isUuid(sensor) ? sensor : "",
    protocol: ORBITAL_PROTOCOLS.includes(protocol) ? protocol : "",
    severity: SEVERITIES.find(value => value === severity) ?? "",
    since: utc(read("since")), until: utc(read("until")),
  };
  return validOrbitalRange(filters) ? filters : {...filters, since:"", until:""};
}

export function writeOrbitalFilters(url: URL, filters: Filters) {
  for (const key of Object.keys(urlKeys) as (keyof Filters)[]) {
    const value = key === "since" || key === "until" ? utcInputToIso(filters[key]) : filters[key];
    if (value) url.searchParams.set(urlKeys[key], value);
    else url.searchParams.delete(urlKeys[key]);
  }
}

export function query(filters: Filters, cursor = "") {
  const params=new URLSearchParams({limit:"500"});
  for(const [key,value] of Object.entries(filters)) if(value) {
    const bound = key === "since" || key === "until" ? utcInputToIso(value) : value;
    if (bound) params.set(key, key === "since" || key === "until" ? bound.replace(/\.000Z$/, "Z") : bound);
  }
  if(cursor) params.set("cursor",cursor);
  return params.toString();
}
export const getObservations=(request: RequestFn, filters: Filters, cursor: string, signal: AbortSignal)=>request(`/api/v1/visualization/observations?${query(filters,cursor)}`,{parse:parseEvidencePage,signal});
export const COLORS: Record<Severity | "unknown",string>={unknown:"#6b829f",info:"#9ba8bd",low:"#7196ff",medium:"#ffc062",high:"#ff9b72",critical:"#ff6b81"};
const rank=(s: Severity | "unknown")=>s === "unknown" ? -1 : SEVERITIES.indexOf(s);
export interface Host {id: string; ip: string; run: string; origin: string; classification: AddressClass; events: string[]; severity: Severity | "unknown"; position: [number,number,number]}
export interface Edge {id: string; source: string; target: string; protocol: string; transport: string; src_port: number|null; dst_port: number|null; events: string[]; severity: Severity | "unknown"}
export interface Graph {nodes: Host[]; edges: Edge[]; omitted: number; represented: number}
export const MAX_HOSTS=96, MAX_EDGES=160;
/** Layout coordinates are deterministic abstract positions. No geographic coordinates exist. */
export function buildGraph(page: EvidencePage): Graph {
  const nodes=new Map<string,Host>(), edges=new Map<string,Edge>(); let omitted=0;
  const risk=new Map<string,Severity>();
  for(const s of page.signals) for(const id of s.event_ids) if(rank(s.severity)>rank(risk.get(id) ?? "unknown")) risk.set(id,s.severity);
  const records=[...page.observations].sort((a,b)=>a.id.localeCompare(b.id));
  for(const o of records) {
    const a=JSON.stringify([o.run_id,o.origin,o.src_ip]), b=JSON.stringify([o.run_id,o.origin,o.dst_ip]);
    const id=JSON.stringify([a,b,o.protocol,o.transport,o.src_port,o.dst_port]);
    const additions=new Set([a,b].filter(k=>!nodes.has(k))).size;
    if(nodes.size+additions>MAX_HOSTS || (!edges.has(id) && edges.size>=MAX_EDGES)) {omitted++;continue;}
    const severity=risk.get(o.id) ?? "unknown";
    for(const [key,ip,classification] of [[a,o.src_ip,o.src_class],[b,o.dst_ip,o.dst_class]] as const) {
      if(!nodes.has(key)) nodes.set(key,{id:key,ip,run:o.run_id,origin:o.origin,classification,events:[],severity:"unknown",position:[0,0,0]});
      const host=nodes.get(key)!;host.events.push(o.id);if(rank(severity)>rank(host.severity)) host.severity=severity;
    }
    if(!edges.has(id)) edges.set(id,{id,source:a,target:b,protocol:o.protocol,transport:o.transport,src_port:o.src_port,dst_port:o.dst_port,events:[],severity:"unknown"});
    const edge=edges.get(id)!;edge.events.push(o.id);if(rank(severity)>rank(edge.severity)) edge.severity=severity;
  }
  const ordered=[...nodes.values()].sort((a,b)=>a.id.localeCompare(b.id));
  ordered.forEach((n,i)=>{const y=1-2*(i+.5)/ordered.length;const r=Math.sqrt(1-y*y);const theta=i*2.399963229728653;n.position=[5*r*Math.cos(theta),3.6*y,5*r*Math.sin(theta)];n.events=[...new Set(n.events)].sort();});
  return {nodes:ordered,edges:[...edges.values()].sort((a,b)=>a.id.localeCompare(b.id)),omitted,represented:records.length-omitted};
}
