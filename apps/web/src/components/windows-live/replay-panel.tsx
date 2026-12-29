"use client";

import { useEffect, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Button, Notice } from "@/components/ui/primitives";
import { ddosShadowLabels } from "@/i18n/ddos-shadow";
import { readDdosShadow, type TargetWindow } from "@/lib/ddos-shadow";
import { formatDateTime } from "@/lib/format";
import { isRec } from "@/lib/validate";
import { DdosShadowCard, TargetWindows } from "./ddos-shadow-card";
import { EvidenceReferences } from "./evidence-references";
import { CapabilityBadge, eventCapability } from "./capability-badge";

const path = "/api/v1/windows/replay";
type Prediction = {startUs: number; score: number; portscanLike: boolean; durationUs: number; ending: string};
const extendedCase = "ddos_friday_extended";
type ReplayCase = "portscan" | "dos" | "ddos" | typeof extendedCase;
type Replay = {case: ReplayCase; id: string; time: string; input: {sha256: string; packets: number; sourceArtifactSha256?: string};
  modelSha256?: string; schema?: string; completed?: number; portscanLike?: number; threshold?: number;
  predictions?: Prediction[]; windows?: TargetWindow[]; ddosShadow?: unknown; transitions?: unknown; socEvent?: unknown; elapsedMs: number};
type Evaluation = {macro_f1: number; confusion_matrix: number[][]; false_positive_rate: number;
  classes: {attack: {f1: number; support: number}}};
const replay = (raw: unknown): Replay | null => isRec(raw) && raw.source === "offline_replay" &&
  (raw.case === "portscan" || raw.case === "dos" || raw.case === "ddos" || raw.case === extendedCase) &&
  typeof raw.id === "string" && isRec(raw.input) ? raw as unknown as Replay : null;
function catalog(raw: unknown) {
  if (!isRec(raw) || raw.source !== "research" || !isRec(raw.evaluation)) return null;
  const matrix = raw.evaluation.confusion_matrix;
  if (!Array.isArray(matrix) || matrix.length !== 2 ||
      !matrix.every(row => Array.isArray(row) && row.length === 2 && row.every(value => Number.isInteger(value)))) return null;
  const extended = isRec(raw.cases) ? raw.cases[extendedCase] : null;
  const extendedNames = isRec(extended) && typeof extended.name_tr === "string" && extended.name_tr.trim() &&
    typeof extended.name_en === "string" && extended.name_en.trim()
    ? { tr: extended.name_tr, en: extended.name_en } : null;
  // Phase 4J-R: a catalogued case whose input is not distributed (CIC-IDS2017 excerpt) is listed but cannot run.
  const unavailable = isRec(raw.cases)
    ? Object.entries(raw.cases).filter(([, info]) => isRec(info) && info.available === false).map(([name]) => name) : [];
  return {evaluation: raw.evaluation as unknown as Evaluation, evidence: replay(raw.evidence), extendedNames, unavailable};
}

