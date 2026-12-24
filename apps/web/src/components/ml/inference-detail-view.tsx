"use client";

import Link from "next/link";
import { useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { formatDateTime, format } from "@/lib/format";
import { isUuid } from "@/lib/incidents";
import { fmtNum, fmtPercent, getInference, isNotFound, type Contribution, type InferenceDetail } from "@/lib/ml";

import { Skeleton } from "../telemetry/shared";
import type { Column } from "../ui/data-table";
import { Chip, Notice } from "../ui/primitives";
import { OutcomeChip } from "./inferences-panel";
import { CardSection, Fact, flowOf, labelFor, LINK_BUTTON, LoadGate, shortHash, useLoad, type MlLabels, MlTable } from "./shared";

function BackLink({ labels }: { labels: MlLabels }) {
  return (
    <Link href="/ml#inferences" className={LINK_BUTTON} data-testid="inference-back" aria-label={labels.inferenceDetail.backAria}>
      <span aria-hidden>←</span> {labels.inferenceDetail.back}
    </Link>
  );
}

function NotFound({ labels }: { labels: MlLabels }) {
  const t = labels.inferenceDetail;
  return (
    <div className="space-y-6" data-testid="inference-state" data-state="not_found">
      <div className="card-surface p-6 sm:p-8" role="status" data-testid="inference-not-found">
        <p className="font-display text-xl font-semibold text-fg">{t.notFoundTitle}</p>
        <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">{t.notFoundBody}</p>
      </div>
      <BackLink labels={labels} />
    </div>
  );
}

const featureText = (v: string | number | boolean | null): string => (v === null ? "—" : String(v));

function inputUnits(feature: string, schema: string, labels: MlLabels): string | undefined {
  if (schema !== "agnobet-flow-v1") return;
  const t = labels.workbench;
  if (feature === "duration_s") return t.seconds;
  if (feature.endsWith("_bytes_per_s")) return t.bytesRate;
  if (feature.startsWith("mean_") && feature.endsWith("_pkt_bytes")) return `${t.bytes}/${t.packets}`;
  if (feature.endsWith("_bytes")) return t.bytes;
  if (feature.endsWith("_pkts")) return t.packets;
  if (feature.endsWith("_share")) return t.share;
  if (["transport", "service", "dst_port_class"].includes(feature)) return t.category;
}

function SignedBar({ value, max }: { value: number; max: number }) {
  const width = max > 0 ? (Math.abs(value) / max) * 100 : 0;
  return <span className="grid h-2 w-full grid-cols-2" aria-hidden>
    <span className="flex justify-end border-r border-line-strong bg-surface-2">
      {value < 0 && <span className="bg-primary" style={{ width: `${width}%` }} />}
    </span>
    <span className="bg-surface-2">
      {value > 0 && <span className="block h-full bg-warning" style={{ width: `${width}%` }} />}
    </span>
  </span>;
}

function Shap({ detail, labels }: { detail: InferenceDetail; labels: MlLabels }) {
  const t = labels.inferenceDetail.shap;
  const e = detail.explanation;
  const max = e ? e.top.reduce((m, c) => Math.max(m, Math.abs(c.contribution)), 0) : 0;
  const columns: Column<Contribution>[] = [
    { key: "feature", header: t.columns.feature, className: "font-mono text-xs", cell: (c) => <span className="break-all" data-testid="shap-feature">{c.feature}</span> },
    { key: "value", header: t.columns.value, className: "font-mono text-xs", cell: (c) => <span className="break-all">
      {featureText(c.value)} {c.value !== null ? inputUnits(c.feature, detail.feature_schema, labels) : null}
    </span> },
    {
      key: "contribution",
      header: t.columns.contribution,
      cell: (c) => (
        <span className="block w-full space-y-1 md:min-w-40">
          <span className="block font-mono text-xs text-fg" data-testid="shap-contribution">
            {c.contribution > 0 ? "+" : ""}
            {c.contribution.toFixed(4)}
          </span>
          <SignedBar value={c.contribution} max={max} />
        </span>
      ),
    },
  ];
  return (
    <CardSection title={t.title} lead={t.lead} testId="inference-shap">
      {e === null || e.top.length === 0 ? (
        <p className="text-sm text-muted" data-testid="inference-shap-none">
          {t.none}
        </p>
      ) : (
        <div className="space-y-3">
          <p className="font-mono text-[11px] text-muted [overflow-wrap:anywhere]">
            {format(t.method, { method: e.method ?? "—", space: e.space ?? "—", base: fmtNum(e.base_value) })}
          </p>
          {e.space === "raw_margin" && <p className="text-sm leading-relaxed text-muted">{labels.workbench.scale}</p>}
          <MlTable columns={columns} rows={[...e.top].sort((a,b) => Math.abs(b.contribution) - Math.abs(a.contribution))} rowKey={(c) => c.feature} rowTestId="shap-row" label={t.title} testId="inference-shap-table" rowAttrs={(c) => ({ "data-feature": c.feature })} />
        </div>
      )}
    </CardSection>
  );
}

function FeatureList({ names, testId, tone }: { names: string[]; testId: string; tone: "warning" | "muted" }) {
  return (
    <ul className="flex flex-wrap gap-1.5" data-testid={testId}>
      {names.map((n) => (
        <li key={n}>
          <Chip tone={tone}>{n}</Chip>
        </li>
      ))}
    </ul>
  );
}

function Detail({ detail, labels }: { detail: InferenceDetail; labels: MlLabels }) {
  const t = labels.inferenceDetail;
  const features = Object.entries(detail.features);
  const featureColumns: Column<[string, string | number | boolean | null]>[] = [
    { key: "feature", header: t.features.columns.feature, className: "font-mono text-xs", cell: ([k]) => <span className="break-all">{k}</span> },
    { key: "value", header: t.features.columns.value, className: "font-mono text-xs", cell: ([, v]) => <span className="break-all">{featureText(v)}</span> },
  ];
  const abstained = detail.outcome !== "scored";
  return (
    <div className="space-y-6" data-testid="inference-state" data-state="ready" data-outcome={detail.outcome}>
      <BackLink labels={labels} />

      <header className="card-surface p-5 sm:p-6" data-testid="inference-header">
        <div className="flex flex-wrap items-center gap-2">
          <OutcomeChip outcome={detail.outcome} labels={labels} />
          {detail.above_threshold !== null && (
            <Chip tone={detail.above_threshold ? "warning" : "muted"} testId="inference-threshold" data={String(detail.above_threshold)}>
              {detail.above_threshold ? labels.inferences.aboveYes : labels.inferences.aboveNo}
            </Chip>
          )}
          {detail.is_synthetic && <Chip tone="muted">{labels.labBadge}</Chip>}
        </div>
        <h2 className="mt-4 font-mono text-xl leading-snug font-semibold break-all text-fg sm:text-2xl" data-testid="inference-flow">
          {flowOf(detail)}
        </h2>
        <dl className="mt-6 grid gap-x-6 gap-y-4 border-t border-line pt-5 sm:grid-cols-2 lg:grid-cols-4" aria-label={t.summary}>
          <Fact label={detail.calibrated ? labels.workbench.calibratedProbability : t.facts.probability} testId="inference-probability">
            {fmtPercent(detail.probability, 2)}
          </Fact>
          <Fact label={detail.explanation?.space === "raw_margin" ? labels.workbench.rawMargin : t.facts.rawScore}>{fmtNum(detail.raw_score)}</Fact>
          <Fact label={t.facts.calibrated}>{detail.calibrated ? labels.yes : labels.no}</Fact>
          <Fact label={t.facts.model}>{detail.model_id}</Fact>
          <Fact label={labels.workbench.modelVersion} testId="inference-model-version">{detail.model_version ?? labels.none}</Fact>
          <Fact label={t.facts.observed}>
            <span className="font-mono text-xs">{formatDateTime(detail.observed_at)}</span>
          </Fact>
          <Fact label={t.facts.inferred}>
            <span className="font-mono text-xs">{formatDateTime(detail.inferred_at)}</span>
          </Fact>
          <Fact label={t.facts.origin}>{labels.origins[detail.origin]}</Fact>
          <Fact label={t.facts.schema}>{detail.feature_schema}</Fact>
          <Fact label={t.facts.artifact}>
            <span className="font-mono text-xs" title={detail.model_artifact_sha256}>
              {shortHash(detail.model_artifact_sha256, 20)}
            </span>
          </Fact>
        </dl>
        {(detail.model_version || detail.observation_linked) && <nav className="mt-5 flex flex-wrap gap-3" aria-label={labels.workbench.records}>
          {detail.observation_linked && <Link href={`/telemetry?event=${encodeURIComponent(detail.observation_id)}`} className={LINK_BUTTON} data-testid="inference-source-link">{labels.workbench.source}</Link>}
          {detail.model_version && <Link href={`/ml/models/${encodeURIComponent(detail.model_id)}`} className={LINK_BUTTON} data-testid="inference-model-link">{labels.workbench.model}</Link>}
        </nav>}
      </header>

      <Notice tone="info" testId="inference-not-verdict" live={false}>
        {t.notVerdict}
      </Notice>

      {(abstained || detail.reason || detail.missing_features.length > 0 || detail.ood_features.length > 0) && (
        <CardSection title={t.abstention.title} lead={abstained ? t.abstention.lead : undefined} testId="inference-abstention">
          <div className="space-y-4">
            {detail.reason && (
              <p className="text-sm text-fg" data-testid="inference-reason" data-code={detail.reason}>
                {labelFor(labels.reasons, detail.reason, labels.unknownValue)}
              </p>
            )}
            <div>
              <p className="mb-1.5 font-mono text-[10px] tracking-widest text-muted uppercase">{t.missingTitle}</p>
              {detail.missing_features.length === 0 ? <p className="text-sm text-muted">{t.abstention.none}</p> : <FeatureList names={detail.missing_features} testId="inference-missing" tone="warning" />}
            </div>
            <div>
              <p className="mb-1.5 font-mono text-[10px] tracking-widest text-muted uppercase">{t.oodTitle}</p>
              {detail.ood_features.length === 0 ? <p className="text-sm text-muted">{t.abstention.none}</p> : <FeatureList names={detail.ood_features} testId="inference-ood" tone="warning" />}
            </div>
          </div>
        </CardSection>
      )}

      <Shap detail={detail} labels={labels} />

      <CardSection title={t.features.title} testId="inference-features">
        {features.length === 0 ? (
          <p className="text-sm text-muted">{t.features.none}</p>
        ) : (
          <MlTable columns={featureColumns} rows={features} rowKey={([k]) => k} rowTestId="feature-row" label={t.features.title} testId="inference-features-table" />
        )}
      </CardSection>
    </div>
  );
}

export function InferenceDetailView({ id, labels }: { id: string; labels: MlLabels }) {
  const { request } = useSession();
  const [retry, setRetry] = useState(0);
  const valid = isUuid(id);
  const load = useLoad<InferenceDetail>(
    async (signal) => (valid ? getInference(request, id, signal) : { ok: false, failure: { kind: "api", status: 404, code: "not_found", retryAfter: null, fields: [] } }),
    [request, id, retry],
  );

  if (load.status === "loading") {
    return (
      <div role="status" data-testid="inference-state" data-state="loading" className="space-y-3">
        <p className="sr-only">{labels.inferenceDetail.loading}</p>
        <Skeleton className="h-40" />
        <Skeleton className="h-32" />
      </div>
    );
  }
  if (load.status === "error" && isNotFound(load.failure)) return <NotFound labels={labels} />;
  return (
    <div className="space-y-6">
      <LoadGate prefix="inference" load={load} labels={labels} onRetry={() => setRetry((n) => n + 1)} loadingLabel={labels.inferenceDetail.loading}>
        {(d) => <Detail detail={d} labels={labels} />}
      </LoadGate>
      {load.status === "error" && <BackLink labels={labels} />}
    </div>
  );
}
