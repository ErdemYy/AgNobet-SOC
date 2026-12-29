"use client";

import { formatTimestamp } from "@/lib/telemetry";
import { useEffect, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Button, CONTROL, Chip, Notice } from "@/components/ui/primitives";
import { EndReason } from "@/components/ui/end-reason";
import { Distribution, MetricCard } from "@/components/ui/soc";
import type { Locale } from "@/i18n/config";
import { windowsLiveLabels, windowsState, windowsStates } from "@/i18n/windows-live";
import { apiFailureCode, ignoreBody } from "@/lib/api";
import { plainError } from "@/lib/error-messages";
import { readDdosShadow, type CapacityTelemetry, type TargetWindow } from "@/lib/ddos-shadow";
import { calmer } from "@/lib/resource-state";
import { isRec } from "@/lib/validate";
import { DdosShadowCard, TargetWindows } from "./ddos-shadow-card";

const PATH = "/api/v1/windows/live";
const SCOPE = {
  live: ["Gerçek ağ · yetkili izleme", "Live network · authorised monitoring"],
  lab_live: ["Güvenli deneme · gerçek ağ değildir", "Safe test · not a real network"],
} as const;
type Packet = {
  id: number; time: string; source: string; destination: string; protocol: string;
  sourcePort: number | null; destinationPort: number | null; wireBytes: number;
  flow?: {origin: [string, number]; responder: [string, number]; durationSeconds: number;
    originPackets: number; responsePackets: number; originIpBytes: number | null; responseIpBytes: number | null;
    tcp?: {originFlags: number; responseFlags: number; completeHeaders: boolean}};
};
type Status = {
  state: string; dependency: string; reason: string | null; packets: number; bytes: number;
  pps: number; bps: number; detections: number; protocols: Record<string, number>;
  packetsRecent: Packet[]; active: Packet[];
  adapters: {id: string; name: string; description: string; ready: boolean}[];
  flowFeatures?: {complete: number; abstained: number; error: string | null} | null;
  featureTelemetry?: {snaplenBytes: number; discardedActiveFlows: number; skippedRecords: number;
    meanMs: number | null; elapsedSeconds: number | null} | null;
  cicidsEvaluation?: {source: string; schema: string; quality: string; macroF1: number | null; attackRecall: number | null} | null;
  ddosShadow?: unknown;
  /** `isolated_virtual_lab` for the loopback lab adapter; `captureSource` is null until a capture starts. */
  captureScope?: "isolated_virtual_lab" | "physical_adapter";
  captureSource?: "live" | "lab_live" | null;
  capacityTelemetry?: CapacityTelemetry | null;
  featureBreakdown?: {vectorsPerSecond: number; completeReasons: Record<string, number>; abstentionReasons: Record<string, number>} | null;
  targetWindows?: TargetWindow[];
};
const parse = (raw: unknown) => isRec(raw) && raw.source === "local_wifi_metadata" && raw.synthetic === false &&
  Array.isArray(raw.adapters) && Array.isArray(raw.packetsRecent) && Array.isArray(raw.active) && isRec(raw.protocols)
  ? raw as unknown as Status : null;

/** `research`: only the shadow-mode research telemetry (DDoS shadow, target windows, CIC-IDS2017 evaluation) is shown;
 * capture controls and traffic views live in the Live Network Studio (Phase 4K). */
