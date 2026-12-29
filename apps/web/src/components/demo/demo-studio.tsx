"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Button, Chip, Dialog, Notice } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { demoStudioLabels, type DemoLabels } from "@/i18n/demo-studio";
import { apiFailureCode, ignoreBody, type ApiFailure } from "@/lib/api";
import {
  formatBytes, labConsentBody, parseAnalysis, parseCatalog, parseHealth, parseRecorded, shortSha, spoolConsentBody,
  type AnalysisResult, type Catalog, type Health, type Recorded, type Recording, type Scenario,
} from "@/lib/demo-studio";
import { plainError } from "@/lib/error-messages";
import { useTabletDevice } from "@/lib/tablet-device";
import { isRec } from "@/lib/validate";
import { Presentation } from "./presentation";

const SECTIONS = ["library", "pcap", "normal", "live", "soc", "presentation", "health"] as const;
export type Section = (typeof SECTIONS)[number];
const TONE = { ready: "success", limited: "warning", blocked: "danger", not_run: "muted", needs_memory: "warning" } as const;

export function StatusChip({ status, t }: { status: Scenario["status"]; t: DemoLabels }) {
  return <span data-testid="scenario-status" data-status={status}><Chip tone={TONE[status]}>{t.status[status]}</Chip></span>;
}

function errorText(t: DemoLabels, failure: ApiFailure) {
  const code = failure.kind === "network" ? "network" : apiFailureCode(failure);
  return t.pcap.errors[code] ?? t.pcap.errors.generic!;
}

