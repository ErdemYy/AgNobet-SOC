"use client";

import { ReplayPanel } from "./replay-panel";
import { CapabilityBadge, eventCapability } from "./capability-badge";

import { useEffect, useState, type ReactNode } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Button, CONTROL, Notice } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { windowsLiveLabels, windowsState, windowsStates } from "@/i18n/windows-live";
import { apiFailureCode } from "@/lib/api";
import { plainError } from "@/lib/error-messages";
import { formatDateTime } from "@/lib/format";
import { isRec } from "@/lib/validate";

const PATH = "/api/v1/windows/models";
type Row = Record<string, number | null>;
type Metrics = {
  rows: number; roc_auc: number | null; pr_auc: number | null; fpr: number;
  accuracy?: number; balanced_accuracy?: number | null; macro_f1?: number | null; brier_score?: number;
  confusion: {tn: number; fp: number; fn: number; tp: number};
  per_class: Record<string, {precision: number; recall: number; f1: number; support: number}>;
};
type LabelledReplay = {
  id: string; time: string; case: string; source: string; schema: string; model: string; modelSha256: string;
  testSha256: string; fixtureSha256: string; datasetLabel: string; expected: string; observed: string;
  probability: number; calibration: string; threshold: number; elapsedMs: number; passed: boolean;
};
type VerifiedModel = {
  id: string; integrity: "verified"; type: string; format: string; version: string; source: string;
  verifiedAt: string; trainedAt: string; artifact: string; files: Record<string, string>; threshold: number;
  training: {best_iteration: number; train_seconds: number; cpu_count: number; params: Record<string, number | boolean | string>};
  dataset: {manifest_sha256: string; files: Record<string, string>; splits: Record<string, {rows: number; attack: number; benign: number}>};
  evaluation: Metrics; explanations: {rows: number; mean_abs_shap: Record<string, number>};
  recomputed?: {split_protocol: string; full: Metrics; unique_unseen_features: Metrics; test_rows_seen_in_any_fit_split: number;
    labelled_replays?: LabelledReplay[];
    label_binary_outcomes?: Record<string, {support: number; observedAttack: number; observedBenign: number; binaryCorrect: number}>};
};
type Worker = {state: string; recent: {status: string; stage: string; time: string}[]};
type Catalog = {
  schema: string; runtime: string; classes: string[]; examples: Record<string, Row>; categories: Record<string, string[]>;
  models: (VerifiedModel | {id: string; integrity: "UNVERIFIED"; error: string})[];
  worker?: Worker;
};
type Prediction = {
  id: string; time: string; model: string; version: string; schema: string; modelSha256: string; artifactSha256: string;
  sample: string; source: string; elapsedMs: number; probability: number; rawMargin: number; threshold: number; prediction: string;
  explanation: {method: string; base: number; top: {feature: string; value: number}[]};
  workerMs?: number; cacheHit?: boolean;
  socEvent?: unknown;
  validation?: {fixtureSha256: string; expected: string; observed: string; expectedProbability: number; passed: boolean};
};
const parseCatalog = (raw: unknown) => isRec(raw) && raw.schema === "agnobet-flow-v1" && Array.isArray(raw.models) &&
  isRec(raw.examples) && Array.isArray(raw.classes) && isRec(raw.categories) ? raw as unknown as Catalog : null;
const parseEvidence = (raw: unknown) => isRec(raw) && raw.source === "synthetic_feature_fixture" &&
  typeof raw.probability === "number" && isRec(raw.explanation) && Array.isArray(raw.explanation.top) ? raw as unknown as Prediction : null;
const parseHistory = (raw: unknown) => isRec(raw) && Array.isArray(raw.items) ? raw.items.flatMap(item => parseEvidence(item) ?? []) : null;
const parseWorker = (raw: unknown) => isRec(raw) && typeof raw.state === "string" && Array.isArray(raw.recent)
  ? raw as unknown as Worker : null;