export function LiveNetwork({ locale, research = false }: {locale: Locale; research?: boolean}) {
  const labels = windowsLiveLabels[locale], t = labels.live;
  const { request, isAdmin } = useSession();
  const [data, setData] = useState<Status | null>(null);
  const [error, setError] = useState("");
  const [pollFailed, setPollFailed] = useState(false);
  const [working, setWorking] = useState(false);
  const [closing, setClosing] = useState(false);
  const [adapter, setAdapter] = useState("");
  const [authorized, setAuthorized] = useState(false);
  const [selected, setSelected] = useState<Packet | null>(null);

  useEffect(() => {
    if (closing) return;
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      if (!document.hidden) {
        const result = await request(PATH, {parse, signal: stop.signal});
        if (stop.signal.aborted) return;
        if (result.ok) setData(result.data);
        setPollFailed(!result.ok);
      }
      timer = setTimeout(() => void poll(), calmer(1000));
    }
    void poll();
    return () => { stop.abort(); clearTimeout(timer); };
  }, [request, closing]);

  async function action(action: "start" | "stop" | "adapters" | "shutdown") {
    setWorking(true);
    setError("");
    try {
      if (action === "shutdown") {
        const response = await request("/api/v1/windows/shutdown", {method: "POST", body: {}, parse: ignoreBody});
        if (response.ok) setClosing(true);
        else setError(apiFailureCode(response.failure));
        return;
      }
      const response = await request(`${PATH}/${action}`, {method: "POST", parse,
        body: action === "start" ? {interface: adapter, authorized} : {}});
      if (response.ok) {
        setData(response.data);
        if (action === "start") {
          setAuthorized(false);
          setSelected(null);
        }
      } else setError(apiFailureCode(response.failure));
    } finally {
      setWorking(false);
    }
  }

  const active = ["starting", "running", "stopping"].includes(data?.state ?? "");
  const n = (v: number) => v.toLocaleString(locale);
  if (closing) return <div className="mt-6"><Notice tone="info">{t.closed}</Notice></div>;
  if (research) return <div className="space-y-6" data-testid="research-telemetry">
    {data && !pollFailed ? <>
      <DdosShadowCard data={readDdosShadow(data.ddosShadow, data.captureSource === "lab_live" ? "lab_live" : "live")} locale={locale} capacity={data.capacityTelemetry ?? null} />
      {data.targetWindows && data.targetWindows.length > 0 && <section className="soc-panel card-surface min-w-0">
        <TargetWindows rows={data.targetWindows} locale={locale} />
      </section>}
    </> : <p className="text-sm text-muted">{pollFailed ? labels.unavailable : labels.loading}</p>}
  </div>;
  return <div className="mt-6 space-y-6">
    <section className="soc-panel card-surface space-y-4">
      <div className="soc-panel-heading"><h2 data-testid="capture-title">{data?.captureSource === "lab_live" ? (locale === "tr" ? "Güvenli deneme" : "Safe test") : "LIVE"} · {t.status}</h2><span className="font-mono text-sm" data-testid="capture-state" data-state={data?.state}>
        {data ? windowsState(locale, data.state) : labels.loading}
      </span></div>
      <p className="text-sm text-muted" data-testid="capture-dependency" data-dependency={data?.dependency ?? "checking"}>{t.dependency} · {windowsState(locale, data?.dependency ?? "checking")}</p>
      {data?.captureSource && <p className="text-sm" data-testid="capture-scope" data-source={data.captureSource}>
        <Chip tone={data.captureSource === "live" ? "primary" : "muted"}>{SCOPE[data.captureSource][locale === "tr" ? 0 : 1]}</Chip>
      </p>}
      {data?.reason && <p className="text-sm text-muted"><EndReason code={data.reason} locale={locale} /></p>}
      <p className="text-sm text-muted">{t.restriction}</p>
      {isAdmin ? <>
        <label className="block max-w-xl text-sm">{t.adapter}
          <select className={CONTROL} value={adapter} onChange={e => setAdapter(e.target.value)} disabled={active || working}>
            <option value="">{t.select}</option>
            {data?.adapters.map(a => <option key={a.id} value={a.id} disabled={!a.ready}>{a.name} · {a.description}</option>)}
          </select>
        </label>
        <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={authorized}
          onChange={e => setAuthorized(e.target.checked)} disabled={active || working} />{t.consent}</label>
        <div className="flex flex-wrap gap-2">
          <Button variant="primary" disabled={!authorized || !adapter || active || working || pollFailed} onClick={() => void action("start")}>{t.start}</Button>
          <Button variant="danger" disabled={working || !active && !pollFailed} onClick={() => void action("stop")}>{t.stop}</Button>
          <Button disabled={active || working} onClick={() => void action("adapters")}>{t.refresh}</Button>
          <Button disabled={working} onClick={() => void action("shutdown")}>{t.shutdown}</Button>
        </div>
      </> : <p className="text-sm text-muted">{t.admin}</p>}
      {(error || pollFailed) && <Notice tone="warning">{error ? plainError(locale, error, windowsStates(locale)) : labels.unavailable}</Notice>}
    </section>
    {data && !pollFailed && <>
      <div className="soc-metric-grid">
        <MetricCard label={t.packets} value={n(data.packets)} note={t.observations} testId="capture-count" />
        <MetricCard label={t.bytes} value={n(data.bytes)} note={t.size} />
        <MetricCard label={t.pps} value={n(data.pps)} note={t.window} />
        <MetricCard label={t.bps} value={n(data.bps)} note={t.window} />
        <MetricCard label={t.active} value={n(data.active.length)} note={t.activeNote} />
        <MetricCard label={t.detects} value={n(data.detections)} note={t.blocked} />
      </div>
      <DdosShadowCard data={readDdosShadow(data.ddosShadow, data.captureSource === "lab_live" ? "lab_live" : "live")} locale={locale} capacity={data.capacityTelemetry ?? null} />
      {data.targetWindows && <section className="soc-panel card-surface min-w-0">
        <TargetWindows rows={data.targetWindows} locale={locale} />
      </section>}
      <section className="soc-panel card-surface"><div className="soc-panel-heading"><h2>{t.engine}</h2></div><p>{t.blocked}</p></section>
      {data.cicidsEvaluation?.source === "offline_cicids2017_evaluation" && data.flowFeatures && (
        <section className="soc-panel card-surface space-y-3" data-testid="cicids-evaluation">
          <div className="soc-panel-heading"><h2>{t.cicidsEvaluation}</h2></div>
          <p>{t.cicidsUnavailable}</p>
          <dl className="text-sm">
            <div className="soc-system-row"><dt>{t.featureSchema}</dt><dd>{data.cicidsEvaluation.schema}</dd></div>
            {data.cicidsEvaluation.macroF1 !== null && <div className="soc-system-row">
              <dt>{t.holdoutMacroF1}</dt><dd>{data.cicidsEvaluation.macroF1.toLocaleString(locale, {maximumFractionDigits: 4})}</dd>
            </div>}
            {data.cicidsEvaluation.attackRecall !== null && <div className="soc-system-row">
              <dt>{t.holdoutRecall}</dt><dd>{data.cicidsEvaluation.attackRecall.toLocaleString(locale, {style: "percent"})}</dd>
            </div>}
            <div className="soc-system-row"><dt>{t.completedVectors}</dt><dd>{n(data.flowFeatures.complete)}</dd></div>
            <div className="soc-system-row"><dt>{t.abstainedVectors}</dt><dd>{n(data.flowFeatures.abstained)}</dd></div>
            {data.featureBreakdown && <div className="soc-system-row">
              <dt>{locale === "tr" ? "Saniye başına tam vektör" : "Complete vectors per second"}</dt>
              <dd>{data.featureBreakdown.vectorsPerSecond.toLocaleString(locale, {maximumFractionDigits: 4})}</dd>
            </div>}
            {data.featureTelemetry && <div className="soc-system-row">
              <dt>{locale === "tr" ? "İzleme sınırı · bırakılan etkin akış · ortalama işlem" : "Snaplen · discarded active flows · mean processing"}</dt>
              <dd>{data.featureTelemetry.snaplenBytes} B · {data.featureTelemetry.discardedActiveFlows}
                {" · "}{data.featureTelemetry.meanMs ?? "—"} ms</dd>
            </div>}
          </dl>
          {data.featureBreakdown && <details className="text-sm">
            <summary className="cursor-pointer">{locale === "tr" ? "Akış kapanış ve çekimserlik nedenleri" : "Flow closure and abstention reasons"}</summary>
            <dl>{Object.entries({...data.featureBreakdown.completeReasons, ...data.featureBreakdown.abstentionReasons}).map(([reason, count]) =>
              <div className="soc-system-row" key={reason}><dt className="wrap-anywhere" data-code={reason}>{windowsState(locale, reason)}</dt><dd>{n(count)}</dd></div>)}</dl>
          </details>}
          {data.flowFeatures.error && <Notice tone="warning">{plainError(locale, data.flowFeatures.error, windowsStates(locale))}</Notice>}
        </section>
      )}
      <section className="soc-panel card-surface"><div className="soc-panel-heading"><h2>{t.protocols}</h2></div>
        <Distribution locale={locale} rows={Object.entries(data.protocols).sort((a, b) => b[1] - a[1]).map(([label, value]) => ({label, value}))} empty={t.empty} />
      </section>
      <PacketTable rows={data.active.slice(0, 48)} title={t.active} empty={t.emptyActive} locale={locale} select={setSelected} />
      <PacketTable rows={data.packetsRecent} title={t.recent} empty={t.empty} locale={locale} select={setSelected} />
      {selected && data.packets > 0 && <section className="soc-panel card-surface" aria-live="polite" data-testid="connection-details">
        <div className="soc-panel-heading"><h2>{t.observations} · #{selected.id}</h2></div>
        <dl className="text-sm">{[
          [t.source, endpoint(selected.source, selected.sourcePort)], [t.destination, endpoint(selected.destination, selected.destinationPort)],
          [t.time, formatTimestamp(selected.time)], [t.protocol, selected.protocol], [t.size, n(selected.wireBytes)],
        ].map(([k, v]) => <div className="soc-system-row" key={k}><dt>{k}</dt><dd className="break-all font-mono">{v}</dd></div>)}</dl>
        {selected.flow && <div className="mt-4" data-testid="capture-flow-counters">
          <p className="text-sm text-muted">{locale === "tr"
            ? "Başlık temelli çift yönlü sayaçlar · yön, ilk gözlem sırasına göre. Servis ve TCP durum doğrulaması mevcut değil."
            : "Bidirectional header counters · direction follows first observation. Service and TCP state verification are unavailable."}</p>
          <dl className="mt-2 text-sm">{[
            [locale === "tr" ? "İlk görülen adres" : "First observed address", endpoint(...selected.flow.origin)],
            [locale === "tr" ? "Diğer adres" : "Peer address", endpoint(...selected.flow.responder)],
            [locale === "tr" ? "Gözlem süresi" : "Observed duration", `${selected.flow.durationSeconds.toLocaleString(locale, {maximumFractionDigits: 6})} s`],
            [locale === "tr" ? "Paketler · gidiş / dönüş" : "Packets · forward / reverse", `${n(selected.flow.originPackets)} / ${n(selected.flow.responsePackets)}`],
            [locale === "tr" ? "IP bayt · gidiş / dönüş" : "IP bytes · forward / reverse",
              [selected.flow.originIpBytes, selected.flow.responseIpBytes].map(v => v === null ? labels.unknown : n(v)).join(" / ")],
            ...(selected.flow.tcp ? [[locale === "tr" ? "Görülen TCP bayrakları · gidiş / dönüş" : "Observed TCP flags · forward / reverse",
              selected.flow.tcp.completeHeaders
                ? [selected.flow.tcp.originFlags, selected.flow.tcp.responseFlags].map(flags =>
                  [[2, "SYN"], [1, "FIN"], [4, "RST"], [16, "ACK"]].filter(([bit]) => flags & Number(bit)).map(([, label]) => label).join(", ") || "—",
                ).join(" / ")
                : labels.unknown]] : []),
          ].map(([k, v]) => <div className="soc-system-row" key={k}><dt>{k}</dt><dd className="break-all font-mono">{v}</dd></div>)}</dl>
        </div>}
      </section>}
    </>}
  </div>;
}

