"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import { isUuid } from "@/lib/incidents";
import {
  attributeText,
  confidenceNoteOf,
  getIndicator,
  isNotFound,
  isUnavailable,
  limitationOf,
  safeHttpUrl,
  type IndicatorDetail,
  type SourceDetail,
  type SourceStatus,
} from "@/lib/intelligence";

import { Skeleton } from "../telemetry/shared";
import { DataTable, type Column } from "../ui/data-table";
import { Chip, Notice } from "../ui/primitives";
import { IndicatorStatusChip } from "./indicators-panel";
import { matchColumns } from "./matches-panel";
import { CardSection, FailurePanel, LabBadge, labelFor, LINK_BUTTON, shortHash, useLoad, type IntelLabels } from "./shared";

const SOURCE_TONE: Record<SourceStatus, "success" | "muted" | "danger"> = { active: "success", expired: "muted", revoked: "danger" };

function Fact({ label, children, testId }: { label: string; children: ReactNode; testId?: string }) {
  return (
    <div className="min-w-0">
      <dt className="font-mono text-[10px] tracking-widest text-muted uppercase">{label}</dt>
      <dd className="mt-1 text-sm break-words text-fg [overflow-wrap:anywhere]" data-testid={testId}>
        {children}
      </dd>
    </div>
  );
}

function BackLink({ labels }: { labels: IntelLabels }) {
  return (
    <Link href="/intelligence#indicators" className={LINK_BUTTON} data-testid="indicator-back" aria-label={labels.detail.backAria}>
      <span aria-hidden>←</span> {labels.detail.back}
    </Link>
  );
}

function NotFound({ labels }: { labels: IntelLabels }) {
  const t = labels.detail;
  return (
    <div className="space-y-6" data-testid="indicator-state" data-state="not_found">
      <div className="card-surface p-6 sm:p-8" role="status" data-testid="indicator-not-found">
        <p className="font-display text-xl font-semibold text-fg">{t.notFoundTitle}</p>
        <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">{t.notFoundBody}</p>
      </div>
      <BackLink labels={labels} />
    </div>
  );
}

function sourceColumns(labels: IntelLabels): Column<SourceDetail>[] {
  const t = labels.detail.sources;
  return [
    {
      key: "source",
      header: t.columns.source,
      cell: (s) => {
        const href = safeHttpUrl(s.source_reference);
        return (
          <span className="min-w-0 text-right md:text-left">
            <span className="flex flex-wrap items-center justify-end gap-1.5 md:justify-start">
              <span className="text-sm text-fg [overflow-wrap:anywhere]" data-testid="source-provider">
                {s.provider_name}
              </span>
              {s.is_synthetic && <LabBadge labels={labels} />}
            </span>
            <span className="mt-0.5 block font-mono text-[11px] break-all text-muted" data-testid="source-record-id">
              {format(t.record, { id: s.source_record_id })}
            </span>
            {href ? (
              <a href={href} target="_blank" rel="noreferrer noopener" className="mt-0.5 inline-block text-xs text-primary underline-offset-2 hover:underline" data-testid="source-reference">
                {t.reference}
                <span aria-hidden> ↗</span>
              </a>
            ) : (
              <span className="mt-0.5 block text-xs text-muted" data-testid="source-no-reference">
                {t.noReference}
              </span>
            )}
            <span className="mt-0.5 block text-[11px] text-muted [overflow-wrap:anywhere]">{format(t.license, { license: s.license })}</span>
          </span>
        );
      },
    },
    {
      key: "confidence",
      header: t.columns.confidence,
      className: "font-mono text-xs",
      cell: (s) => (
        <span className="text-right md:text-left" data-testid="source-confidence" data-published={s.provider_confidence !== null}>
          {s.provider_confidence === null ? (
            <span className="text-muted">{t.confidenceNotPublished}</span>
          ) : (
            `${s.provider_confidence} (${s.confidence_scale ?? t.scaleUnknown})`
          )}
        </span>
      ),
    },
    {
      key: "classification",
      header: t.columns.classification,
      className: "text-xs",
      cell: (s) => {
        const attrs = Object.entries(s.attributes);
        return (
          <span className="min-w-0 text-right [overflow-wrap:anywhere] md:text-left">
            {/* Everything below comes from a feed: plain text only, never markup. */}
            <span className="block text-fg" data-testid="source-classification">
              {s.classification ?? <span className="text-muted">{t.classificationNone}</span>}
            </span>
            <span className="mt-1 flex flex-wrap justify-end gap-1 md:justify-start" data-testid="source-tags">
              {s.tags.length === 0 ? (
                <span className="text-muted">{t.tagsNone}</span>
              ) : (
                s.tags.map((tag, i) => (
                  <span key={`${i}-${tag}`} data-testid="source-tag">
                    <Chip tone="muted">{tag}</Chip>
                  </span>
                ))
              )}
            </span>
            {attrs.length > 0 && (
              <dl className="mt-2 space-y-0.5 font-mono text-[11px]" data-testid="source-attributes" aria-label={t.attributes}>
                {attrs.map(([k, v]) => (
                  <div key={k} className="flex flex-wrap justify-end gap-x-2 md:justify-start">
                    <dt className="text-muted">{k}</dt>
                    <dd className="text-fg" data-testid="source-attribute">
                      {attributeText(v)}
                    </dd>
                  </div>
                ))}
              </dl>
            )}
            <span className="mt-1 block font-mono text-[10px] text-muted" title={s.raw_sha256}>
              {format(t.rawHash, { hash: shortHash(s.raw_sha256, 16) })}
            </span>
          </span>
        );
      },
    },
    {
      key: "status",
      header: t.columns.status,
      cell: (s) => (
        <span className="flex min-w-0 flex-col items-end gap-1 md:items-start">
          <Chip tone={SOURCE_TONE[s.status]} testId="source-status" data={s.status}>
            {t.status[s.status]}
          </Chip>
          {s.revocation_reason && (
            <span className="font-mono text-[11px] text-danger [overflow-wrap:anywhere]" data-testid="source-revocation">
              {format(t.revokedReason, { reason: s.revocation_reason })}
            </span>
          )}
          {s.match_subdomains && <span className="text-[11px] text-muted">{format(t.subdomains, { value: t.yes })}</span>}
        </span>
      ),
    },
    {
      key: "lifecycle",
      header: t.columns.lifecycle,
      className: "font-mono text-[11px]",
      cell: (s) => (
        <span className="text-right md:text-left">
          <span className="block lg:whitespace-nowrap">
            {t.firstSeen}: {formatDateTime(s.first_seen)}
          </span>
          <span className="block lg:whitespace-nowrap">
            {t.lastSeen}: {formatDateTime(s.last_seen)}
          </span>
          <span className="block lg:whitespace-nowrap">
            {t.fetched}: {formatDateTime(s.last_fetched_at)}
          </span>
          <span className="block lg:whitespace-nowrap">
            {t.expires}: {s.expires_at ? formatDateTime(s.expires_at) : labels.detail.expiresNone}
          </span>
          {s.revoked_at && (
            <span className="block text-danger lg:whitespace-nowrap">
              {t.revoked}: {formatDateTime(s.revoked_at)}
            </span>
          )}
        </span>
      ),
    },
  ];
}

