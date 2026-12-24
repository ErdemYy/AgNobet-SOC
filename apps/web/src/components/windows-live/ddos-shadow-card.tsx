import { Notice } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { ddosShadowLabels } from "@/i18n/ddos-shadow";
import { codeText } from "@/lib/code-text";
import type { CapacityTelemetry, DdosShadow, TargetWindow } from "@/lib/ddos-shadow";
import { CapabilityBadge } from "./capability-badge";
import { EvidenceReferences } from "./evidence-references";

function formatNumber(value: number | null, locale: Locale, digits = 0) {
  return value === null ? "—" : value.toLocaleString(locale, { maximumFractionDigits: digits });
}

export function DdosShadowCard({ data, locale, capacity }: {
  data: DdosShadow | null; locale: Locale; capacity?: CapacityTelemetry | null;
}) {
  const tr = locale === "tr";
  const t = ddosShadowLabels[locale];
  if (!data) return <section className="soc-panel card-surface" data-testid="ddos-shadow-empty">
    <div className="soc-panel-heading"><h2>DDoS Shadow Mode</h2></div>
    <Notice>{tr ? "API bu işlem için Shadow Mode özeti döndürmedi." : "The API returned no Shadow Mode summary for this operation."}</Notice>
  </section>;

  const n = (value: number | null, digits?: number) => formatNumber(value, locale, digits);
  const insufficient = data.evaluationState === "warming_up" || data.status === "INSUFFICIENT_BASELINE";
  const candidate = data.status === "SHADOW_CANDIDATE_OBSERVED";
  const explanation = insufficient
    ? t.insufficient(data.minWarmupWindows)
    : candidate
      ? tr ? "Araştırma gölge adayı. Canlı alarm üretimi kapalı." : "Research shadow candidate. Live alerting is disabled."
      : data.evaluationState === "ready_awaiting_evaluation" || data.evaluatedWindows === 0
        ? t.pendingScore
        : data.evaluatedWindows === null ? t.unknownWindowCount : t.noCandidate;
  const metrics = [
    [tr ? "En yüksek araştırma skoru" : "Peak research score", n(data.maxScore, 4)],
    [tr ? "Sabit eşik" : "Fixed threshold", n(data.threshold, 4)],
    [tr ? "Değerlendirilen 5 sn hedef pencereleri" : "Evaluated 5-second target windows", n(data.evaluatedWindows)],
    [tr ? "Çekimser pencere" : "Abstained windows", n(data.abstainedWindows)],
    [tr ? "Eşik üstü aday" : "Above-threshold candidates", n(data.candidates)],
    [tr ? "Atlanan tekrar" : "Duplicates skipped", n(data.duplicates)],
  ];
  const capacityMetrics: [string, number][] = capacity ? [
    [tr ? "Akış sınırı" : "Flow limit", capacity.maxFlows],
    [tr ? "Tablodan çıkarılan akış" : "Flow table evictions", capacity.flowTableEvicted],
    [tr ? "Kapasite nedeniyle bırakılan akış" : "Feature capacity drops", capacity.featureCapacityDrops],
  ] : [];
  return <section className="soc-panel card-surface min-w-0 space-y-4" data-testid="ddos-shadow" data-source={data.source}>
    <div className="soc-panel-heading flex-wrap">
      <h2>DDoS Shadow Mode</h2>
      <div className="flex flex-wrap gap-2 font-mono text-xs">
        <span className="rounded border border-line px-2 py-1">{tr ? "ARAŞTIRMA" : "RESEARCH"}</span>
        {data.source === "live"
          ? <span className="rounded border border-primary/40 bg-primary/10 px-2 py-1 text-primary">{tr ? "Canlı ağ" : "Live network"}</span>
          : data.source === "lab_live"
            ? <span className="rounded border border-line-strong bg-surface px-2 py-1" data-testid="ddos-shadow-lab">{tr ? "İzole laboratuvar" : "Isolated lab"}</span>
            : <span className="rounded border border-line-strong bg-surface px-2 py-1">{tr ? "Çevrimdışı kayıt" : "Offline recording"}</span>}
      </div>
    </div>
    <CapabilityBadge value={data.capability} locale={locale} />
    <div role="status" aria-atomic="true" data-testid={data.source === "live" ? "live-observation-status" : undefined}>
      <Notice live={false} tone={candidate ? "warning" : "info"} testId="ddos-shadow-status" code={data.status}>
        <strong className="block">{codeText(t.states, data.status, t.unknown)}</strong>
        {data.evaluationState && <span className="block text-xs text-muted" data-code={data.evaluationState}>{codeText(t.states, data.evaluationState, t.unknown)}</span>}
        {explanation}
      </Notice>
    </div>
    <p className="text-sm text-muted">
      {tr ? "Üretilen alarm" : "Alerts generated"} <strong className="text-fg">{n(data.alertsGenerated)}</strong>
      {" · "}{tr ? "Üretilen olay (incident)" : "Incidents generated"} <strong className="text-fg">{n(data.incidentsGenerated)}</strong>
    </p>
    <dl className="grid grid-cols-2 gap-2 lg:grid-cols-3">
      {metrics.map(([label, value]) => <div key={label} className="rounded-md border border-line px-3 py-2">
        <dt className="text-xs text-muted">{label}</dt><dd className="mt-1 font-mono">{value}</dd>
      </div>)}
    </dl>
    <div className="space-y-2 text-sm">
      <h3 className="font-medium">{tr ? "Hedef baseline durumu" : "Target baseline readiness"}</h3>
      {data.baselines.length
        ? <ul className="space-y-2">{data.baselines.map(baseline => <li key={baseline.target} className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <span className="break-all font-mono">{baseline.target}</span>
          <span>{baseline.ready ? (tr ? "Hazır" : "Ready") : (tr ? "Isınıyor" : "Warming up")}</span>
          <span className="text-muted">{n(baseline.count)} / {n(data.minWarmupWindows)}</span>
          {baseline.frozen && <span className="text-muted">{tr ? "Sabitlendi" : "Frozen"}</span>}
          {baseline.reliability && <span className="text-xs text-muted" data-code={baseline.reliability}>{codeText(t.reliability, baseline.reliability, t.unknown)}</span>}
        </li>)}</ul>
        : <p className="text-muted">{tr ? "İlk hedef penceresi bekleniyor." : "Waiting for the first target window."}</p>}
      {data.baselines.some(baseline => baseline.ready) && <p className="text-muted">{t.ready}</p>}
      <p className="text-muted">{tr ? "Toplam ısınma penceresi" : "Total warmup windows"} · {n(data.warmupWindows)}</p>
    </div>
    {capacity && <div className="space-y-2 border-t border-line pt-3 text-sm" data-testid="ddos-shadow-capacity">
      <h3 className="font-medium">{tr ? "Gözlem kapasitesi" : "Observation capacity"}</h3>
      <dl className="flex flex-wrap gap-x-5 gap-y-2">
        {capacityMetrics.map(([label, value]) => <div key={label}><dt className="text-xs text-muted">{label}</dt><dd className="font-mono">{n(value)}</dd></div>)}
      </dl>
      <p className="text-muted">{tr ? "Gözlem politikası" : "Observation policy"} · <span data-code={capacity.observationPolicy}>{codeText(t.policy, capacity.observationPolicy, t.unknown)}</span></p>
      {capacity.observationPolicy === "strict_complete_flows_only" && <p className="text-muted">{t.completeFlows}</p>}
      {capacity.natSourceCountUncertain && <p className="text-muted">{t.natUncertain}</p>}
    </div>}
    <p className="wrap-anywhere text-xs text-muted" data-testid="ddos-shadow-model" data-validation={data.validation ?? undefined} data-calibration={data.calibrationStatus ?? undefined}>
      {[data.detectorName, data.modelVersion && `${tr ? "Model sürümü" : "Model version"} ${data.modelVersion}`,
        data.validation && codeText(t.validation, data.validation, t.unknown), data.calibrationStatus && codeText(t.validation, data.calibrationStatus, t.unknown)].filter(Boolean).join(" · ")}
    </p>
    {data.validation === "research_shadow_only" && <p className="text-sm text-muted">{t.researchOnly}</p>}
    {data.transitions.length > 0 && <details className="space-y-3 border-t border-line pt-3 text-sm" data-testid="shadow-transitions">
      <summary className="cursor-pointer">{t.transitions} · {n(data.transitions.length)}</summary>
      <ol className="grid gap-2 sm:grid-cols-2">
        {data.transitions.map(row => <li key={row.milestone} className="min-w-0 space-y-1 rounded-md border border-line p-3" data-milestone={row.milestone}>
          <p className="font-medium">{t.milestones[row.milestone]}</p>
          <p className="wrap-anywhere text-xs text-muted"><time dateTime={row.timestamp}>{row.timestamp}</time> · {row.target}</p>
          {row.baselineCount !== null && <p className="text-xs">{n(row.baselineCount)} / {n(data.minWarmupWindows)} · {row.ready ? (tr ? "Hazır" : "Ready") : (tr ? "Isınıyor" : "Warming up")}</p>}
          <p className="text-xs">{tr ? "Araştırma skoru / eşik" : "Research score / threshold"} · {n(row.score, 4)} / {n(row.threshold, 4)}</p>
          {row.abstentionReason && <p className="text-xs text-muted" data-code={row.abstentionReason}>{codeText(t.states, row.abstentionReason, t.unknown)}</p>}
          {row.candidate && <p className="text-xs text-warning">{t.candidate}</p>}
          <EvidenceReferences locale={locale} fields={[
            { label: t.evidenceId, value: row.evidenceId },
            { label: t.windowHash, value: row.windowSha256 },
            { label: t.inputHash, value: row.inputSha256 },
          ]} />
        </li>)}
      </ol>
    </details>}
    <details className="space-y-3 border-t border-line pt-3 text-sm">
      <summary className="cursor-pointer rounded-sm focus-visible:outline focus-visible:outline-primary">
        {tr ? "Son pencere kanıtları" : "Recent window evidence"} · {n(data.observations.length)}
      </summary>
      {data.observations.length ? <ul className="space-y-3">
        {data.observations.map(row => <li key={row.eventId} className="space-y-1 rounded-md border border-line p-3">
          <p className="wrap-anywhere"><time dateTime={row.timestamp}>{row.timestamp}</time> · {row.targets.join(", ") || "—"}</p>
          {row.score !== null && <p>{tr ? "Araştırma skoru" : "Research score"} · {n(row.score, 4)}</p>}
          {row.abstentionReason && <p className="text-xs text-muted" data-code={row.abstentionReason}>{codeText(t.states, row.abstentionReason, t.unknown)}</p>}
          {row.incomplete && <p className="text-xs text-warning">{tr ? "Eksik gözlem" : "Incomplete observation"}</p>}
          <EvidenceReferences locale={locale} fields={[
            { label: t.observationId, value: row.eventId },
            { label: t.evidenceId, value: row.evidenceId === row.eventId ? null : row.evidenceId },
            { label: t.windowHash, value: row.windowSha256 },
            { label: t.inputHash, value: row.inputSha256 },
          ]} />
        </li>)}
      </ul> : <p className="text-muted">{tr ? "Pencere kanıtı henüz yok." : "No window evidence yet."}</p>}
    </details>
    {!capacity?.natSourceCountUncertain && data.observations.some(row => row.natUncertain) &&
      <p className="text-xs text-muted">{t.natUncertain}</p>}
  </section>;
}

