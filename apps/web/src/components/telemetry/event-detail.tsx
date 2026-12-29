"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { EMPTY_FILTERS, listSignals, titleOf } from "@/lib/detections";
import { inferencesForObservation } from "@/lib/ml";
import { mlEn } from "@/i18n/dictionaries/ml-en";
import { mlTr } from "@/i18n/dictionaries/ml-tr";
import { useResource } from "../ui/use-resource";
import { createPortal } from "react-dom";
import { CopyValue } from "../ui/soc";
import { useModalEnvironment, usePortalBody } from "../ui/use-modal-environment";

import {
  failureCode,
  fetchEventDetail,
  formatEndpoint,
  formatTimestamp,
  type EventDetail,
  type TelemetryFailure,
} from "@/lib/telemetry";

import { Field, labelOf, ProvenanceBadge, Skeleton, type TelemetryLabels } from "./shared";

type DetailState = { status: "loading" } | { status: "ready"; detail: EventDetail } | { status: "error"; failure: TelemetryFailure };

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-line py-5">
      <h3 className="section-index">{title}</h3>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function errorHint(labels: TelemetryLabels, code: string): string {
  const hints = labels.states.errorHints as Record<string, string>;
  return hints[code] ?? labels.states.errorHints.unknown;
}

function safeDetailCode(failure: TelemetryFailure, labels: TelemetryLabels) {
  const code = failureCode(failure);
  return failure.kind !== "api" || Object.hasOwn(labels.states.errorHints, code) ? code : `HTTP ${failure.status}`;
}

type DrawerProps = {
  apiUrl?: string;
  eventId: string;
  labels: TelemetryLabels;
  onClose: () => void;
  showRelationships?: boolean;
  telemetryLinkLabel?: string;
  locale?: string;
  /** Called when the API answers 401 (session ended). */
  onUnauthorized?: () => void;
};

export function EventDetailDrawer(props: DrawerProps) {
  const container = usePortalBody();
  return container ? <MountedEventDetailDrawer {...props} container={container} /> : null;
}

/**
 * Modal drawer with the full record of one observation. Mounted only while
 * open (parent keys it by event id), so mount == open: focus moves into the
 * dialog, Tab is trapped, Esc closes and focus returns to the opener.
 */