export function DemoStudio({ locale }: { locale: Locale }) {
  const t = demoStudioLabels[locale];
  const { request, isAdmin } = useSession();
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [recorded, setRecorded] = useState<Recorded | null>(null);
  const [failed, setFailed] = useState(false);
  const [section, setSection] = useState<Section>("library");
  const [selected, setSelected] = useState("01");
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [showFallback, setShowFallback] = useState(false);
  const [presenting, setPresenting] = useState(false);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);

  const fetchAll = useCallback((signal?: AbortSignal) => {
    const opts = signal ? { signal } : {};
    return Promise.all([
      request("/api/v1/demo/catalog", { parse: parseCatalog, ...opts }),
      request("/api/v1/demo/health", { parse: parseHealth, ...opts }),
      request("/api/v1/demo/recorded", { parse: parseRecorded, ...opts }),
    ]);
  }, [request]);
  const apply = useCallback(([c, h, r]: Awaited<ReturnType<typeof fetchAll>>) => {
    setCatalog(c.ok ? c.data : null);
    setHealth(h.ok ? h.data : null);
    setRecorded(r.ok ? r.data : null);
    setFailed(!c.ok);
  }, []);
  const load = useCallback(() => { void fetchAll().then(apply); }, [fetchAll, apply]);

  useEffect(() => {
    const controller = new AbortController();
    void fetchAll(controller.signal).then(res => { if (!controller.signal.aborted) apply(res); });
    return () => controller.abort();
  }, [fetchAll, apply]);

  async function analyse(run: () => ReturnType<typeof request<AnalysisResult>>) {
    setBusy(true); setAnalysisError(null); setResult(null); setShowFallback(false);
    const res = await run();
    setBusy(false);
    if (res.ok) { setResult(res.data); setSection("pcap"); load(); return; }
    setAnalysisError(errorText(t, res.failure));
    if (recorded) setShowFallback(true);
  }
  const analyseRecording = (id: string) => analyse(() => request(`/api/v1/demo/recordings/${encodeURIComponent(id)}/analyze`,
    { method: "POST", body: {}, parse: parseAnalysis, timeoutMs: 300_000 }));
  const analyseFile = (file: File) => analyse(() => request("/api/v1/demo/pcap",
    { method: "POST", body: new Blob([file], { type: "application/vnd.tcpdump.pcap" }), uploadName: file.name, parse: parseAnalysis, timeoutMs: 300_000 }));

  function onTabKey(e: KeyboardEvent, i: number) {
    const next = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : e.key === "Home" ? 0 : e.key === "End" ? SECTIONS.length - 1 : null;
    if (next === null) return;
    e.preventDefault();
    const n = (next + SECTIONS.length) % SECTIONS.length;
    setSection(SECTIONS[n]!);
    tabs.current[n]?.focus();
  }

  if (failed) return <Notice tone="danger" testId="demo-unavailable" live>{t.unavailable}</Notice>;
  if (!catalog) return <p className="text-sm text-muted" role="status">{t.loading}</p>;
  const scenario = catalog.scenarios.find(s => s.id === selected) ?? catalog.scenarios[0]!;
  const openScenario = (id: string) => { setSelected(id); setSection("library"); };

  return <div className="mt-8 space-y-6" data-testid="demo-studio">
    <div role="tablist" aria-label={t.sectionNav} className="flex flex-wrap" data-testid="demo-sections">
      {SECTIONS.map((s, i) => <button key={s} type="button" role="tab" id={`demo-tab-${s}`} aria-controls={`demo-panel-${s}`}
        aria-selected={section === s} tabIndex={section === s ? 0 : -1} ref={el => { tabs.current[i] = el; }}
        onKeyDown={e => onTabKey(e, i)} onClick={() => setSection(s)} data-testid={`demo-tab-${s}`}
        className={`rounded-md px-3 py-2 font-mono text-[11px] uppercase tracking-wide transition-colors ${section === s ? "bg-surface-2 text-fg" : "text-muted hover:text-fg"}`}>
        <span aria-hidden className="mr-1.5 text-primary">{String.fromCharCode(65 + i)}</span>{t.sections[s]}
      </button>)}
    </div>
    <section role="tabpanel" id={`demo-panel-${section}`} aria-labelledby={`demo-tab-${section}`} className="soc-panel card-surface" tabIndex={0}>
      <div className="soc-panel-heading"><h2>{t.sections[section]}</h2></div>
      {section === "library" && <Library t={t} catalog={catalog} scenario={scenario} onSelect={setSelected}
        isAdmin={isAdmin} busy={busy} onAnalyse={analyseRecording} />}
      {section === "pcap" && <PcapCentre t={t} locale={locale} catalog={catalog} isAdmin={isAdmin} busy={busy}
        result={result} error={analysisError} onFile={analyseFile} onRecording={analyseRecording}
        recorded={showFallback || (health !== null && !health.analysisAvailable) ? recorded : null} />}
      {section === "normal" && <NormalComparison t={t} catalog={catalog} recorded={recorded} />}
      {section === "live" && <LiveLabPanel t={t} health={health} isAdmin={isAdmin} onChanged={() => void load()} />}
      {section === "soc" && <SocDemo t={t} recorded={recorded} />}
      {section === "presentation" && <div className="space-y-4">
        <ol className="list-decimal space-y-1 pl-5 text-sm text-muted">{t.presentation.steps.map(s => <li key={s.title}>{s.title}</li>)}</ol>
        <Button variant="primary" onClick={() => setPresenting(true)} data-testid="presentation-start">{t.presentation.start}</Button>
      </div>}
      {section === "health" && <HealthPanel t={t} health={health} />}
    </section>
    {presenting && <Presentation t={t} catalog={catalog} health={health} onExit={() => setPresenting(false)}
      onOpenScenario={id => { setPresenting(false); openScenario(id); }}
      onOpenSection={s => { setPresenting(false); setSection(s); }} />}
  </div>;
}

/* ------------------------------------------------------------------ A. Library */