function Detail({ detail, labels, locale }: { detail: IndicatorDetail; labels: IntelLabels; locale: string }) {
  const t = labels.detail;
  const names = new Map(detail.sources_detail.map((s) => [s.provider_id, s.provider_name] as const));

  return (
    <div className="space-y-6" data-testid="indicator-state" data-state="ready">
      <BackLink labels={labels} />

      <header className="card-surface p-5 sm:p-6" data-testid="indicator-header">
        <div className="flex flex-wrap items-center gap-2">
          <Chip tone="primary" testId="indicator-type" data={detail.type}>
            {labels.types[detail.type]}
          </Chip>
          <IndicatorStatusChip status={detail.status} labels={labels} />
          {!detail.matchable && (
            <span data-testid="indicator-not-matchable">
              <Chip tone="muted">{labels.notMatchable}</Chip>
            </span>
          )}
          {detail.sources_detail.some((s) => s.is_synthetic) && <LabBadge labels={labels} />}
        </div>

        <h2 className="mt-4 font-mono text-xl leading-snug font-semibold break-all text-fg sm:text-2xl" data-testid="indicator-value">
          {detail.value}
        </h2>

        <dl className="mt-6 grid gap-x-6 gap-y-4 border-t border-line pt-5 sm:grid-cols-2 lg:grid-cols-4">
          <Fact label={t.providers} testId="indicator-providers">
            {detail.providers.map((p) => names.get(p) ?? p).join(", ") || labels.none}
          </Fact>
          <Fact label={t.classifications} testId="indicator-classification">
            {detail.classifications.length > 0 ? detail.classifications.join(", ") : labels.none}
          </Fact>
          <Fact label={t.confidence} testId="indicator-confidence">
            {detail.max_provider_confidence === null ? <span className="text-muted">{t.confidenceNotPublished}</span> : format(t.confidenceValue, { n: detail.max_provider_confidence })}
          </Fact>
          <Fact label={t.matchable} testId="indicator-matchable">
            {detail.matchable ? t.matchableYes : t.matchableNo}
          </Fact>
          <Fact label={t.firstSeen}>
            <span className="font-mono text-xs">{formatDateTime(detail.first_seen)}</span>
          </Fact>
          <Fact label={t.lastSeen}>
            <span className="font-mono text-xs">{formatDateTime(detail.last_seen)}</span>
          </Fact>
          <Fact label={t.expires} testId="indicator-expires">
            <span className="font-mono text-xs">{detail.expires_at ? formatDateTime(detail.expires_at) : t.expiresNone}</span>
          </Fact>
          <Fact label={t.updated}>
            <span className="font-mono text-xs">
              {formatDateTime(detail.updated_at)} · {format(t.activeSources, { n: detail.active_sources, total: detail.sources })}
            </span>
          </Fact>
        </dl>
      </header>

      <CardSection title={t.limitations.title} lead={t.limitations.lead} testId="indicator-limitations">
        <p className="max-w-3xl text-sm leading-relaxed text-fg [overflow-wrap:anywhere]" data-testid="indicator-limitation">
          {limitationOf(detail.limitations, locale)}
        </p>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-muted [overflow-wrap:anywhere]" data-testid="indicator-confidence-note">
          <span className="font-mono text-[10px] tracking-widest uppercase">{t.limitations.confidenceTitle}: </span>
          {confidenceNoteOf(detail.limitations, locale)}
        </p>
      </CardSection>

      <CardSection title={t.sources.title} lead={t.sources.lead} testId="indicator-sources">
        <DataTable
          columns={sourceColumns(labels)}
          rows={detail.sources_detail}
          rowKey={(s) => `${s.provider_id}/${s.source_record_id}`}
          rowTestId="source-row"
          label={t.sources.title}
          testId="sources-table"
          rowAttrs={(s) => ({ "data-provider": s.provider_id, "data-status": s.status })}
        />
      </CardSection>

      <CardSection title={t.timeline.title} lead={t.timeline.lead} testId="indicator-timeline-section">
        {detail.timeline.length === 0 ? (
          <p className="text-sm text-muted" data-testid="indicator-timeline-empty">
            {t.timeline.none}
          </p>
        ) : (
          <ol className="divide-y divide-line" data-testid="indicator-timeline">
            {detail.timeline.map((e, i) => (
              <li key={`${i}-${e.kind}-${e.time}`} className="flex flex-wrap items-baseline gap-x-4 gap-y-1 py-2.5 text-sm" data-testid="timeline-entry" data-kind={e.kind}>
                <time dateTime={e.time} className="font-mono text-[11px] whitespace-nowrap text-muted">
                  {formatDateTime(e.time)}
                </time>
                <span className="text-fg">{labelFor(t.timeline.kinds, e.kind, labels.unknownValue)}</span>
                {e.provider_id && <span className="font-mono text-[11px] text-muted [overflow-wrap:anywhere]">{format(t.timeline.provider, { provider: names.get(e.provider_id) ?? e.provider_id })}</span>}
              </li>
            ))}
          </ol>
        )}
      </CardSection>

      <CardSection title={t.matches.title} testId="indicator-matches">
        <p className="font-mono text-xs text-muted" data-testid="indicator-matches-visible">
          {format(t.matches.visible, { n: detail.matches_visible })}
        </p>
        {detail.recent_matches.length === 0 ? (
          <p className="mt-3 max-w-3xl text-sm leading-relaxed text-muted" data-testid="indicator-matches-empty">
            {t.matches.none}
          </p>
        ) : (
          <div className="mt-4">
            <DataTable
              columns={matchColumns(labels, names, { withIndicator: false })}
              rows={detail.recent_matches}
              rowKey={(m) => m.id}
              rowTestId="match-row"
              label={t.matches.title}
              testId="indicator-matches-table"
              rowAttrs={(m) => ({ "data-id": m.id, "data-method": m.method, "data-status": m.status })}
            />
          </div>
        )}
      </CardSection>

      <Notice tone="info" testId="indicator-not-proof" live={false}>
        {labels.notProof}
      </Notice>
    </div>
  );
}

