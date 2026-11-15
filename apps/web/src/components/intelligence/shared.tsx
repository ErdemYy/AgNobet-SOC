"use client";

import type { ReactNode } from "react";

import type { Dictionary } from "@/i18n/dictionaries/tr";
import type { ApiFailure } from "@/lib/api";
import { errorMessage } from "@/lib/error-messages";
import { format } from "@/lib/format";
import { isUnavailable, type MatchMethod, type ProviderItem, type ProviderStatus } from "@/lib/intelligence";

import { Skeleton } from "../telemetry/shared";
import { Button, Chip } from "../ui/primitives";
import { FailurePanel, type Load } from "../incidents/shared";

export { CardSection, Eyebrow, FailurePanel, LINK_BUTTON, shortHash, useLoad } from "../incidents/shared";
export type { Load } from "../incidents/shared";

export type IntelLabels = Dictionary["intelligence"];

const PROVIDER_TONE: Record<ProviderStatus, "muted" | "primary" | "warning" | "success" | "danger"> = {
  unconfigured: "warning",
  configured: "primary",
  healthy: "success",
  degraded: "warning",
  failed: "danger",
  disabled: "muted",
};

export function ProviderStatusChip({ status, labels, testId = "provider-status", count }: { status: ProviderStatus; labels: IntelLabels; testId?: string; count?: number }) {
  return (
    <Chip tone={PROVIDER_TONE[status]} testId={testId} data={status}>
      {labels.providerStatus[status]}
      {count !== undefined && ` ${count}`}
    </Chip>
  );
}

export function LabBadge({ labels }: { labels: IntelLabels }) {
  return (
    <Chip tone="muted" testId="intel-lab-badge" data="lab">
      {labels.labBadge}
    </Chip>
  );
}

/** Non-exact methods are visibly different from exact ones; the label never says "exact" for them. */
export function MethodChip({ method, labels }: { method: MatchMethod; labels: IntelLabels }) {
  return (
    <Chip tone={method === "exact" ? "primary" : "warning"} testId="match-method" data={method}>
      {labels.matches.methods[method]}
    </Chip>
  );
}

/** Looks up a label by backend value; unknown values fall back to the raw (text-rendered) value. */
export const labelFor = (map: object, key: string | null | undefined): string => {
  if (key === null || key === undefined || key === "") return "—";
  const v = (map as Record<string, unknown>)[key];
  return typeof v === "string" ? v : key;
};

export const providerNames = (providers: Load<ProviderItem[]>): ReadonlyMap<string, string> =>
  new Map(providers.status === "ready" ? providers.data.map((p) => [p.id, p.name] as const) : []);

/** Option list for a "provider" filter from the loaded providers (empty value = any). */
export const providerOptions = (providers: Load<ProviderItem[]>, any: string) => [
  { value: "", label: any },
  ...(providers.status === "ready" ? providers.data.map((p) => ({ value: p.id, label: p.name })) : []),
];

export interface ExplorerStates {
  emptyTitle: string;
  emptyBody: string;
  noMatchTitle: string;
  noMatchBody: string;
  errorTitle: string;
  unavailableTitle: string;
  unavailableBody: string;
  retry: string;
}

interface PageLike<T> {
  items: T[];
  total: number;
  offset: number;
}

/**
 * Loading / error / unavailable / empty / no-match / table + pager for one
 * explorer. `prefix` drives every test id so each explorer stays addressable
 * (`indicators-loading`, `matches-no-match`, `vulns-next`, ...).
 */
export function ExplorerResults<T>({
  prefix,
  load,
  filtered,
  offset,
  pageSize,
  states,
  errors,
  paging,
  pagingLabel,
  loadingLabel,
  onOffset,
  onReload,
  children,
}: {
  prefix: string;
  load: Load<PageLike<T>>;
  filtered: boolean;
  offset: number;
  pageSize: number;
  states: ExplorerStates;
  errors: Record<string, string>;
  paging: IntelLabels["paging"];
  pagingLabel: string;
  loadingLabel: string;
  onOffset: (offset: number) => void;
  onReload: () => void;
  children: (items: T[]) => ReactNode;
}) {
  const failure: ApiFailure | null = load.status === "error" ? load.failure : null;
  const unavailable = failure !== null && isUnavailable(failure);
  return (
    <div className="space-y-4" data-testid={`${prefix}-state`} data-state={load.status}>
      {load.status === "loading" && (
        <div role="status" data-testid={`${prefix}-loading`} className="space-y-2">
          <p className="sr-only">{loadingLabel}</p>
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
        </div>
      )}

      {failure && (
        <FailurePanel
          testId={unavailable ? `${prefix}-unavailable` : `${prefix}-error`}
          title={unavailable ? states.unavailableTitle : states.errorTitle}
          body={unavailable ? states.unavailableBody : errorMessage(errors, failure)}
          retryLabel={states.retry}
          retryTestId={`${prefix}-retry`}
          onRetry={onReload}
        />
      )}

      {load.status === "ready" && load.data.items.length === 0 && (
        <div className="card-surface p-6 sm:p-8" role="status" data-testid={filtered || offset > 0 ? `${prefix}-no-match` : `${prefix}-empty`}>
          <p className="font-display text-xl font-semibold text-fg">{filtered || offset > 0 ? states.noMatchTitle : states.emptyTitle}</p>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted [overflow-wrap:anywhere]">{filtered || offset > 0 ? states.noMatchBody : states.emptyBody}</p>
        </div>
      )}

      {load.status === "ready" && load.data.items.length > 0 && (
        <>
          {children(load.data.items)}
          <nav aria-label={pagingLabel} className="flex flex-wrap items-center justify-between gap-3">
            <p className="font-mono text-xs text-muted" role="status" data-testid={`${prefix}-page-summary`}>
              {format(paging.pageSummary, { from: load.data.offset + 1, to: load.data.offset + load.data.items.length, total: load.data.total })}
            </p>
            <div className="flex gap-2">
              <Button disabled={offset === 0} onClick={() => onOffset(Math.max(0, offset - pageSize))} data-testid={`${prefix}-prev`}>
                {paging.prev}
              </Button>
              <Button disabled={offset + pageSize >= load.data.total} onClick={() => onOffset(offset + pageSize)} data-testid={`${prefix}-next`}>
                {paging.next}
              </Button>
              <Button onClick={onReload} data-testid={`${prefix}-refresh`}>
                {paging.refresh}
              </Button>
            </div>
          </nav>
        </>
      )}
    </div>
  );
}

/** The two apply/reset buttons that end every filter form. */
export function FilterButtons({ apply, reset, onReset }: { apply: string; reset: string; onReset: () => void }) {
  return (
    <div className="flex items-end gap-2 sm:col-span-2 lg:col-span-3 lg:justify-end">
      <Button type="submit" variant="primary" data-testid="filter-apply">
        {apply}
      </Button>
      <Button onClick={onReset} data-testid="filter-reset">
        {reset}
      </Button>
    </div>
  );
}