function Library({ t, catalog, scenario, onSelect, isAdmin, busy, onAnalyse }: {
  t: DemoLabels; catalog: Catalog; scenario: Scenario; onSelect: (id: string) => void; isAdmin: boolean; busy: boolean;
  onAnalyse: (id: string) => void;
}) {
  const text = t.scenarios[scenario.key as keyof typeof t.scenarios];
  const rec = catalog.recordings.find(r => r.id === scenario.recording);
  const canAnalyse = isAdmin && rec?.available === true && rec.engines.includes("suricata");
  return <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
    <ul className="flex min-w-0 flex-col gap-2" aria-label={t.select} data-testid="scenario-list">
      {catalog.scenarios.map(s => <li key={s.id}>
        <button type="button" onClick={() => onSelect(s.id)} aria-pressed={s.id === scenario.id} data-testid={`scenario-${s.id}`}
          className={`flex w-full items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors ${s.id === scenario.id ? "border-primary/60 bg-surface-2" : "border-line hover:border-line-strong"}`}>
          <span className="shrink-0 font-mono text-[11px] text-muted">{s.id}</span>
          <span className="min-w-0 flex-1 text-sm">{t.scenarios[s.key as keyof typeof t.scenarios]?.title ?? s.key}</span>
          <span className="shrink-0"><StatusChip status={s.status} t={t} /></span>
        </button>
      </li>)}
    </ul>
    <article className="space-y-4" data-testid="scenario-detail" aria-live="polite">
      <header className="flex flex-wrap items-center gap-3">
        <h3 className="font-display text-lg">{scenario.id} — {text?.title}</h3><StatusChip status={scenario.status} t={t} />
      </header>
      <p className="text-sm text-muted">{text?.summary}</p>
      <dl className="grid gap-3 text-sm sm:grid-cols-2">
        <Field label={t.fields.category} value={t.categories[scenario.category] ?? scenario.category} />
        <Field label={t.fields.source} value={t.sources[scenario.source] ?? scenario.source} />
        <Field label={t.fields.engine} value={t.engines[scenario.engine] ?? scenario.engine} />
        <Field label={t.fields.mitre} value={scenario.mitre.length ? scenario.mitre.join(", ") : t.fields.noMitre} testId="scenario-mitre" />
        <Field label={t.fields.prerequisites} value={text?.prerequisites} wide />
        <Field label={t.fields.expected} value={text?.expected} wide />
        <Field label={t.fields.verified} value={<Verified t={t} scenario={scenario} />} wide testId="scenario-verified" />
        <Field label={t.fields.falsePositive} value={text?.falsePositive} wide />
        {scenario.reasons.length > 0 && <Field label={t.fields.reasons} value={<ul className="space-y-1">{scenario.reasons.map(code => <li key={code}>{reasonText(t, code)}</li>)}</ul>} wide testId="scenario-reasons" />}
      </dl>
      <div className="flex flex-wrap gap-2">
        {rec && rec.engines.includes("suricata") && <Button variant="primary" disabled={!canAnalyse} loading={busy}
          onClick={() => onAnalyse(rec.id)} data-testid="scenario-analyse">{t.analyse}</Button>}
        {scenario.links.map(href => <Link key={href} href={href} className="touch-target rounded-md border border-line-strong px-3 py-1.5 text-sm hover:border-primary">{t.openSoc}: {t.pages[href] ?? href}</Link>)}
      </div>
      {rec && rec.engines.includes("suricata") && !isAdmin && <p className="text-xs text-muted">{t.pcap.adminOnly}</p>}
    </article>
  </div>;
}

function Field({ label, value, wide, testId }: { label: string; value: React.ReactNode; wide?: boolean; testId?: string }) {
  return <div className={wide ? "sm:col-span-2" : undefined} data-testid={testId}>
    <dt className="soc-metric-label">{label}</dt><dd className="mt-1">{value ?? "—"}</dd>
  </div>;
}

function Verified({ t, scenario }: { t: DemoLabels; scenario: Scenario }) {
  const v = scenario.verified;
  const n = (k: string) => (typeof v[k] === "number" ? (v[k] as number) : null);
  const parts: string[] = [];
  if (scenario.kind === "signals") parts.push(`${n("signals") ?? 0} ${t.verified.signals}`, ...(Array.isArray(v.severity) && v.severity.length > 0 ? [(v.severity as string[]).join("/")] : []),
    ...(typeof v.detectedAt === "string" ? [`${t.verified.detectedAt}: ${v.detectedAt}`] : []));
  if (scenario.kind === "normal") parts.push(`${n("events") ?? 0} ${t.verified.events}`, `${n("behaviouralSignals") ?? 0} ${t.verified.behavioural}`, `${n("signatureCanary") ?? 0} ${t.verified.canary}`);
  if (scenario.kind === "soc") parts.push(`${n("incidents") ?? 0} ${t.verified.incidents}`, `${n("signals") ?? 0} ${t.verified.signals}`, `${n("events") ?? 0} ${t.verified.events}`);
  if (scenario.kind === "shadow") parts.push(...["tp", "fp", "tn", "fn"].map(k => `${t.verified[k as "tp"]} ${n(k) ?? "—"}`));
  if (scenario.kind === "live") parts.push(scenario.status === "ready" ? t.status.ready : t.live.disabled);
  return <span className="font-mono text-xs">{parts.join(" · ")}</span>;
}

