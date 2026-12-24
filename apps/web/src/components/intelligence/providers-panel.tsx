"use client";

import { useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import { getProvider, isUnavailable, queueRefresh, safeHttpUrl, type ProviderDetail, type ProviderItem, type RefreshItem, type RefreshStatus } from "@/lib/intelligence";

import { Skeleton } from "../telemetry/shared";
import { DataTable, type Column } from "../ui/data-table";
import { Button, Chip, Notice } from "../ui/primitives";
import { CardSection, FailurePanel, LabBadge, labelFor, ProviderStatusChip, useLoad, type IntelLabels, type Load } from "./shared";

const REFRESH_TONE: Record<RefreshStatus, "muted" | "primary" | "warning" | "success" | "danger"> = {
  queued: "primary",
  running: "warning",
  success: "success",
  not_modified: "muted",
  failed: "danger",
};

type Result = { tone: "success" | "danger"; text: string };

function RefreshHistory({ provider, labels, reloadKey }: { provider: ProviderItem; labels: IntelLabels; reloadKey: number }) {
  const { request } = useSession();
  const t = labels.providers;
  const [retry, setRetry] = useState(0);
  const detail = useLoad<ProviderDetail>((s) => getProvider(request, provider.id, s), [request, provider.id, reloadKey, retry]);

  const columns: Column<RefreshItem>[] = [
    {
      key: "requested",
      header: t.historyColumns.requested,
      className: "font-mono text-xs",
      cell: (r) => (
        <span className="text-right md:text-left">
          <span className="block lg:whitespace-nowrap">{formatDateTime(r.requested_at)}</span>
          {r.finished_at && <span className="block text-muted lg:whitespace-nowrap">→ {formatDateTime(r.finished_at)}</span>}
        </span>
      ),
    },
    {
      key: "status",
      header: `${t.historyColumns.status} · ${t.historyColumns.trigger}`,
      cell: (r) => (
        <span className="flex flex-col items-end gap-1 md:items-start">
          <Chip tone={REFRESH_TONE[r.status]} testId="refresh-status" data={r.status}>
            {t.refreshStatus[r.status]}
          </Chip>
          <span className="font-mono text-[11px] text-muted">{labelFor(t.triggers, r.trigger, labels.unknownValue)}</span>
        </span>
      ),
    },
    {
      key: "counts",
      header: t.historyColumns.counts,
      className: "font-mono text-[11px] text-muted",
      cell: (r) => (
        <span className="min-w-0 text-right md:text-left" data-testid="refresh-counts">
          {format(t.counts, { seen: r.records_seen, accepted: r.accepted, rejected: r.rejected, created: r.created, updated: r.updated, expired: r.expired, revoked: r.revoked })}
          {r.encoding_repairs > 0 && <span className="block">{format(t.repairs, { n: r.encoding_repairs })}</span>}
        </span>
      ),
    },
    {
      key: "http",
      header: t.historyColumns.http,
      className: "font-mono text-xs",
      cell: (r) => <span>{r.http_status ?? labels.none}</span>,
    },
    {
      key: "error",
      header: t.historyColumns.error,
      className: "font-mono text-xs",
      cell: (r) => (
        <span className={`min-w-0 [overflow-wrap:anywhere] ${r.error_code ? "text-danger" : "text-muted"}`} data-testid="refresh-error">
          {r.error_code ?? labels.none}
        </span>
      ),
    },
    {
      key: "rejections",
      header: t.historyColumns.rejections,
      className: "font-mono text-[11px] text-muted",
      cell: (r) => {
        const entries = Object.entries(r.rejections);
        return (
          <span className="min-w-0 text-right [overflow-wrap:anywhere] md:text-left" data-testid="refresh-rejections">
            {entries.length === 0 ? t.noRejections : entries.map(([code, n]) => `${code}: ${n}`).join(", ")}
          </span>
        );
      },
    },
  ];

  return (
    <section aria-label={format(t.historyAria, { name: provider.name })} className="card-surface min-w-0 p-5 sm:p-6" data-testid="provider-history" data-provider={provider.id}>
      <h3 className="font-display text-lg font-semibold text-fg [overflow-wrap:anywhere]">{format(t.historyTitle, { name: provider.name })}</h3>
      <div className="mt-4">
        {detail.status === "loading" && (
          <div role="status" data-testid="provider-history-loading" className="space-y-2">
            <p className="sr-only">{t.historyLoading}</p>
            <Skeleton className="h-10" />
            <Skeleton className="h-10" />
          </div>
        )}
        {detail.status === "error" && (
          <FailurePanel
            testId="provider-history-error"
            title={t.states.errorTitle}
            body={errorMessage(labels.errors, detail.failure)}
            retryLabel={t.states.retry}
            retryTestId="provider-history-retry"
            onRetry={() => setRetry((n) => n + 1)}
          />
        )}
        {detail.status === "ready" && detail.data.refreshes.length === 0 && (
          <p className="text-sm text-muted" data-testid="provider-history-empty">
            {t.historyEmpty}
          </p>
        )}
        {detail.status === "ready" && detail.data.refreshes.length > 0 && (
          <DataTable
            columns={columns}
            rows={detail.data.refreshes}
            rowKey={(r) => r.id}
            rowTestId="refresh-row"
            label={format(t.historyAria, { name: provider.name })}
            testId="provider-history-table"
            rowAttrs={(r) => ({ "data-id": r.id, "data-status": r.status })}
          />
        )}
      </div>
    </section>
  );
}

export function ProvidersPanel({ labels, providers, onReload }: { labels: IntelLabels; providers: Load<ProviderItem[]>; onReload: () => void }) {
  const { request, isAdmin } = useSession();
  const t = labels.providers;
  const [busy, setBusy] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [historyKey, setHistoryKey] = useState(0);
  const [result, setResult] = useState<Result | null>(null);

  async function refresh(p: ProviderItem) {
    setBusy(p.id);
    setResult(null);
    const r = await queueRefresh(request, p.id);
    setBusy(null);
    if (r.ok) {
      setResult({ tone: "success", text: t.queued });
    } else {
      setResult({ tone: "danger", text: errorMessage(labels.errors, r.failure) });
    }
    // Show the queue entry (or the one already in flight) instead of pretending anything ran.
    if (r.ok || (r.failure.kind === "api" && r.failure.code === "refresh_in_progress")) {
      setSelected(p.id);
      setHistoryKey((n) => n + 1);
    }
  }

  const columns: Column<ProviderItem>[] = [
    {
      key: "provider",
      header: t.columns.provider,
      cell: (p) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block text-sm text-fg [overflow-wrap:anywhere]" data-testid="provider-name">
            {p.name}
          </span>
          <span className="mt-0.5 flex flex-wrap items-center justify-end gap-1.5 md:justify-start">
            <span className="font-mono text-[11px] text-muted" data-testid="provider-kind" data-value={p.kind}>
              {labelFor(labels.kinds, p.kind, labels.unknownValue)}
            </span>
            {p.is_synthetic && <LabBadge labels={labels} />}
            {p.stale && (
              <span data-testid="provider-stale">
                <Chip tone="warning">{t.stale}</Chip>
              </span>
            )}
          </span>
        </span>
      ),
    },
    {
      key: "status",
      header: t.columns.status,
      cell: (p) => (
        <span className="flex min-w-0 flex-col items-end gap-1 md:items-start">
          <ProviderStatusChip status={p.status} labels={labels} />
          {p.status === "unconfigured" && (
            <span className="max-w-xs text-right text-[11px] leading-snug text-warning md:text-left" data-testid="provider-hint">
              {p.requires_key ? t.needsKey : t.missingSettings}
            </span>
          )}
          {p.status === "disabled" && (
            <span className="max-w-xs text-right text-[11px] leading-snug text-muted md:text-left" data-testid="provider-hint">
              {t.disabledHint}
            </span>
          )}
          {p.status_detail && (
            <span className="font-mono text-[11px] text-muted [overflow-wrap:anywhere]" data-testid="provider-detail">
              {format(t.statusDetail, { detail: p.status_detail })}
            </span>
          )}
        </span>
      ),
    },
    {
      key: "activity",
      header: t.columns.activity,
      className: "font-mono text-xs",
      cell: (p) => (
        <span className="text-right md:text-left">
          <span className="block lg:whitespace-nowrap" data-testid="provider-last-success">
            {t.lastSuccess}: {p.last_success_at ? formatDateTime(p.last_success_at) : labels.never}
          </span>
          <span className="block text-muted lg:whitespace-nowrap">
            {t.lastAttempt}: {p.last_attempt_at ? formatDateTime(p.last_attempt_at) : labels.never}
          </span>
        </span>
      ),
    },
    {
      key: "indicators",
      header: t.columns.indicators,
      className: "font-mono text-xs",
      cell: (p) => <span data-testid="provider-indicator-count">{p.indicator_count}</span>,
    },
    {
      key: "license",
      header: t.columns.license,
      className: "text-xs",
      cell: (p) => {
        const href = safeHttpUrl(p.terms_url);
        return (
          <span className="min-w-0 text-right [overflow-wrap:anywhere] md:text-left">
            <span className="block text-fg" data-testid="provider-license">
              {p.license}
            </span>
            {href ? (
              <a href={href} target="_blank" rel="noreferrer noopener" className="text-primary underline-offset-2 hover:underline" data-testid="provider-terms">
                {t.terms}
                <span aria-hidden> ↗</span>
              </a>
            ) : (
              <span className="text-muted">{p.terms_url}</span>
            )}
          </span>
        );
      },
    },
    ...(isAdmin
      ? [
          {
            key: "actions",
            header: t.columns.actions,
            unlabeled: true,
            cell: (p: ProviderItem) =>
              // The server only returns `url` to administrators: that, not the client role, gates the controls.
              p.url === null ? null : (
                <span className="flex flex-wrap justify-end gap-2 md:justify-start">
                  {p.enabled && p.configured && (
                    <Button loading={busy === p.id} disabled={busy !== null} onClick={() => void refresh(p)} data-testid="provider-refresh" aria-label={format(t.refreshAria, { name: p.name })}>
                      {t.refresh}
                    </Button>
                  )}
                  <Button
                    aria-expanded={selected === p.id}
                    onClick={() => setSelected((cur) => (cur === p.id ? null : p.id))}
                    data-testid="provider-history-toggle"
                    aria-label={format(t.historyAria, { name: p.name })}
                  >
                    {selected === p.id ? t.hideHistory : t.history}
                  </Button>
                </span>
              ),
          } satisfies Column<ProviderItem>,
        ]
      : []),
  ];

  const selectedProvider = providers.status === "ready" ? providers.data.find((p) => p.id === selected) : undefined;

  return (
    <CardSection title={t.title} lead={t.lead} testId="providers-section">
      <div className="space-y-6" data-testid="providers-state" data-state={providers.status}>
        {providers.status === "loading" && (
          <div role="status" data-testid="providers-loading" className="space-y-2">
            <p className="sr-only">{labels.indicators.loading}</p>
            <Skeleton className="h-14" />
            <Skeleton className="h-14" />
          </div>
        )}

        {providers.status === "error" && (
          <FailurePanel
            testId={isUnavailable(providers.failure) ? "providers-unavailable" : "providers-error"}
            title={isUnavailable(providers.failure) ? t.states.unavailableTitle : t.states.errorTitle}
            body={isUnavailable(providers.failure) ? t.states.unavailableBody : errorMessage(labels.errors, providers.failure)}
            retryLabel={t.states.retry}
            retryTestId="providers-retry"
            onRetry={onReload}
          />
        )}

        {providers.status === "ready" && providers.data.length === 0 && (
          <div className="card-surface p-6 sm:p-8" role="status" data-testid="providers-empty">
            <p className="font-display text-xl font-semibold text-fg">{t.states.emptyTitle}</p>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">{t.states.emptyBody}</p>
          </div>
        )}

        {providers.status === "ready" && providers.data.length > 0 && (
          <>
            {/* Always mounted so the result is announced when it appears. */}
            <div aria-live="polite" data-testid="refresh-live">
              {result && (
                <Notice tone={result.tone} testId="refresh-result" live={result.tone === "danger"}>
                  {result.text}
                </Notice>
              )}
            </div>

            <DataTable
              columns={columns}
              rows={providers.data}
              rowKey={(p) => p.id}
              rowTestId="provider-row"
              label={t.title}
              testId="providers-table"
              rowAttrs={(p) => ({ "data-id": p.id, "data-status": p.status })}
            />

            {!isAdmin && (
              <p className="text-xs leading-relaxed text-muted" data-testid="providers-admin-note">
                {t.adminOnly}
              </p>
            )}

            {isAdmin && selectedProvider && selectedProvider.url !== null && <RefreshHistory provider={selectedProvider} labels={labels} reloadKey={historyKey} />}
          </>
        )}
      </div>
    </CardSection>
  );
}
