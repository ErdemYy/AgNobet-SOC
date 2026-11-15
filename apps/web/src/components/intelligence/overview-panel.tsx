"use client";

import Link from "next/link";
import { useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import { getSummary, INDICATOR_TYPES, isUnavailable, PROVIDER_STATUSES, type MatchItem, type ProviderItem, type Summary } from "@/lib/intelligence";

import { Skeleton } from "../telemetry/shared";
import { Chip, Notice } from "../ui/primitives";
import { Eyebrow, FailurePanel, LabBadge, MethodChip, ProviderStatusChip, providerNames, useLoad, type IntelLabels, type Load } from "./shared";

function Stat({ label, value, note, testId }: { label: string; value: string; note: string; testId: string }) {
  return (
    <div className="card-surface p-5">
      <Eyebrow>{label}</Eyebrow>
      <p className="mt-2 font-display text-4xl font-semibold text-fg" data-testid={testId}>
        {value}
      </p>
      <p className="mt-2 font-mono text-xs leading-relaxed text-muted [overflow-wrap:anywhere]">{note}</p>
    </div>
  );
}

function RecentMatch({ match, labels, names }: { match: MatchItem; labels: IntelLabels; names: ReadonlyMap<string, string> }) {
  const t = labels.matches;
  return (
    <li className="grid gap-x-4 gap-y-1 py-3 text-sm sm:grid-cols-[auto_1fr_auto]" data-testid="recent-match" data-id={match.id} data-method={match.method} data-status={match.status}>
      <span className="font-mono text-[11px] whitespace-nowrap text-muted">{formatDateTime(match.observed_at)}</span>
      <span className="min-w-0">
        <span className="block font-mono text-xs break-all text-fg">{match.observed_value}</span>
        <span className="mt-0.5 block text-xs text-muted [overflow-wrap:anywhere]">
          {t.fields[match.field]} →{" "}
          <Link href={`/intelligence/indicators/${match.indicator_id}`} className="font-mono text-primary underline-offset-2 hover:underline" data-testid="recent-match-indicator">
            {match.indicator_value}
          </Link>{" "}
          · {labels.types[match.indicator_type]} · {match.providers.map((p) => names.get(p) ?? p).join(", ")}
        </span>
      </span>
      <span className="flex flex-wrap items-center gap-1.5 sm:justify-end">
        <MethodChip method={match.method} labels={labels} />
        <Chip tone={match.status === "withdrawn" ? "warning" : "success"}>{t.status[match.status]}</Chip>
        {match.is_synthetic && <LabBadge labels={labels} />}
      </span>
    </li>
  );
}

export function OverviewPanel({ labels, providers, onShowMatches }: { labels: IntelLabels; providers: Load<ProviderItem[]>; onShowMatches: () => void }) {
  const { request } = useSession();
  const t = labels.summary;
  const [retry, setRetry] = useState(0);
  const summary = useLoad<Summary>((s) => getSummary(request, s), [request, retry]);

  if (summary.status === "loading") {
    return (
      <div role="status" data-testid="intel-loading" className="space-y-3">
        <p className="sr-only">{labels.indicators.loading}</p>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <Skeleton className="h-32" />
          <Skeleton className="h-32" />
          <Skeleton className="h-32" />
          <Skeleton className="h-32" />
        </div>
      </div>
    );
  }

  if (summary.status === "error") {
    const down = isUnavailable(summary.failure);
    return (
      <FailurePanel
        testId={down ? "intel-unavailable" : "intel-error"}
        title={down ? labels.providers.states.unavailableTitle : labels.providers.states.errorTitle}
        body={down ? labels.providers.states.unavailableBody : errorMessage(labels.errors, summary.failure)}
        retryLabel={labels.providers.states.retry}
        retryTestId="intel-retry"
        onRetry={() => setRetry((n) => n + 1)}
      />
    );
  }

  const s = summary.data;
  const names = providerNames(providers);
  const labProvider = providers.status === "ready" && providers.data.some((p) => p.is_synthetic && p.enabled);
  const labData = labProvider || s.recent_matches.some((m) => m.is_synthetic);
  const types = INDICATOR_TYPES.filter((k) => (s.active_by_type[k] ?? 0) > 0);

  return (
    <div className="space-y-6" data-testid="intel-overview-state" data-state="ready">
      {s.stale_providers.length > 0 && (
        <Notice tone="warning" testId="intel-stale-warning" live={false}>
          <p className="font-medium">{t.staleTitle}</p>
          <p className="mt-1">{t.staleBody}</p>
          <ul className="mt-2 list-disc space-y-0.5 pl-5">
            {s.stale_providers.map((p) => (
              <li key={p.id} data-testid="intel-stale-provider" data-id={p.id} className="[overflow-wrap:anywhere]">
                {format(t.staleItem, { name: p.name, when: p.last_success_at ? formatDateTime(p.last_success_at) : labels.never })}
              </li>
            ))}
          </ul>
        </Notice>
      )}

      {labData && (
        <Notice tone="warning" testId="intel-lab-note" live={false}>
          {labels.labNote}
        </Notice>
      )}

      {s.indicators_total === 0 && (
        <Notice tone="info" testId="intel-empty-hint" live={false}>
          {labels.emptyHint}
        </Notice>
      )}

      <section aria-label={t.label} className="space-y-4" data-testid="intel-summary">
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <Stat label={t.activeIndicators} value={String(s.indicators_active)} note={format(t.indicatorsOf, { n: s.indicators_total })} testId="summary-active-indicators" />
          <Stat label={t.matches} value={String(s.matches_active)} note={format(t.matchesOf, { n: s.matches_total })} testId="summary-matches" />
          <Stat label={t.signals} value={String(s.intel_signals)} note={t.signalsNote} testId="summary-signals" />
          <Stat
            label={t.vulns}
            value={String(s.vulnerabilities)}
            note={s.kev_catalog_version ? `${t.vulnsNote} · ${format(t.catalogVersion, { version: s.kev_catalog_version })}` : t.vulnsNote}
            testId="summary-vulns"
          />
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="card-surface p-5">
            <Eyebrow>{t.lastUpdate}</Eyebrow>
            <p className="mt-2 font-mono text-sm text-fg" data-testid="summary-last-update">
              {s.last_update_at ? formatDateTime(s.last_update_at) : labels.never}
            </p>
            <p className="mt-2 font-mono text-xs text-muted">{format(t.enabled, { n: s.providers_enabled })}</p>
          </div>

          <div className="card-surface p-5">
            <Eyebrow>{t.providerHealth}</Eyebrow>
            <ul className="mt-3 flex flex-wrap gap-1.5" aria-label={t.providerHealth} data-testid="provider-health">
              {PROVIDER_STATUSES.map((status) => (
                <li key={status} data-status={status} data-count={s.providers_by_status[status] ?? 0}>
                  <ProviderStatusChip status={status} labels={labels} testId="provider-health-chip" count={s.providers_by_status[status] ?? 0} />
                </li>
              ))}
            </ul>
          </div>

          <div className="card-surface p-5">
            <Eyebrow>{t.byType}</Eyebrow>
            {types.length === 0 ? (
              <p className="mt-2 text-sm text-muted" data-testid="summary-by-type-empty">
                {t.byTypeNone}
              </p>
            ) : (
              <ul className="mt-3 flex flex-wrap gap-1.5" data-testid="summary-by-type">
                {types.map((k) => (
                  <li key={k} data-type={k} data-count={s.active_by_type[k]}>
                    <Chip tone="muted">
                      {labels.types[k]} {s.active_by_type[k]}
                    </Chip>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </section>

      <section aria-label={t.recent} className="card-surface p-5 sm:p-6" data-testid="intel-recent">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-xl font-semibold text-fg">{t.recent}</h2>
          <button type="button" onClick={onShowMatches} className="font-mono text-xs tracking-wide text-primary uppercase underline-offset-2 hover:underline" data-testid="intel-view-matches">
            {t.viewAll}
          </button>
        </div>
        {s.recent_matches.length === 0 ? (
          <p className="mt-3 max-w-3xl text-sm leading-relaxed text-muted" data-testid="recent-matches-empty">
            {t.recentNone}
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-line" data-testid="recent-matches">
            {s.recent_matches.map((m) => (
              <RecentMatch key={m.id} match={m} labels={labels} names={names} />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