/* ------------------------------------------------------------------ B. PCAP analysis */

function PcapCentre({ t, locale, catalog, isAdmin, busy, result, error, onFile, onRecording, recorded }: {
  t: DemoLabels; locale: Locale; catalog: Catalog; isAdmin: boolean; busy: boolean; result: AnalysisResult | null;
  error: string | null; onFile: (f: File) => void; onRecording: (id: string) => void; recorded: Recorded | null;
}) {
  const input = useRef<HTMLInputElement>(null);
  const tablet = useTabletDevice();
  return <div className="space-y-5">
    <div className="space-y-2">
      <label htmlFor="demo-pcap-file" className="soc-metric-label block">{t.pcap.choose}</label>
      <input id="demo-pcap-file" ref={input} type="file" accept=".pcap,.pcapng,.cap" disabled={!isAdmin || busy || tablet}
        data-testid="pcap-input" aria-describedby="demo-pcap-hint" className="block text-sm file:mr-3 file:rounded-md file:border file:border-line-strong file:bg-transparent file:px-3 file:py-1.5 file:text-fg disabled:cursor-not-allowed disabled:opacity-50 disabled:file:cursor-not-allowed"
        onChange={e => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = ""; }} />
      <p id="demo-pcap-hint" className="text-xs text-muted">{t.pcap.hint} {t.pcap.neverLive}</p>
      {!isAdmin && <p className="text-xs text-muted">{t.pcap.adminOnly}</p>}
      {tablet && <p className="text-xs text-muted" data-testid="pcap-on-pc">{plainError(locale, "computer_only")}</p>}
    </div>
    {busy && <Notice testId="pcap-busy" live>{t.pcap.analysing}</Notice>}
    {error && <Notice tone="danger" testId="pcap-error" live>{error}</Notice>}
    {result && <AnalysisView t={t} result={result} />}
    {recorded && <RecordedView t={t} recorded={recorded} />}
    <h3 className="soc-metric-label">{t.pcap.catalog}</h3>
    <ul className="grid gap-2" data-testid="recording-list">
      {catalog.recordings.map(r => <RecordingRow key={r.id} t={t} locale={locale} r={r} disabled={!isAdmin || busy} onAnalyse={onRecording} />)}
    </ul>
  </div>;
}

/** Human text for a status reason code; unknown codes fall back to a readable form, never hidden. */
export function reasonText(t: DemoLabels, code: string): string {
  if (code.startsWith("signal_missing:")) return `${t.reasons.signal_missing} ${code.slice("signal_missing:".length)}`;
  if (t.reasons[code]) return t.reasons[code];
  if (t.live.condition[code]) return `${t.live.notOk}: ${t.live.condition[code]}`;
  return code.replaceAll("_", " ");
}

function licenseText(t: DemoLabels, r: Recording): string {
  if (r.license === "project_own") return `${t.licenseOwn} (${r.source.split(" (")[0]})`;
  if (r.license.startsWith("UNB CIC")) return t.licenseCic;
  return r.license;
}