export function ModelLab({locale}: {locale: Locale}) {
  const { request } = useSession();
  const labels = windowsLiveLabels[locale], t = labels.lab;
  const [data, setData] = useState<Catalog | null>(null);
  const [error, setError] = useState("");
  const [modelId, setModelId] = useState("");
  const [sample, setSample] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Prediction | null>(null);
  const [history, setHistory] = useState<Prediction[]>([]);
  const [worker, setWorker] = useState<Worker | null>(null);
  const l = locale === "tr";
  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    void request(PATH, {parse: parseCatalog, signal}).then(res => {
      if (signal.aborted) return;
      if (!res.ok) { setError(apiFailureCode(res.failure)); return; }
      setData(res.data);
      setWorker(res.data.worker ?? null);
      setModelId(res.data.models.find(m => m.integrity === "verified")?.id ?? "");
      setSample(Object.keys(res.data.examples)[0] ?? "");
    });
    void request(`${PATH}/evidence`, {parse: parseHistory, signal}).then(res => {
      if (!signal.aborted && res.ok) setHistory(res.data);
    });
    return () => controller.abort();
  }, [request]);

  useEffect(() => {
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      if (!document.hidden) {
        const res = await request(`${PATH}/runtime`, {parse: parseWorker, signal: stop.signal});
        if (stop.signal.aborted) return;
        if (res.ok) setWorker(res.data);
      }
      timer = setTimeout(() => void refresh(), 3000);
    }
    void refresh();
    return () => {stop.abort(); clearTimeout(timer);};
  }, [request]);

  async function infer() {
    if (!data) return;
    setError("");
    setBusy(true);
    setResult(null);
    try {
      const res = await request(`${PATH}/infer`, {method: "POST", parse: parseEvidence,
        body: {model: modelId, schema: data.schema, sample}});
      if (res.ok) {
        setResult(res.data);
        setHistory(previous => [res.data, ...previous].slice(0, 32));
      } else setError(apiFailureCode(res.failure));
    } finally {
      setBusy(false);
    }
  }

  const model = data?.models.find((row): row is VerifiedModel => row.id === modelId && row.integrity === "verified");
  const n = (v: number | null) => v === null ? labels.unknown : v.toLocaleString(locale, {maximumFractionDigits: 6});
  const className = (value: string) => value === "attack" ? (l ? "attack · Belirsiz saldırı türü" : "attack · Unknown category") : value;
  const workerLabel = worker?.state === "ready" ? (l ? "Model işçisi hazır" : "Model worker ready")
    : worker?.state === "running" ? (l ? "Tahmin çalışıyor" : "Inference running")
      : worker ? windowsState(locale, worker.state) : labels.loading;
  return <div className="mt-6 space-y-6">
    <Notice tone="warning" live={false}>{t.blocked}</Notice>
    {error && <Notice tone="warning">{plainError(locale, error, windowsStates(locale))}</Notice>}
    {!data && !error && <p role="status">{labels.loading}</p>}
    {data && <>
      <Panel title={t.registry}>
        <div className="grid gap-4 md:grid-cols-2">
          {data.models.map(row => <article key={row.id} className="min-w-0 rounded-md border border-line p-4">
            <h3 className="font-mono text-sm text-fg">{row.id}</h3>
            {row.integrity === "verified" ? <>
              <p className="mt-2 text-sm text-muted">{row.type} · {row.format} · {row.version}</p>
              <p className="mt-1 text-sm text-success">{t.verified}</p>
              <dl className="mt-2 text-sm">
                <Detail label={t.verifiedAt}><time dateTime={row.verifiedAt}>{formatDateTime(row.verifiedAt)}</time></Detail>
                <Detail label={t.readiness}>{t.runtimeReady}</Detail>
                <Detail label={t.hash}>{row.artifact}</Detail>
              </dl>
              <details className="mt-3 text-sm"><summary>{t.modelHash} · 4 {locale === "tr" ? "dosya" : "files"}</summary>
                <dl>{Object.entries(row.files).map(([key, sha]) => <Detail key={key} label={`models/${row.id}/${key}`}>{sha}</Detail>)}</dl>
              </details>
            </> : <><p className="text-warning"><span data-code={row.integrity}>{locale === "tr" ? "Doğrulanmadı" : "Unverified"}</span> · {windowsState(locale, row.error)}</p><p>{t.unavailableTraining}</p></>}
          </article>)}
        </div>
        <dl className="mt-4 text-sm">
          <Detail label={t.schema}>{data.schema}</Detail><Detail label={t.classes}>{data.classes.join(" / ")}</Detail>
          <Detail label={t.runtime}>{data.runtime}</Detail>
          {worker && <Detail label={t.readiness}><span data-testid="model-worker-state">{workerLabel}</span></Detail>}
        </dl>
        {!!worker?.recent.length && <details className="mt-3 text-sm"><summary>{l ? "Son çalışma zamanı durumları" : "Recent runtime states"}</summary>
          <ul>{worker.recent.map((event, index) => <li className="break-words font-mono text-xs" key={`${event.time}-${index}`}>
            {formatDateTime(event.time)} · {windowsState(locale, event.status)} · {event.stage}
          </li>)}</ul>
        </details>}
      </Panel>
      {/* Accuracy first: the measured evaluation of the selected model. */}
      {model && <>
        <Panel title={t.evaluation}>
          <p className="text-sm text-muted">{model.recomputed ? t.recomputed : t.historical} · {t.fitSource} · {model.source}</p>
          <dl className="mt-3 text-sm">
            <Detail label={t.testHash}>{model.dataset.files.test}</Detail>
            <Detail label={t.modelHash}>{model.files["model.txt"]}</Detail>
            <Detail label={t.threshold}>{n(model.threshold)}</Detail>
            {model.recomputed && <Detail label={t.overlap}>{n(model.recomputed.test_rows_seen_in_any_fit_split)}</Detail>}
          </dl>
          {model.recomputed && <p className="mt-2 text-xs text-muted">{model.recomputed.split_protocol} · {t.featureAudit}</p>}
          <Evaluation title={t.full} metrics={model.recomputed?.full ?? model.evaluation} locale={locale} />
          {model.recomputed && <Evaluation title={t.clean} metrics={model.recomputed.unique_unseen_features} locale={locale} />}
          <details className="mt-4 text-sm"><summary>{t.importance} · {n(model.explanations.rows)}</summary>
            <dl>{Object.entries(model.explanations.mean_abs_shap).sort((a, b) => b[1] - a[1]).map(([key, v]) =>
              <Detail key={key} code label={key}>{n(v)}</Detail>)}</dl>
          </details>
        </Panel>
      </>}
      {/* Trying a model on a synthetic sample, the validation lab and training evidence: folded away. */}
      <details className="soc-panel card-surface" data-testid="model-lab-tools">
        <summary className="cursor-pointer font-medium">{t.tools}</summary>
        <div className="mt-4 space-y-6">
      <ReplayPanel locale={locale} />
      <Panel title={t.inference}>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm">{t.model}<select className={CONTROL} value={modelId} disabled={busy}
            onChange={e => {setModelId(e.target.value); setResult(null);}}>
            {data.models.map(row => <option value={row.id} key={row.id} disabled={row.integrity !== "verified"}>{row.id}</option>)}
          </select></label>
          <label className="text-sm">{t.sample}<select className={CONTROL} value={sample} disabled={busy}
            onChange={e => {setSample(e.target.value); setResult(null);}}>
            {Object.keys(data.examples).map(key => <option key={key} value={key}>{t.fixture} · {key}</option>)}
          </select></label>
        </div>
        {data.examples[sample] && <details className="mt-4 text-sm" open><summary>{t.preview} · {data.schema}</summary>
          <dl className="mt-2 grid gap-x-5 sm:grid-cols-2">{Object.entries(data.examples[sample]).map(([key, value]) =>
            <Detail key={key} code label={key}>{value !== null && data.categories[key] ? data.categories[key][value] : n(value)}</Detail>)}</dl>
        </details>}
        <Button variant="primary" className="mt-4" loading={busy} disabled={!model || !sample} onClick={() => void infer()}>{t.inference}</Button>
        {result && <div className="mt-5 space-y-3" data-testid="model-result">
          <CapabilityBadge value={eventCapability(result.socEvent)} locale={locale} />
          <Notice tone="info">{t.research} {t.saved}</Notice>
          <dl className="text-sm">
            <Detail label={t.label}><strong>{className(result.prediction)}</strong></Detail>
            <Detail label={t.provenance}>{t.fixture} · {result.sample}</Detail>
            <Detail label={t.score}>{n(result.probability)}</Detail>
            <Detail label={t.margin}>{n(result.rawMargin)}</Detail>
            <Detail label={t.threshold}>{n(result.threshold)}</Detail>
            <Detail label={t.time}>{formatDateTime(result.time)}</Detail>
            <Detail label={t.latency}>{n(result.elapsedMs)} ms</Detail>
            {result.workerMs !== undefined && <Detail label={l ? "Yerel işlem süresi" : "Local worker elapsed"}>
              {n(result.workerMs)} ms · {result.cacheHit ? (l ? "önbellekten" : "cached") : (l ? "ilk model yükleme" : "model loaded")}
            </Detail>}
            <Detail label={t.model}>{result.model} · {result.version}</Detail>
            <Detail label={t.modelHash}>{result.modelSha256}</Detail>
            <Detail label={t.evidence}>{result.id}</Detail>
          </dl>
          <h3 className="text-base font-semibold">{t.explanation} · {result.explanation.method}</h3>
          <dl className="text-sm"><Detail label={locale === "tr" ? "Ham marj taban değeri" : "Raw-margin base value"}>{n(result.explanation.base)}</Detail>
            {result.explanation.top.map(entry => <Detail key={entry.feature} code label={entry.feature}>{t.contribution} {n(entry.value)}</Detail>)}</dl>
        </div>}
      </Panel>
      <Panel title={l ? "Tehdit Doğrulama Denemesi" : "Threat Validation Lab"}>
        <p className="text-sm text-muted">{l
          ? "Yukarıdaki model ve örnek seçimiyle aynı tahmini yeniden çalıştırın. Sentetik regresyon sonucu model davranışını sınar. Ocak test tablosundaki saldırı ailesi, veri setinin etiketidir."
          : "Repeat the prediction using the model and sample selected above. The synthetic regression verifies model behavior. Attack families in the January table are dataset labels."}</p>
        <Button className="mt-3" disabled={!model || !sample} loading={busy} onClick={() => void infer()}>
          {l ? "Doğrulamayı Çalıştır" : "Run validation"}
        </Button>
        {result?.validation && <dl className="mt-3 text-sm" data-testid="threat-validation-result">
          <Detail label={l ? "Sonuç" : "Result"}>{result.validation.passed ? "PASS" : "FAIL"}</Detail>
          <Detail label={l ? "Beklenen model sınıfı" : "Expected model class"}>{className(result.validation.expected)}</Detail>
          <Detail label={l ? "Gözlenen model sınıfı" : "Observed model class"}>{className(result.validation.observed)}</Detail>
          <Detail label={t.score}>{n(result.probability)}</Detail>
          <Detail label={t.evidence}>{result.id}</Detail>
          <Detail label={t.modelHash}>{result.modelSha256}</Detail>
          <Detail label="Fixture SHA-256">{result.validation.fixtureSha256}</Detail>
        </dl>}
        {model?.recomputed?.labelled_replays?.length ? <div className="mt-4" data-testid="threat-labelled-replays">
          <h3 className="font-semibold">{l ? "Etiketli test koşusunun kanıtları" : "Labelled test run evidence"}</h3>
          <p className="text-sm text-muted">{l
            ? "UNSW-NB15 Ocak testinden sürüm doğrulamasında tek tek puanlanan kayıtlar."
            : "Individual UNSW-NB15 January holdout records scored during release verification."}</p>
          {model.recomputed.labelled_replays.map(row => <details className="mt-2 text-sm" key={row.id}>
            <summary className="cursor-pointer break-words">
              {row.case === "negative_control" ? (l ? "Negatif kontrol" : "Negative control") : row.datasetLabel}
              {" · "}{row.expected} → {row.observed} · {row.passed ? "PASS" : "FAIL"}
            </summary>
            <dl className="mt-2">
              <Detail label={t.provenance}>UNSW-NB15 · {row.datasetLabel} · {row.schema}</Detail>
              <Detail label={t.time}>{formatDateTime(row.time)}</Detail>
              <Detail label={t.model}>{row.model}</Detail>
              <Detail label={t.score}>{n(row.probability)} · {row.calibration}</Detail>
              <Detail label={t.threshold}>{n(row.threshold)}</Detail>
              <Detail label={t.latency}>{n(row.elapsedMs)} ms</Detail>
              <Detail label={t.modelHash}>{row.modelSha256}</Detail>
              <Detail label={t.testHash}>{row.testSha256}</Detail>
              <Detail label="Fixture SHA-256">{row.fixtureSha256}</Detail>
              <Detail label={t.evidence}>{row.id}</Detail>
            </dl>
          </details>)}
        </div> : null}
        {model?.recomputed?.label_binary_outcomes && <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm" data-testid="threat-label-outcomes">
            <caption className="text-left text-muted">{l ? "Etiketli Ocak verisi · ikili model çıktısı" : "Labelled January data · binary model output"}</caption>
            <thead><tr>{[l ? "Veri etiketi" : "Dataset label", t.count, "benign", "attack", l ? "İkili eşleşme" : "Binary matches"].map(label =>
              <th className="px-2 py-2" key={label}>{label}</th>)}</tr></thead>
            <tbody>{Object.entries(model.recomputed.label_binary_outcomes).map(([name, row]) =>
              <tr key={name} className="border-t border-line"><th className="px-2 py-1">{name === "none" ? "benign" : name}</th>
                {[row.support, row.observedBenign, row.observedAttack, row.binaryCorrect].map((v, index) =>
                  <td className="px-2 py-1" key={index}>{n(v)}</td>)}</tr>)}</tbody>
          </table>
        </div>}
        <p className="mt-3 text-sm text-warning">{l ? "DDoS sınıflandırması engelli · doğrulanmış DDoS etiketi veya modeli bulunmuyor."
          : "DDoS classification blocked · no verified DDoS label or model."}</p>
      </Panel>
      {model && <>
        <Panel title={t.training}>
          <p className="text-sm text-muted">{t.trainingPartial}</p>
          <dl className="mt-3 text-sm">
            <Detail label={t.provenance}>{t.fitSource} · {model.source}</Detail>
            <Detail label={t.date}>{model.trainedAt}</Detail>
            <Detail label={t.iterations}>{n(model.training.best_iteration)}</Detail>
            <Detail label={t.duration}>{n(model.training.train_seconds)} s</Detail>
            <Detail label="CPU">{n(model.training.cpu_count)} {locale === "tr" ? "mantıksal işlemci" : "logical CPUs"}</Detail>
            <Detail label="Dataset manifest SHA-256">{model.dataset.manifest_sha256}</Detail>
            <Detail label={t.hash}>{model.artifact}</Detail>
          </dl>
          <h3 className="mt-4 text-sm font-semibold">{t.split}</h3>
          <dl className="text-sm">{Object.entries(model.dataset.splits).map(([split, s]) =>
            <Detail key={split} label={split}>{n(s.rows)} · benign {n(s.benign)} · attack {n(s.attack)}</Detail>)}</dl>
          <details className="mt-4 text-sm"><summary>{t.params}</summary>
            <dl>{Object.entries(model.training.params).map(([key, v]) => <Detail key={key} code label={key}>{String(v)}</Detail>)}</dl>
          </details>
        </Panel>
      </>}
      {history.length > 0 && <Panel title={t.history}>
        <ul className="text-sm">{history.slice(0, 10).map(row => <li key={row.id} className="soc-system-row flex-wrap">
          <CapabilityBadge value={eventCapability(row.socEvent)} locale={locale} />
          <span className="break-all font-mono">{formatDateTime(row.time)} · {row.model} · {row.sample}</span>
          <span>{row.prediction} · {n(row.probability)}</span>
        </li>)}</ul>
      </Panel>}
        </div>
      </details>
    </>}
  </div>;
}

