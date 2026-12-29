"use client";

import Link from "next/link";
import { useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { formatDateTime } from "@/lib/format";
import { getModel, isModelId, isNotFound, limitationsOf, listEvaluations, type EvaluationItem, type ModelDetail } from "@/lib/ml";

import { Skeleton } from "../telemetry/shared";
import { Chip, Notice } from "../ui/primitives";
import { ModelActions } from "./model-actions";
import { parityTone } from "./models-panel";
import {
  BaselinesSection,
  BlockersSection,
  CalibrationSection,
  CategoriesSection,
  ConfusionSection,
  EventsSection,
  GatesSection,
  MetricsSection,
  ShapSection,
} from "./model-sections";
import { CardSection, Fact, labelFor, LINK_BUTTON, LoadGate, ModelStatusChip, shortHash, useLoad, type MlLabels } from "./shared";

function BackLink({ labels }: { labels: MlLabels }) {
  return (
    <Link href="/ml#models" className={LINK_BUTTON} data-testid="model-back" aria-label={labels.detail.backAria}>
      <span aria-hidden>←</span> {labels.detail.back}
    </Link>
  );
}

function NotFound({ labels }: { labels: MlLabels }) {
  const t = labels.detail;
  return (
    <div className="space-y-6" data-testid="model-state" data-state="not_found">
      <div className="card-surface p-6 sm:p-8" role="status" data-testid="model-not-found">
        <p className="font-display text-xl font-semibold text-fg">{t.notFoundTitle}</p>
        <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">{t.notFoundBody}</p>
      </div>
      <BackLink labels={labels} />
    </div>
  );
}

function Evaluations({ id, labels }: { id: string; labels: MlLabels }) {
  const { request } = useSession();
  const [retry, setRetry] = useState(0);
  const evals = useLoad<EvaluationItem[]>((s) => listEvaluations(request, id, s), [request, id, retry]);
  return (
    <LoadGate prefix="model-evals" load={evals} labels={labels} onRetry={() => setRetry((n) => n + 1)} loadingLabel={labels.detail.loading} rows={2}>
      {(items) =>
        items.length === 0 ? (
          <Notice tone="info" testId="model-evals-empty" live={false}>
            {labels.detail.evaluationsEmpty}
          </Notice>
        ) : (
          <div className="space-y-6" data-testid="model-evals" data-state="ready">
            <ul className="flex flex-wrap gap-3 text-xs text-muted" aria-label={labels.workbench.splitDate}>
              {items.map(item => <li key={item.split}>{item.split} · {formatDateTime(item.created_at)}</li>)}
            </ul>
            <ConfusionSection evals={items} labels={labels} />
            <CalibrationSection evals={items} labels={labels} />
            <BaselinesSection evals={items} labels={labels} />
            <CategoriesSection evals={items} labels={labels} />
          </div>
        )
      }
    </LoadGate>
  );
}

function Detail({ model, labels, locale, onChanged }: { model: ModelDetail; labels: MlLabels; locale: string; onChanged: () => void }) {
  const t = labels.detail;
  return (
    <div className="space-y-6" data-testid="model-state" data-state="ready" data-status={model.status} data-version={model.version_lock}>
      <BackLink labels={labels} />

      <header className="card-surface p-5 sm:p-6" data-testid="model-header">
        <div className="flex flex-wrap items-center gap-2">
          <ModelStatusChip status={model.status} labels={labels} />
          <Chip tone={model.research_only ? "muted" : "success"} testId="model-research" data={String(model.research_only)}>
            {model.research_only ? labels.modelsPanel.researchOnly : labels.modelsPanel.operational}
          </Chip>
          <Chip tone={parityTone(model.parity_status)} testId="model-parity" data={model.parity_status ?? "unknown"}>
            {t.facts.parity}: {labelFor(labels.parity, model.parity_status ?? "unknown", labels.unknownValue)}
          </Chip>
        </div>
        <h2 className="mt-4 font-mono text-xl leading-snug font-semibold break-all text-fg sm:text-2xl" data-testid="model-title">
          {model.id}
        </h2>
        <p className="mt-1 text-sm text-muted [overflow-wrap:anywhere]">{model.name}</p>

        <dl className="mt-6 grid gap-x-6 gap-y-4 border-t border-line pt-5 sm:grid-cols-2 lg:grid-cols-4">
          <Fact label={t.facts.dataset}>
            {model.dataset_source === "bro" || model.dataset_source === "csv" ? `UNSW-NB15 · ${model.dataset_source}` : model.dataset_source ?? labels.none}
          </Fact>
          <Fact label={t.facts.schema}>{model.feature_schema}</Fact>
          <Fact label={labels.workbench.modelVersion}>{model.version}</Fact>
          {model.artifact_files?.["model.txt"] && <Fact label={labels.workbench.algorithm}>LightGBM</Fact>}
          <Fact label={t.facts.version}>{model.config_version}</Fact>
          <Fact label={t.facts.calibration}>{model.calibration_method ?? "—"}</Fact>
          <Fact label={t.facts.trained}>
            <span className="font-mono text-xs">{formatDateTime(model.trained_at)}</span>
          </Fact>
          <Fact label={t.facts.registered}>
            <span className="font-mono text-xs">{formatDateTime(model.registered_at)}</span>
          </Fact>
          <Fact label={t.facts.activated}>
            <span className="font-mono text-xs">{model.activated_at ? formatDateTime(model.activated_at) : "—"}</span>
          </Fact>
          <Fact label={t.facts.versionLock}>{model.version_lock}</Fact>
          <Fact label={t.facts.artifact}>
            <span className="font-mono text-xs" title={model.artifact_sha256}>
              {shortHash(model.artifact_sha256, 20)}
            </span>
          </Fact>
          <Fact label={labels.workbench.integrity} testId="model-integrity">
            {model.artifact_verified === true ? labels.workbench.verified : model.artifact_verified === false ? labels.workbench.failed : labels.workbench.unknown}
          </Fact>
          <Fact label={t.facts.datasetSha}>
            <span className="font-mono text-xs" title={model.dataset_sha256}>
              {shortHash(model.dataset_sha256, 20)}
            </span>
          </Fact>
          {model.status_reason && (
            <Fact label={t.facts.statusReason} testId="model-status-reason">
              {model.status_reason}
            </Fact>
          )}
        </dl>
        {model.has_visible_inferences && <Link href={`/ml?model=${encodeURIComponent(model.id)}#inferences`} className={`mt-5 ${LINK_BUTTON}`} data-testid="model-inferences-link">{labels.workbench.inferences}</Link>}
      </header>

      <CardSection title={labels.workbench.features} testId="model-recorded-features">
        {model.mean_abs_shap.length ? <ul className="flex flex-wrap gap-2">
          {model.mean_abs_shap.map(({ feature }) => <li key={feature}><Chip tone="muted">{feature}</Chip></li>)}
        </ul> : <p className="text-sm text-muted">{labels.workbench.featureUnavailable}</p>}
      </CardSection>
      <p className="text-sm font-medium text-fg">{labels.workbench.history}</p>
      <MetricsSection model={model} labels={labels} />
      <Evaluations id={model.id} labels={labels} />
      <GatesSection model={model} labels={labels} />
      <ShapSection model={model} labels={labels} />
      <BlockersSection model={model} labels={labels} />
      <ModelActions model={model} labels={labels} onChanged={onChanged} />
      <EventsSection model={model} labels={labels} />

      <CardSection title={t.limitations} testId="model-limitations">
        <ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed text-muted">
          {limitationsOf(model.limitations, locale).map((text, i) => (
            <li key={i}>{text}</li>
          ))}
        </ul>
      </CardSection>

      <Notice tone="warning" testId="model-research-banner" live={false}>
        {labels.researchBanner}
      </Notice>
    </div>
  );
}

export function ModelDetailView({ id, labels, locale }: { id: string; labels: MlLabels; locale: string }) {
  const { request } = useSession();
  const [retry, setRetry] = useState(0);
  const valid = isModelId(id);
  const load = useLoad<ModelDetail>(
    async (signal) => (valid ? getModel(request, id, signal) : { ok: false, failure: { kind: "api", status: 404, code: "not_found", retryAfter: null, fields: [] } }),
    [request, id, retry],
  );

  if (load.status === "loading") {
    return (
      <div role="status" data-testid="model-state" data-state="loading" className="space-y-3">
        <p className="sr-only">{labels.detail.loading}</p>
        <Skeleton className="h-40" />
        <Skeleton className="h-32" />
        <Skeleton className="h-32" />
      </div>
    );
  }
  if (load.status === "error" && isNotFound(load.failure)) return <NotFound labels={labels} />;
  return (
    <div className="space-y-6">
      <LoadGate prefix="model" load={load} labels={labels} onRetry={() => setRetry((n) => n + 1)} loadingLabel={labels.detail.loading}>
        {(model) => <Detail model={model} labels={labels} locale={locale} onChanged={() => setRetry((n) => n + 1)} />}
      </LoadGate>
      {load.status === "error" && <BackLink labels={labels} />}
    </div>
  );
}