function RecordingRow({ t, locale, r, disabled, onAnalyse }: { t: DemoLabels; locale: Locale; r: Recording; disabled: boolean; onAnalyse: (id: string) => void }) {
  const offline = r.engines.includes("suricata");
  return <li className="soc-system-row flex-wrap" data-testid={`recording-${r.id}`}>
    <div className="min-w-0 space-y-1">
      <p className="text-sm">{r.file} <Chip tone="muted">{r.synthetic ? t.pcap.synthetic : t.pcap.publicDataset}</Chip></p>
      <p className="font-mono text-[11px] text-muted">{t.pcap.sha}: {shortSha(r.sha256)} · {formatBytes(r.size, locale)} · {r.packets} {t.pcap.packets}</p>
      <p className="text-[11px] text-muted">{t.pcap.license}: {licenseText(t, r)}</p>
      {r.distribution === "not_distributed" && <p className="text-[11px] text-muted" data-testid={`not-distributed-${r.id}`}>{t.pcap.notDistributedNote}</p>}
    </div>
    <div className="flex items-center gap-2">
      {r.distribution === "not_distributed" && <Chip tone="muted">{t.pcap.notDistributed}</Chip>}
      <Chip tone={r.available ? "success" : "muted"}>{r.available ? t.pcap.available : t.pcap.missing}</Chip>
      {offline ? <Button disabled={disabled || !r.available} onClick={() => onAnalyse(r.id)} data-testid={`analyse-${r.id}`}>{t.analyse}</Button>
        : <span className="text-[11px] text-muted">{t.pcap.notOffline}</span>}
    </div>
  </li>;
}

function AnalysisView({ t, result }: { t: DemoLabels; result: AnalysisResult }) {
  const eng = Object.entries(result.run.engines);
  return <div className="space-y-3 rounded-lg border border-line p-4" data-testid="analysis-result" data-origin={result.run.origin}>
    <div className="flex flex-wrap items-center gap-2"><h3 className="font-display">{t.pcap.result}</h3>
      <Chip tone="primary">{t.pcap.analysedNow}</Chip>
      <Chip tone={result.publishedToSoc ? "success" : "muted"}>{result.publishedToSoc ? t.pcap.published : t.pcap.notPublished}</Chip></div>
    {result.duplicate && <p className="text-xs text-muted">{t.pcap.duplicate}</p>}
    <p className="font-mono text-xs">{result.displayName} · {t.pcap.sha}: {shortSha(result.sha256)} · {t.pcap.origin}: {t.sources[result.run.origin] ?? result.run.origin} · {result.elapsedMs} ms</p>
    <p className="text-xs text-muted">{eng.map(([n, e]) => `${n} ${e.version ?? "—"}: ${e.status ?? "—"}`).join(" · ")}</p>
    <p className="text-xs">{result.run.events} {t.verified.events} · {Object.entries(result.run.eventKinds).map(([k, v]) => `${k} ${v}`).join(", ")}</p>
    {result.signals.length > 0 && <ul className="text-xs">{result.signals.map(s => <li key={s.id}>{s.detector}.{s.rule} · {s.severity}{s.mitre.length ? ` · ${s.mitre.join(", ")}` : ""}</li>)}</ul>}
    {result.comparison && <p className="text-xs" data-testid="analysis-comparison">{t.pcap.comparison}: {result.comparison.eventKindsMatch ? t.pcap.match : t.pcap.mismatch} / Suricata {result.comparison.suricataLogsMatch ? t.pcap.match : t.pcap.mismatch}</p>}
  </div>;
}

export function RecordedView({ t, recorded }: { t: DemoLabels; recorded: Recorded }) {
  return <div className="space-y-3 rounded-lg border border-warning/40 p-4" data-testid="recorded-fallback">
    <div className="flex flex-wrap items-center gap-2"><h3 className="font-display">{t.pcap.fallback}</h3><Chip tone="warning">{recorded.recordedAt}</Chip></div>
    <p className="text-xs text-muted">{t.pcap.fallbackNote}</p>
    <ul className="space-y-2 text-xs">{Object.entries(recorded.runs).map(([id, r]) => <li key={id}>
      <strong>{id}</strong> · {r.events} {t.verified.events} · {r.signals.length} {t.verified.signals} · {t.pcap.sha}: {shortSha(r.pcapSha256)}
      <span className="block text-muted">{r.signals.map(s => `${s.detector}.${s.rule}`).join(", ") || "—"}</span>
    </li>)}</ul>
  </div>;
}

/* ------------------------------------------------------------------ C. Normal traffic */