function Panel({title, children}: {title: string; children: ReactNode}) {
  return <section className="soc-panel card-surface"><div className="soc-panel-heading"><h2>{title}</h2></div>{children}</section>;
}

/** `code`: the label is a dataset column or a training setting, the name that a reader looks up. */
function Detail({label, code, children}: {label: string; code?: boolean; children: ReactNode}) {
  return <div className="soc-system-row flex-wrap"><dt className="break-all">{code ? <code>{label}</code> : label}</dt><dd className="min-w-0 break-all font-mono">{children}</dd></div>;
}

function Evaluation({title, metrics, locale}: {title: string; metrics: Metrics; locale: Locale}) {
  const labels = windowsLiveLabels[locale], t = labels.lab;
  const n = (v: number | null) => v === null ? labels.unknown : v.toLocaleString(locale, {maximumFractionDigits: 6});
  return <div className="mt-4 rounded-md border border-line p-3">
    <h3 className="text-sm font-semibold">{title}</h3>
    <dl className="mt-1 grid gap-x-5 text-sm sm:grid-cols-2">
      <Detail label={t.count}>{n(metrics.rows)}</Detail><Detail label={t.roc}>{n(metrics.roc_auc)}</Detail>
      <Detail label={t.pr}>{n(metrics.pr_auc)}</Detail><Detail label={t.fpr}>{n(metrics.fpr)}</Detail>
      {metrics.accuracy !== undefined && <Detail label={locale === "tr" ? "Doğruluk" : "Accuracy"}>{n(metrics.accuracy)}</Detail>}
      {metrics.balanced_accuracy !== undefined && <Detail label={locale === "tr" ? "Dengeli doğruluk" : "Balanced accuracy"}>{n(metrics.balanced_accuracy)}</Detail>}
      {metrics.macro_f1 !== undefined && <Detail label="Macro F1">{n(metrics.macro_f1)}</Detail>}
      {metrics.brier_score !== undefined && <Detail label={locale === "tr" ? "Brier skoru" : "Brier score"}>{n(metrics.brier_score)}</Detail>}
    </dl>
    <div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm">
      <caption className="text-left text-muted">{t.matrix}</caption>
      <thead><tr><th>{locale === "tr" ? "Gerçek / tahmin" : "Actual / predicted"}</th><th>benign</th><th>attack</th></tr></thead>
      <tbody><tr><th>benign</th><td>{n(metrics.confusion.tn)}</td><td>{n(metrics.confusion.fp)}</td></tr>
        <tr><th>attack</th><td>{n(metrics.confusion.fn)}</td><td>{n(metrics.confusion.tp)}</td></tr></tbody>
    </table></div>
    <div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm">
      <thead><tr>{[t.label, t.precision, t.recall, "F1", t.count].map(label => <th className="pr-2" key={label}>{label}</th>)}</tr></thead>
      <tbody>{Object.entries(metrics.per_class).map(([key, c]) => <tr key={key}>
        <th>{key}</th><td>{n(c.precision)}</td><td>{n(c.recall)}</td><td>{n(c.f1)}</td><td>{n(c.support)}</td>
      </tr>)}</tbody>
    </table></div>
  </div>;
}