function MountedEventDetailDrawer({
  apiUrl = "",
  eventId,
  labels,
  onClose,
  onUnauthorized,
  showRelationships = false,
  telemetryLinkLabel,
  locale = "tr",
  container,
}: DrawerProps & { container: HTMLElement }) {
  const [state, setState] = useState<DetailState>({ status: "loading" });
  const panelRef = useRef<HTMLDivElement>(null);
  useModalEnvironment(panelRef, onClose);
  const titleId = useId();
  const t = labels.detail;

  useEffect(() => {
    const ctrl = new AbortController();
    void fetchEventDetail(apiUrl, eventId, { signal: ctrl.signal }).then((result) => {
      if (ctrl.signal.aborted) return;
      if (!result.ok && result.failure.kind === "api" && result.failure.status === 401) {
        onUnauthorized?.();
        return;
      }
      setState(result.ok ? { status: "ready", detail: result.data } : { status: "error", failure: result.failure });
    });
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [apiUrl, eventId]);

  const dash = t.none;

  // Portal to <body>: ancestors (e.g. the page's `isolate` sections) create
  // stacking contexts that would otherwise put the fixed site header on top
  // of the drawer and hide its close button on small screens.
  return createPortal(
    <div className="soc-overlay fixed inset-0 z-[70]" data-testid="event-detail-root">
      <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" onClick={onClose} aria-hidden />
      <div
        ref={panelRef}
        role="dialog"
        tabIndex={-1}
        aria-modal="true"
        aria-labelledby={titleId}
        aria-busy={state.status === "loading"}
        data-testid="event-detail"
        data-state={state.status}
        className="absolute inset-y-0 right-0 flex w-full max-w-xl flex-col border-l border-line-strong bg-bg shadow-2xl"
      >
        <header className="flex items-start justify-between gap-4 border-b border-line px-5 py-4 sm:px-6">
          <div className="min-w-0">
            <p className="section-index">{t.title}</p>
            <h2 id={titleId} className="mt-1 font-display text-xl font-semibold break-words text-fg">
              {state.status === "ready"
                ? `${labelOf(labels.engines, state.detail.engine, labels.unknownValue)} · ${labelOf(labels.kinds, state.detail.kind, labels.unknownValue)}`
                : t.title}
            </h2>
            {state.status === "ready" && telemetryLinkLabel && <Link className="mt-2 inline-block text-sm text-primary underline" data-testid="event-telemetry-link" href={`/telemetry?event=${encodeURIComponent(state.detail.id)}`}>{telemetryLinkLabel}</Link>}
          </div>
          <button
            data-autofocus
            type="button"
            data-testid="event-detail-close"
            onClick={onClose}
            className="shrink-0 rounded-md border border-line px-3 py-1.5 font-mono text-xs tracking-wide text-fg uppercase transition-colors hover:border-primary hover:text-primary"
          >
            {t.close}
          </button>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 pb-8 sm:px-6">
          {state.status === "loading" && (
            <div role="status" className="space-y-3 py-6">
              <p className="sr-only">{t.loading}</p>
              <Skeleton className="h-5 w-2/3" />
              <Skeleton className="h-5 w-full" />
              <Skeleton className="h-5 w-1/2" />
              <Skeleton className="h-24 w-full" />
            </div>
          )}

          {state.status === "error" && (
            <div role="alert" className="py-6" data-testid="event-detail-error">
              <p className="font-display text-lg font-semibold text-danger">{t.error}</p>
              <p className="mt-2 text-sm text-muted">{errorHint(labels, safeDetailCode(state.failure, labels))}</p>
              <p className="mt-3 font-mono text-xs text-fg">
                {labels.states.errorCode}: <span data-testid="event-detail-error-code">{safeDetailCode(state.failure, labels)}</span>
              </p>
            </div>
          )}

          {state.status === "ready" && <DetailBody detail={state.detail} labels={labels} dash={dash}
            related={showRelationships ? <>
              <RelatedSignals id={state.detail.id} labels={labels} locale={locale} />
              {state.detail.engine === "zeek" && state.detail.kind === "flow" && <RelatedResearch id={state.detail.id} locale={locale} />}
            </> : undefined} />}
        </div>
      </div>
    </div>,
    container,
  );
}

function RelatedResearch({ id, locale }: { id: string; locale: string }) {
  const { request } = useSession();
  const labels = (locale === "en" ? mlEn : mlTr).ml;
  const [revision, setRevision] = useState(0);
  const result = useResource(
    useCallback((signal: AbortSignal) => inferencesForObservation(request, id, signal), [request, id]),
    revision,
  );
  if (result.status === "loading" || (result.status === "ready" && !result.data.items.length)) return null;
  return <Section title={labels.workbench.records}>
    {result.status === "error" ? <p className="text-xs text-muted">{labels.workbench.unavailable}{" "}
      <button type="button" className="text-primary underline" onClick={() => setRevision(n => n + 1)}>{labels.workbench.retry}</button>
    </p> : <>
      <p className="mb-3 text-xs text-muted">{labels.researchBanner}</p>
      <ul className="space-y-2 text-sm">
        {result.data.items.map(row => <li key={row.id}>
          <Link href={`/ml/inferences/${encodeURIComponent(row.id)}`} className="break-all text-primary underline" data-testid="event-research-link">
            {row.model_id} · {labels.outcomes[row.outcome]}
          </Link>
        </li>)}
      </ul>
    </>}
  </Section>;
}

function RelatedSignals({ id, labels, locale }: {id: string; labels: TelemetryLabels; locale: string}) {
  const {request} = useSession();
  const [revision, retry] = useState(0);
  const result = useResource(useCallback((signal: AbortSignal) =>
    listSignals(request, {...EMPTY_FILTERS, event_id: id}, 0, signal, 5), [request, id]), revision);
  const t = labels.detail;
  return <Section title={t.relatedSignals}>
    <div data-testid="event-related-signals" data-state={result.status}>
      {result.status === "loading" && <p role="status" className="text-sm text-muted">{t.loading}</p>}
      {result.status === "error" && <p role="alert" className="text-sm text-muted">{t.relatedUnavailable} <button type="button" className="text-primary underline" onClick={() => retry(n => n + 1)}>{labels.states.retry}</button></p>}
      {result.status === "ready" && (result.data.items.length ? <>
        <ul className="space-y-2">{result.data.items.map(signal => <li key={signal.id}>
          <Link className="text-primary underline [overflow-wrap:anywhere]" data-testid="event-signal-link" href={`/detections?signal=${encodeURIComponent(signal.id)}`}>{titleOf(signal, locale)}</Link>
        </li>)}</ul>
        {result.data.total > result.data.items.length && <Link href={`/detections?event=${encodeURIComponent(id)}`} className="mt-2 inline-block text-primary underline">{t.relatedSignals} ({result.data.total})</Link>}
      </> : <p className="text-sm text-muted">{t.noRelatedSignals}</p>)}
    </div>
  </Section>;
}

function DetailBody({ detail, labels, dash, related }: {
  detail: EventDetail; labels: TelemetryLabels; dash: string; related?: React.ReactNode;
}) {
  const t = labels.detail;
  const attributes = Object.entries(detail.attributes).sort(([a], [b]) => a.localeCompare(b));
  const { source, provenance } = detail;
  const logPointer = source.log_file ? (source.line_number !== null ? `${source.log_file}:${source.line_number}` : source.log_file) : null;
  const synthetic = provenance.is_synthetic ? t.yes : t.no;

  return (
    <>
      <div className="flex flex-wrap items-center gap-2 py-5">
        <ProvenanceBadge origin={provenance.origin} labels={labels.provenance} testId="detail-provenance" />
        {provenance.is_synthetic && (
          <span className="rounded-full border border-line-strong px-2.5 py-0.5 font-mono text-[10px] tracking-wide text-muted">
            {labels.provenance.synthetic}
          </span>
        )}
      </div>
      {detail.alert_signature && (
        <div className="mb-5 rounded-md border border-warning/30 bg-warning/5 p-4">
          <p className="section-index">{t.alertSignature}</p>
          <p className="mt-1 text-sm break-words text-fg" data-testid="detail-alert-signature">
            {detail.alert_signature}
          </p>
          {detail.alert_category && (
            <p className="mt-1 text-xs text-muted">
              {t.alertCategory}: {detail.alert_category}
            </p>
          )}
        </div>
      )}

      <Section title={t.overview}>
        <dl className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
          <Field label={t.observedAt} mono>
            {formatTimestamp(detail.observed_at)}
          </Field>
          <Field label={t.ingestedTime} mono>{formatTimestamp(provenance.ingested_at) ?? dash}</Field>
          <Field label={t.processingTime} mono>{formatTimestamp(provenance.persisted_at) ?? dash}</Field>
          <Field label={t.engineEvent} mono>
            {detail.engine_event_type}
          </Field>
          <Field label={t.protocol}>
            {detail.app_protocol ? detail.app_protocol.toUpperCase() : dash}
            <span className="font-mono text-xs text-muted"> / {detail.transport}</span>
          </Field>
          <Field label={t.communityId} mono>
            {detail.community_id ?? dash}
          </Field>
          <Field label={t.source} mono>
            {formatEndpoint(detail.src_ip, detail.src_port)}
          </Field>
          <Field label={t.destination} mono>
            {formatEndpoint(detail.dst_ip, detail.dst_port)}
          </Field>
          <Field label={t.pcap} mono title={detail.pcap_sha256 ?? undefined}>
            {detail.pcap_name ?? dash}
          </Field>
          <Field label={t.schemaVersion} mono>
            {detail.schema_version}
          </Field>
          <div className="sm:col-span-2">
            <Field label={t.id} mono>
              <CopyValue value={detail.id} labels={t} />
            </Field>
          </div>
        </dl>
      </Section>

      {related}
      <Section title={t.attributes}>
        {attributes.length === 0 ? (
          <p className="text-sm text-muted">{t.noAttributes}</p>
        ) : (
          <dl className="divide-y divide-line rounded-md border border-line" data-testid="detail-attributes">
            {attributes.map(([key, value]) => (
              <div key={key} className="grid gap-1 px-3 py-2 sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] sm:gap-3">
                <dt className="font-mono text-xs break-all text-muted">{key}</dt>
                <dd className="font-mono text-xs break-all text-fg">{value === null ? dash : String(value)}</dd>
              </div>
            ))}
          </dl>
        )}
      </Section>

      <Section title={t.sourceRecord}>
        <dl className="grid gap-x-5 gap-y-4 sm:grid-cols-2" data-testid="detail-source">
          <Field label={t.logFile} mono testId="detail-log-file">
            {logPointer ?? dash}
          </Field>
          <Field label={t.engineVersion}>
            {labelOf(labels.engines, source.engine, labels.unknownValue)} {source.engine_version ?? ""}
          </Field>
          <div className="sm:col-span-2">
            <Field label={t.recordSha} mono>
              {source.record_sha256 ? <CopyValue value={source.record_sha256} labels={t} /> : dash}
            </Field>
          </div>
          <Field label={t.recordId} mono>
            {source.engine_record_id ?? dash}
          </Field>
          <Field label={t.ruleset} mono>
            {source.ruleset ?? dash}
          </Field>
          <div className="sm:col-span-2">
            <Field label={t.evidencePath} mono>
              {source.evidence_path ?? dash}
            </Field>
          </div>
          <div className="sm:col-span-2">
            <Field label={t.runId} mono>
              {source.run_id ? <CopyValue value={source.run_id} labels={t} /> : dash}
            </Field>
          </div>
        </dl>
      </Section>

      <Section title={t.provenance}>
        <dl className="grid gap-x-5 gap-y-4 sm:grid-cols-2" data-testid="detail-provenance-fields">
          <Field label={t.origin} mono>
            {provenance.origin}
          </Field>
          <Field label={t.synthetic}>{synthetic}</Field>
          <Field label={t.producer} mono>
            {provenance.producer ?? dash}
            {provenance.producer_version ? ` ${provenance.producer_version}` : ""}
          </Field>
          <Field label={t.sensor} mono>
            {provenance.sensor_id ?? dash}
          </Field>
          <Field label={t.ingestedAt} mono>
            {formatTimestamp(provenance.ingested_at) ?? dash}
          </Field>
          <Field label={t.persistedAt} mono>
            {formatTimestamp(provenance.persisted_at) ?? dash}
          </Field>
        </dl>
      </Section>
    </>
  );
}