function NormalComparison({ t, catalog, recorded }: { t: DemoLabels; catalog: Catalog; recorded: Recorded | null }) {
  const normal = catalog.scenarios.find(s => s.key === "normal");
  const attack = recorded?.runs["detection-scenarios"];
  const base = recorded?.runs["lab-fixture"];
  const udp = recorded?.udpIcmpShadow.total;
  const behavioural = base ? base.signals.filter(s => s.detector !== "ids_signature").length : null;
  return <div className="space-y-4" data-testid="normal-comparison">
    <div className="flex items-center gap-3"><h3 className="font-display">{t.normal.title}</h3>{normal && <StatusChip status={normal.status} t={t} />}</div>
    <div className="grid gap-3 sm:grid-cols-3">
      <Compare label={t.normal.attack} lines={attack ? [`${attack.events} ${t.verified.events}`, `${attack.signals.length} ${t.verified.signals}`] : ["—"]} />
      <Compare label={t.normal.baseline} testId="normal-baseline" lines={base ? [`${base.events} ${t.verified.events}`, `${behavioural} ${t.verified.behavioural}`,
        `${base.signals.length - (behavioural ?? 0)} ${t.verified.canary}`] : ["—"]} />
      <Compare label={t.normal.udp} lines={udp ? [`TN ${udp.tn}`, `FP ${udp.fp}`] : ["—"]} />
    </div>
    <p className="text-xs text-muted">{t.normal.note}</p>
  </div>;
}

function Compare({ label, lines, testId }: { label: string; lines: string[]; testId?: string }) {
  return <div className="rounded-lg border border-line p-4" data-testid={testId}><p className="soc-metric-label">{label}</p>
    {lines.map(l => <p key={l} className="mt-1 font-mono text-sm">{l}</p>)}</div>;
}

/* ------------------------------------------------------------------ D. Live lab */

function LiveLabPanel({ t, health, isAdmin, onChanged }: { t: DemoLabels; health: Health | null; isAdmin: boolean; onChanged: () => void }) {
  const { request } = useSession();
  const [confirming, setConfirming] = useState(false);
  const [agreed, setAgreed] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [starting, setStarting] = useState(false);
  if (!health) return <Notice tone="warning">{t.unavailable}</Notice>;
  const live = health.liveLab;
  const enabled = live.startEnabled && isAdmin;
  const token = (v: unknown) => (isRec(v) && typeof v.token === "string" ? v.token : null);

  async function start() {
    setStarting(true); setMessage(null);
    // Existing Phase 4C APIs, in order; tokens stay in this function's memory only.
    const lab = await request("/api/v1/windows/live/consents", { method: "POST", body: labConsentBody, parse: token });
    const spool = lab.ok ? await request("/api/v1/windows/ids/spool/consents", { method: "POST", body: spoolConsentBody, parse: token }) : lab;
    const res = lab.ok && spool.ok ? await request("/api/v1/windows/ids/spool/start", { method: "POST", parse: ignoreBody,
      body: { interface: labConsentBody.interface, consent: lab.data, spoolConsent: spool.data, requestId: crypto.randomUUID() } }) : spool;
    setStarting(false); setConfirming(false); setAgreed(false);
    setMessage(res.ok ? { tone: "success", text: t.live.started } : { tone: "danger", text: `${t.live.failed}: ${apiFailureCode(res.failure)}` });
    onChanged();
  }

  return <div className="space-y-4" data-testid="live-lab">
    <h3 className="soc-metric-label">{t.live.conditions}</h3>
    <ul data-testid="live-conditions">{live.conditions.map(c => <li key={c.id} className="soc-system-row" data-testid={`condition-${c.id}`} data-ok={c.ok}>
      <span>{t.live.condition[c.id] ?? c.id}</span><Chip tone={c.ok ? "success" : "danger"}>{c.ok ? t.live.ok : t.live.notOk}</Chip>
    </li>)}</ul>
    <Notice tone="warning">{t.live.consent} {t.live.physical}</Notice>
    {!live.startEnabled && <p className="text-xs text-muted" data-testid="live-disabled">{t.live.disabled}</p>}
    <Button variant="primary" disabled={!enabled} onClick={() => setConfirming(true)} data-testid="live-start">{t.live.start}</Button>
    {message && <Notice tone={message.tone} live testId="live-message">{message.text}</Notice>}
    {confirming && <Dialog title={t.live.confirmTitle} onClose={() => setConfirming(false)} testId="live-confirm">
      <label className="flex items-start gap-3 text-sm"><input type="checkbox" checked={agreed} onChange={e => setAgreed(e.target.checked)} data-testid="live-agree" />{t.live.confirmText}</label>
      <div className="mt-5 flex justify-end gap-2">
        <Button onClick={() => setConfirming(false)}>{t.live.cancel}</Button>
        <Button variant="danger" disabled={!agreed} loading={starting} onClick={() => void start()} data-testid="live-confirm-start">{t.live.confirm}</Button>
      </div>
    </Dialog>}
  </div>;
}