export function ReplayPanel({ locale }: {locale: "tr" | "en"}) {
  const { request } = useSession();
  const [published, setPublished] = useState<Evaluation | null>(null);
  const [result, setResult] = useState<Replay | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  // Resource admission refusal is an expected safety gate, not a broken replay: say so.
  const [pressure, setPressure] = useState(false);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogFailed, setCatalogFailed] = useState(false);
  // 404 showcase_unavailable: this installation carries no replay excerpts (e.g. a source checkout).
  const [catalogMissing, setCatalogMissing] = useState(false);
  const [extendedNames, setExtendedNames] = useState<{tr: string; en: string} | null>(null);
  const [unavailable, setUnavailable] = useState<string[]>([]);
  const tr = locale === "tr";
  const t = ddosShadowLabels[locale];
  const cases: Record<ReplayCase, string> = {
    portscan: "PortScan", dos: tr ? "DoS kayıt bağlamı" : "DoS recording context",
    ddos: tr ? "DDoS kayıt bağlamı" : "DDoS recording context",
    [extendedCase]: extendedNames?.[locale] ?? "",
  };
  useEffect(() => {
    const controller = new AbortController();
    void request(path, {parse: catalog, signal: controller.signal}).then(response => {
      if (controller.signal.aborted) return;
      setCatalogLoading(false);
      const missing = !response.ok && response.failure.kind === "api" && response.failure.code === "showcase_unavailable";
      setCatalogMissing(missing);
      setCatalogFailed(!response.ok && !missing);
      if (response.ok) {
        setPublished(response.data.evaluation);
        setResult(response.data.evidence);
        setExtendedNames(response.data.extendedNames);
        setUnavailable(response.data.unavailable);
      }
    });
    return () => controller.abort();
  }, [request]);

  async function run(caseId: ReplayCase) {
    setBusy(true);
    setFailed(false);
    setPressure(false);
    try {
      const response = await request(path, {method: "POST", body: {case: caseId}, parse: replay});
      if (response.ok && response.data.case === caseId) setResult(response.data);
      else if (!response.ok && response.failure.kind === "api" &&
        (response.failure.code === "model_resource_pressure" || response.failure.code === "resource_pressure")) setPressure(true);
      else setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  const n = (value: number) => value.toLocaleString(locale, {maximumFractionDigits: 4});
  const stamp = (seconds: number) => new Date(seconds * 1000).toISOString();
  const [negative, positive] = published?.confusion_matrix ?? [];
  return <section className="soc-panel card-surface space-y-3" data-testid="showcase-replay">
    <div className="soc-panel-heading"><h2>{tr ? "Kayıttan deneme" : "Recorded test"}</h2></div>
    <p>{tr ? "CICIDS2017 kayıt kesitlerini ve katalogdaki hedef pencere kanıtlarını çevrimdışı değerlendirin. Sonuçlar oturumun inceleme kaydına eklenir."
      : "Evaluate CICIDS2017 excerpts and catalogued target window evidence offline. Results appear in the session evidence."}</p>
    <div className="flex flex-wrap gap-2">
      {Object.entries(cases).map(([key, label]) =>
        label && <Button disabled={busy || catalogLoading || catalogMissing || unavailable.includes(key)} key={key}
          data-testid={`replay-${key}`} onClick={() => void run(key as ReplayCase)}>{label}</Button>)}
    </div>
    {unavailable.length > 0 && <Notice tone="warning" testId="replay-not-distributed">{tr
      ? "Bu kayıtlar dağıtıma dahil değil: CIC-IDS2017 kesitleri bu pakette yok (yayıncı yeniden dağıtım şartı belirtmiyor). Katalog, hash'ler ve geçmiş araştırma sonuçları korunur; ilgili kayıttan denemeler burada çalışmaz."
      : "These recordings are not distributed: the CIC-IDS2017 excerpts are not in this package (the publisher states no redistribution terms). The catalogue, hashes and past research results are kept; those replays cannot run here."}</Notice>}
    {catalogLoading && <Notice>{tr ? "Önceki kanıt yükleniyor." : "Loading previous evidence."}</Notice>}
    {catalogMissing && <Notice tone="warning">{tr
      ? "Bu kurulumda çevrimdışı kayıt kataloğu yok; inceleme çalıştırılamaz. Doğrulanmış paketten bütünlük kontrolüyle eklenebilir (stage_showcase.py)."
      : "This installation has no offline recording catalogue, so none can be analysed. It can be added from a verified package with integrity checks (stage_showcase.py)."}</Notice>}
    {catalogFailed && <Notice tone="warning">{tr ? "Önceki kayıttan deneme kanıtı yüklenemedi." : "Previous recorded test evidence could not be loaded."}</Notice>}
    {busy && <Notice>{tr ? "Kayıttan deneme inceleniyor." : "Analysing the offline recording."}</Notice>}
    {pressure && <Notice tone="warning">{tr
      ? "Kayıttan deneme başlatılmadı: Windows bellek rezervi yetersiz (güvenlik kapısı). Diğer uygulamaları kapatıp yeniden deneyin."
      : "Recorded test not started: the Windows memory reserve is too low (safety gate). Close other applications and retry."}</Notice>}
    {failed && <Notice tone="warning">{tr ? "Kayıt çalıştırılamadı." : "Recorded test failed."}</Notice>}
    {result && <details open key={result.id} className="space-y-3" data-testid="showcase-evidence">
      <summary className="wrap-anywhere">{tr ? "Son kanıt" : "Latest evidence"} · {cases[result.case] || result.case}</summary>
      <CapabilityBadge value={eventCapability(result.socEvent)} locale={locale} />
      <p className="wrap-anywhere text-sm">
        <time dateTime={result.time}>{formatDateTime(result.time)}</time> · {n(result.input.packets)} {tr ? "paket" : "packets"} · {n(result.elapsedMs)} ms
      </p>
      <EvidenceReferences locale={locale} fields={[
        { label: t.replayId, value: result.id },
        { label: t.inputHash, value: result.input.sha256 },
        { label: t.sourceHash, value: result.input.sourceArtifactSha256 },
        { label: t.modelHash, value: result.modelSha256 },
      ]} />
      {result.predictions && <div data-testid="showcase-predictions" className="space-y-2">
        <p>{tr ? "RESEARCH · PortScan benzeri akış" : "RESEARCH · PortScan-like flows"} · {result.portscanLike} / {result.completed}
          {" · "}{tr ? "Kalibre eşik" : "Calibrated threshold"} {n(result.threshold ?? 0)}</p>
        <p className="wrap-anywhere text-sm">LightGBM · {result.schema}</p>
        <ul className="text-sm">{result.predictions.map((row, i) => <li key={row.startUs + "-" + i}>
          {stamp(row.startUs / 1e6)} · {row.portscanLike ? "PortScan-like" : "Normal-like"} · {n(row.score)}
          {" · "}{n(row.durationUs)} µs · {row.ending}
        </li>)}</ul>
      </div>}
      {result.case !== "portscan" &&
        <DdosShadowCard data={readDdosShadow(result.ddosShadow, "offline_replay", result.transitions)} locale={locale} />}
      {result.windows && <TargetWindows rows={result.windows} locale={locale} replay />}
    </details>}
    {published && negative && positive && <details className="space-y-2" data-testid="showcase-matrix">
      <summary>RESEARCH · {tr ? "Önceki PortScan kampanya testi" : "Prior PortScan campaign test"}</summary>
      <p>{tr ? "Aynı denemede ayrılmış tarama kampanyaları" : "Held-out scan campaigns in the same test"}
        {" · "}{positive[1]}/{published.classes.attack.support} · F1 {published.classes.attack.f1.toLocaleString(locale, {minimumFractionDigits: 4, maximumFractionDigits: 4})}
        {" · Macro F1 "}{n(published.macro_f1)}{" · FPR "}{n(100 * published.false_positive_rate)}%</p>
      <table className="w-full text-left text-sm"><thead><tr>
        <th>{tr ? "Gerçek / tahmin" : "Actual / predicted"}</th><th>Benign</th><th>PortScan</th>
      </tr></thead><tbody>
        <tr><th>Benign</th><td>{negative[0]}</td><td>{negative[1]}</td></tr>
        <tr><th>PortScan</th><td>{positive[0]}</td><td>{positive[1]}</td></tr>
      </tbody></table>
    </details>}
  </section>;
}
