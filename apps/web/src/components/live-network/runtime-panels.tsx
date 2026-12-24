"use client";

import { useCallback, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { useApi } from "@/components/command-center/use-api";
import { staleSample, type LiveSnapshot } from "@/lib/live-network";
import { Fold } from "@/components/ui/fold";
import { DETECTOR_NAMES } from "./attack-lab";
import { sourceNames } from "@/i18n/source-names";
import { counterKeys, fields, parseMeasurement, parseResearch } from "@/lib/runtime";

function Facts({ rows }: { rows: [string, string | number][] }) {
  return <dl className="cc-runtime-grid">{rows.map(([label,value]) =>
    <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>;
}

const states: Record<string,string> = {
  idle: "Boşta", starting: "Başlatılıyor", running: "Çalışıyor", stopping: "Durduruluyor", stopped: "Sonlandı",
  failed: "Başarısız", unknown: "Bilinmiyor", unavailable: "Okunamadı", healthy: "Sağlıklı", partial: "Kısmi",
  degraded: "Bozulma var", stale: "Veri bayat",
};
const statesEn: Record<string,string> = {
  idle: "Idle", starting: "Starting", running: "Running", stopping: "Stopping", stopped: "Ended",
  failed: "Failed", unknown: "Unknown", unavailable: "Could not be read", healthy: "Healthy", partial: "Partial",
  degraded: "Degraded", stale: "Out of date",
};
export function runtimeLabel(value: string, locale: string) {
  return (locale === "tr" ? states : statesEn)[value] ?? (locale === "tr" ? states : statesEn).unknown!;
}
export function QualityPanel({snap,locale}: {snap: LiveSnapshot; locale: string}) {
  const tr = locale === "tr";
  const q = snap.runtime;
  const s = q?.sample;
  const label = (v: string) => runtimeLabel(v, locale);
  const unknown = tr ? "Bilinmiyor" : "Unknown";
  const time = (v?: string | null) => v ? new Date(v).toLocaleString(locale) : "—";
  const names = tr ? ["Çekirdek paket kaybı","Arayüz paket kaybı","Özellik kapasitesi aşımı","Tablodan çıkarılan akış","IDS kapasite olayı","IDS hatası","Ayrıştırma hatası"]
    : ["Kernel packet drops","Interface packet drops","Feature capacity drops","Evicted flows","IDS capacity events","IDS errors","Parse errors"];
  const ongoing = snap.mode !== "idle";
  const stale = staleSample(snap);
  const counts = snap.traffic.accounting, way = snap.traffic.direction;
  // Only when both counters were really read; a missing one never counts as zero.
  const drops = [s?.counters.kernelDropped, s?.counters.interfaceDropped];
  const physicalLoss = drops.every(v => typeof v === "number") ? drops[0]! + drops[1]! : null;
  const uncertain = stale || q?.coverageUncertain || !!s?.resets?.length || (s?.intervalSeconds ?? 0) > 5;
  return <section className="lns-panel space-y-3" id="quality" data-testid="runtime-health">
    <h2 className="lns-h2">{tr ? "Sensör sağlığı" : "Sensor health"}</h2>
    <Facts rows={[
      [tr ? "Windows yakalama" : "Windows capture", label(snap.session.state)],
      [tr ? "Kaynak" : "Source", !snap.session.captureSource ? unknown :
        sourceNames[tr ? "tr" : "en"][snap.session.captureSource]],
      [tr ? "Veri durumu" : "Data health", q ? label(stale && ongoing ? "stale" : q.health) : unknown],
      [tr ? "Paket kaybı" : "Packet loss", physicalLoss === null ? (tr ? "Ölçülmüyor" : "Not measured") : physicalLoss.toLocaleString(locale)],
      [tr ? "İşlenen IP paketi" : "IP packets processed", counts?.packetsProcessed?.toLocaleString(locale) ?? unknown],
      [tr ? "Son veri" : "Last data", time(s?.lastDataAt)],
    ]}/>
    {ongoing && q?.health === "unavailable" && !stale && <p className="text-sm" role="status" data-testid="reading-failed">{tr
      ? "Yakalama sürüyor; yalnız son sağlık okuması alınamadı. Okuma her saniye yeniden denenir."
      : "The capture is still running; only the last health reading failed. It is tried again every second."}</p>}
    <details data-testid="runtime-health-details"><summary className="lns-more">{tr ? "Teknik ayrıntılar" : "Technical details"}</summary>
    <Facts rows={[
      ["Npcap", snap.authorization.npcap === "PASS" ? (tr ? "Hazır" : "Ready") : snap.authorization.npcap ?? unknown],
      [tr ? "Başlatma rolü" : "Start permission", snap.authorization.canStart ? (tr ? "Yetkili" : "Granted") : (tr ? "Yetkisiz" : "Denied")],
      [tr ? "Fiziksel izleme ayarı" : "Physical monitoring setting", snap.authorization.physicalLive === "BLOCKED" ? (tr ? "Kapalı" : "Off") : snap.authorization.physicalLive],
      [tr ? "Başarısız sağlık okuması" : "Failed health readings", q?.providerFailures ?? unknown],
      [tr ? "Ölçüm sürekliliği" : "Continuity", uncertain ? (tr ? "Belirsiz" : "Uncertain") : s?.intervalSeconds != null ? (tr ? "Kesinti gözlenmedi" : "No gap observed") : unknown],
      [tr ? "Sıfırlanan sayaçlar" : "Reset counters", s?.resets?.length ?? unknown],
      [tr ? "Okunan kayıt" : "Records read", counts?.recordsObserved ?? unknown],
      [tr ? "Giden / gelen paket" : "Packets sent / received", way ? `${way.outbound.packets.toLocaleString(locale)} / ${way.inbound.packets.toLocaleString(locale)}` : unknown],
      [tr ? "Telemetri örnek kaybı" : "Telemetry samples lost", counts?.telemetrySamplesLost ?? unknown],
      [tr ? "Dedektör doğruluğu" : "Detector accuracy", tr ? "Değerlendirilmedi" : "Not assessed"],
      [tr ? "Örnek zamanı" : "Sampled", time(s?.measuredAt)],
      [tr ? "Veri yaşı" : "Data age", s?.dataAgeSeconds != null ? s.dataAgeSeconds.toFixed(1) + " s" : "—"],
      ...counterKeys.map((key,i): [string,string|number] => [names[i]!, s?.counters[key] ??
        (i < 2 && counts?.physicalDropCounters === "unsupported" ? (tr ? "Desteklenmiyor" : "Unsupported") : (tr ? "Ölçülmedi" : "Unmeasured"))]),
    ]}/>
    <p className="lns-muted mt-3 text-sm">{tr ? "Sağlıklı bir örnek, tüm ağın görüldüğünü veya paket kaybı olmadığını göstermez."
      : "A healthy sample does not show that the whole network was seen or that no packet was lost."}</p></details>
    {!ongoing && s && <p className="lns-muted text-sm">{tr ? "Son oturumun kaydı." : "Record of the last session."}</p>}
  </section>;
}

const detectors = ["portscan_behavior","auth_abuse_rate","beacon_periodicity","dns_anomaly","outbound_volume","single_source_flood","udp_icmp_flood","distributed_flood","ddos_relative_window"];
export function Measurements({locale}: {locale:string}) {
  const tr = locale === "tr";
  const {request} = useSession();
  const [detector,setDetector] = useState(detectors[0]!);
  const result = useApi(useCallback((signal: AbortSignal) => request(`/api/v1/windows/measurement/v3?detector=${detector}`,
    {parse: v => parseMeasurement(v, detector), signal}), [request,detector]),0);
  const names = tr ? ["Aday","İşaretli pencere","Epizot","Oluşan alarm","Birleştirilen sinyal","Değerlendirilmeyen pencere","Güvenilir gözlem (s)","Nominal süre (s)","Dışlanan nominal süre (s)"]
    : ["Candidates","Flagged windows","Episodes","Alerts created","Merged signals","Unassessed windows","Reliable observation (s)","Nominal duration (s)","Excluded nominal duration (s)"];
  return <section className="lns-panel" data-testid="false-alert-measurement">
    <Fold title={<h2 className="lns-h2">{tr ? "Son yanlış alarm ölçümü" : "Latest false-alert measurement"}</h2>} aside={result.status === "absent" ? (tr ? "Kayıt yok" : "No report") : undefined}>
    <select className="rounded-md border border-line-strong bg-surface p-2" aria-label={tr ? "Dedektör" : "Detector"} value={detector} onChange={e=>setDetector(e.target.value)}>
      {detectors.map(d=><option key={d} value={d}>{DETECTOR_NAMES[tr ? "tr" : "en"][d] ?? d}</option>)}</select>
    {result.status === "ready" ? <>
      <Facts rows={fields.map((k,i)=>[names[i]!,result.data[k] ?? "—"])}/>
      <p>{result.data.coverageUncertain && (tr ? "Kapsam belirsiz. " : "Coverage uncertain. ")}
        {tr ? "Olağan trafik varsayımı. Bağımsız etiket ve doğrulanmış yanlış alarm oranı yok." : "Assumed benign. No independent labels or confirmed false alert rate."}</p>
    </> : <p className="lns-muted">{result.status === "loading" ? "…" : result.status === "absent"
      ? (tr ? "Kayıt yok" : "No report") : (tr ? "Ölçüm alınamadı" : "Measurement unavailable")}</p>}
    </Fold>
  </section>;
}

/** The research models side by side. A research figure always stands next to what it was measured on. */
export function ResearchPanel({locale}: {locale:string}) {
  const tr = locale === "tr";
  const {request} = useSession();
  const result = useApi(useCallback((signal: AbortSignal) => request("/api/v1/windows/research/v1",{parse:parseResearch,signal}),[request]),0);
  const models = result.status === "ready" ? result.data : [];
  type Model = (typeof models)[number];
  const rows: [string, (m: Model) => string][] = [
    [tr ? "Araştırma" : "Research", m => m.researchStatus === "experimental" ? (tr ? "Deneysel" : "Experimental") : (tr ? "Kullanılamıyor" : "Unavailable")],
    [tr ? "Dosya bütünlüğü" : "File integrity", m => m.artifactVerified === null ? "—" : m.artifactVerified ? (tr ? "Doğrulandı" : "Verified") : (tr ? "Doğrulanmadı" : "Unverified")],
    [tr ? "Özellik eşliği" : "Feature parity", m => m.featureParity === "live_feature_schema_mismatch" ? (tr ? "Şema uyumsuz" : "Schema mismatch") : m.featureParity ?? "—"],
    [tr ? "Ayrılmış test PR-AUC" : "Held-out test PR-AUC", m => m.testPrAuc?.toLocaleString(locale, {minimumFractionDigits: 4, maximumFractionDigits: 4}) ?? "—"],
    [tr ? "Veri kabulü" : "Dataset gates", m => m.datasetGatesPassed === null ? "—" : (tr ? "Geçmedi" : "Failed")],
    [tr ? "Canlı kullanım" : "Live use", () => tr ? "Engelli" : "Blocked"],
  ];
  return <section className="lns-panel space-y-3" data-testid="runtime-models">
    <div className="lns-panel-head"><h2 className="lns-h2">{tr ? "Araştırma modelleri" : "Research models"}</h2>
      <span className="lns-muted text-sm">LLM {tr ? "etkin değil" : "unavailable"}</span></div>
    {result.status === "ready" ? models.length > 0 && <>
      <div className="lns-table-wrap" tabIndex={0} role="region" aria-label={tr ? "Araştırma modelleri" : "Research models"}><table className="lns-table cc-compare">
        <thead><tr><th scope="col">{tr ? "Özellik" : "Property"}</th>{models.map(m => <th key={m.id} scope="col" className="mono">{m.id}</th>)}</tr></thead>
        <tbody>{rows.map(([label, value]) => <tr key={label}><th scope="row">{label}</th>{models.map(m => <td key={m.id}>{value(m)}</td>)}</tr>)}</tbody></table></div>
      <p className="lns-muted text-sm">{tr ? "PR-AUC, aynı veri kaynağından ayrılmış testte ölçüldü. Gerçek ağdaki doğruluğu göstermez."
        : "PR-AUC was measured on a test split of the same data source. It does not show accuracy on a real network."}</p>
    </> : <p>{result.status === "loading" ? "…" : tr ? "Model bilgisi alınamadı" : "Model status unavailable"}</p>}
  </section>;
}