export function IndicatorDetailView({ id, labels, locale }: { id: string; labels: IntelLabels; locale: string }) {
  const { request } = useSession();
  const [retry, setRetry] = useState(0);
  const valid = isUuid(id);
  const load = useLoad<IndicatorDetail>(
    async (signal) => (valid ? getIndicator(request, id, signal) : { ok: false, failure: { kind: "api", status: 404, code: "not_found", retryAfter: null, fields: [] } }),
    [request, id, retry],
  );
  const t = labels.detail;

  if (load.status === "loading") {
    return (
      <div role="status" data-testid="indicator-state" data-state="loading" className="space-y-3">
        <p className="sr-only">{t.loading}</p>
        <Skeleton className="h-40" />
        <Skeleton className="h-32" />
        <Skeleton className="h-32" />
      </div>
    );
  }
  if (load.status === "error") {
    if (isNotFound(load.failure)) return <NotFound labels={labels} />;
    const down = isUnavailable(load.failure);
    return (
      <div className="space-y-6" data-testid="indicator-state" data-state="error">
        <FailurePanel
          testId={down ? "indicator-unavailable" : "indicator-error"}
          title={down ? t.unavailableTitle : t.errorTitle}
          body={down ? t.unavailableBody : errorMessage(labels.errors, load.failure)}
          retryLabel={t.retry}
          retryTestId="indicator-retry"
          onRetry={() => setRetry((n) => n + 1)}
        />
        <BackLink labels={labels} />
      </div>
    );
  }
  return <Detail detail={load.data} labels={labels} locale={locale} />;
}