function endpoint(ip: string, port: number | null) {
  return port === null ? ip : `${ip} / ${port}`;
}

function PacketTable({ rows, title, empty, locale, select }: {
  rows: Packet[]; title: string; empty: string; locale: Locale; select: (row: Packet) => void;
}) {
  const t = windowsLiveLabels[locale].live;
  return <section className="soc-panel card-surface"><div className="soc-panel-heading"><h2>{title}</h2></div>
    {rows.length ? <div className="overflow-x-auto"><table className="w-full text-left text-sm">
      <thead><tr>{[t.time, t.source, t.destination, t.protocol, t.size].map(value => <th className="px-2 py-2" key={value}>{value}</th>)}</tr></thead>
      <tbody>{rows.map(row => <tr key={row.id} className="border-t border-line font-mono text-xs">
        <td className="whitespace-nowrap px-2 py-2"><button className="text-primary underline" type="button" onClick={() => select(row)}>{formatTimestamp(row.time)}</button></td>
        <td className="whitespace-nowrap px-2">{endpoint(row.source, row.sourcePort)}</td>
        <td className="whitespace-nowrap px-2">{endpoint(row.destination, row.destinationPort)}</td>
        <td className="px-2">{row.protocol}</td><td className="px-2">{row.wireBytes.toLocaleString(locale)}</td>
      </tr>)}</tbody>
    </table></div> : <p className="text-sm text-muted">{empty}</p>}
  </section>;
}