export function TargetWindows({ rows, locale, replay = false }: {rows: TargetWindow[]; locale: Locale; replay?: boolean}) {
  const tr = locale === "tr";
  const columns = [
    tr ? "Hedef / UTC" : "Target / UTC", "pkt/s", tr ? "Gelen akışlar" : "Inbound flows",
    tr ? "Görünen kaynaklar" : "Visible sources", tr ? "Protokol paketleri" : "Packets by protocol",
    tr ? "Gözlem kalitesi" : "Observation quality",
  ];
  return <details open={replay || undefined} className="min-w-0 space-y-3 text-sm" data-testid={replay ? "showcase-windows" : "live-target-windows"}>
    <summary className="cursor-pointer">{tr ? "Beş saniyelik hedef trafik gözlemleri" : "Five-second target traffic observations"} · {formatNumber(rows.length, locale)}</summary>
    <p className="text-muted">{tr ? "Saldırı sınıflandırması kapalı." : "Attack classification is disabled."}</p>
    {rows.length ? <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={tr ? "Hedef pencereleri tablosu" : "Target window table"}>
      <table className="w-full text-left text-xs"><thead><tr>
        {columns.map(column => <th key={column} scope="col" className="px-2 py-2">{column}</th>)}
      </tr></thead><tbody>
        {rows.map(row => {
          const timestamp = new Date(row.start_utc * 1000).toISOString();
          return <tr className="border-t border-line" key={`${row.target}-${row.start_utc}`}>
            <th scope="row" className="px-2 py-2 font-mono font-normal">{row.target}<time className="block whitespace-nowrap" dateTime={timestamp}>{timestamp}</time></th>
            <td className="px-2 py-2">{formatNumber(row.packets_per_second, locale, 4)}</td>
            <td className="px-2 py-2">{formatNumber(row.distinct_inbound_tuples, locale)}</td>
            <td className="px-2 py-2">{formatNumber(row.visibly_distinct_sources, locale)}</td>
            <td className="px-2 py-2">{Object.keys(row.protocol_packets ?? {}).length === 0
              ? <span title={tr ? "API bu pencere için protokol dağılımı döndürmedi." : "The API returned no protocol breakdown for this window."}>—</span>
              : Object.entries(row.protocol_packets).map(([protocol, count]) =>
                <span className="block whitespace-nowrap" key={protocol}>{protocol} · {formatNumber(count, locale)}</span>)}</td>
            <td className="px-2 py-2">
              {tr ? "Eksik taşıma başlığı" : "Incomplete transport headers"} · {formatNumber(row.incomplete_transport_headers, locale)}
              {row.flow_limit_hit && <span className="block text-warning">{tr ? "Akış sınırı aşıldı" : "Flow limit reached"}</span>}
              {row.source_limit_hit && <span className="block text-warning">{tr ? "Kaynak sınırı aşıldı" : "Source limit reached"}</span>}
            </td>
          </tr>;
        })}
      </tbody></table>
    </div> : <p className="text-muted">{tr ? "Tamamlanmış hedef penceresi yok." : "No closed target windows."}</p>}
  </details>;
}