/* ------------------------------------------------------------------ E. SOC */

function SocDemo({ t, recorded }: { t: DemoLabels; recorded: Recorded | null }) {
  const links: [string, string][] = [["/telemetry", t.soc.telemetry], ["/detections", t.soc.detections], ["/incidents", t.soc.incidents], ["/admin/audit", t.soc.audit]];
  return <div className="space-y-5" data-testid="soc-demo">
    <ol className="flex flex-wrap items-center gap-2 text-xs" aria-label={t.sections.soc}>
      {t.soc.flow.map((step, i) => <li key={step} className="flex items-center gap-2">
        <span className="rounded-md border border-line-strong px-2.5 py-1.5 font-mono">{step}</span>{i < t.soc.flow.length - 1 && <span aria-hidden className="text-muted">→</span>}
      </li>)}
    </ol>
    <div className="flex flex-wrap gap-2">{links.map(([href, label]) => <Link key={href} href={href} className="rounded-md border border-line-strong px-3 py-1.5 font-mono text-xs uppercase hover:border-primary">{label}</Link>)}</div>
    {recorded && <ul className="grid gap-2 sm:grid-cols-2">{recorded.incidents.map((inc, i) => <li key={i} className="rounded-lg border border-line p-3 text-xs">
      <p className="flex flex-wrap items-center gap-2"><Chip tone={inc.severity === "high" ? "danger" : inc.severity === "medium" ? "warning" : "muted"}>{t.severity[inc.severity] ?? inc.severity}</Chip>
        {inc.mitre.length > 0 && <span className="font-mono text-muted">{inc.mitre.join(", ")}</span>}</p>
      <p className="mt-2 text-sm" data-testid="recorded-incident-title">{(t.lang === "tr" ? inc.titleTr : inc.titleEn) ?? inc.rules.join(", ")}</p>
    </li>)}</ul>}
    <p className="text-xs text-muted">{t.soc.profileNote}</p>
  </div>;
}

/* ------------------------------------------------------------------ G. Health */

/** Optional external recordings absent from this installation (the CIC-IDS2017 excerpts are never distributed). */
function notDistributed(c: { detail?: unknown }): number {
  const detail = c.detail as { notDistributed?: unknown } | undefined;
  return Array.isArray(detail?.notDistributed) ? detail.notDistributed.length : 0;
}

function HealthPanel({ t, health }: { t: DemoLabels; health: Health | null }) {
  if (!health) return <Notice tone="warning">{t.unavailable}</Notice>;
  return <div className="space-y-3" data-testid="demo-health">
    <ul>{health.checks.map(c => <li key={c.id} className="soc-system-row" data-testid={`check-${c.id}`} data-ok={c.ok}>
      <span>{t.health.checks[c.id] ?? c.id}
        {c.optional && notDistributed(c) > 0 && <span className="block text-[11px] text-muted" data-testid="external-note">{t.health.externalNote(notDistributed(c))}</span>}</span>
      <Chip tone={c.optional ? "muted" : c.ok ? "success" : "danger"}>{c.id === "internet" ? t.health.notRequired : c.optional ? t.health.optional : c.ok ? t.health.ok : t.health.notOk}</Chip>
    </li>)}</ul>
    {health.fallbackAvailable && <p className="text-xs text-muted">{t.health.fallbackOn}</p>}
  </div>;
}
