"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import {
  AUDIT_ACTION_PREFIXES,
  AUDIT_OUTCOMES,
  AUDIT_PAGE_SIZE,
  EMPTY_AUDIT_FILTERS,
  fetchAudit,
  listUsers,
  type AuditFilters,
  type AuditItem,
  type AuditPage,
} from "@/lib/admin";
import { apiFailureCode, type ApiFailure } from "@/lib/api";
import type { UserOut } from "@/lib/auth";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import type { Dictionary } from "@/i18n/dictionaries/tr";

import { Skeleton } from "../telemetry/shared";
import { DataTable, type Column } from "../ui/data-table";
import { Button, Chip, SelectField } from "../ui/primitives";

export type AuditLabels = Dictionary["admin"]["audit"];

type State = { status: "loading" } | { status: "ready"; page: AuditPage } | { status: "error"; failure: ApiFailure };

/** Steering a playback has many words on the server and one here; a code without words is shown as it is. */
const actionName = (names: Record<string, string>, code: string) => names[code] ?? (code.startsWith("ml.replay_") ? names["ml.replay_control"] : undefined) ?? code;
const OUTCOME_TONE = { success: "success", failure: "danger", denied: "warning" } as const;

function shortId(id: string): string {
  return id.length > 13 ? `${id.slice(0, 8)}…` : id;
}

export function AuditView({ labels }: { labels: AuditLabels }) {
  const { request } = useSession();
  const [filters, setFilters] = useState<AuditFilters>(EMPTY_AUDIT_FILTERS);
  const [offset, setOffset] = useState(0);
  const [state, setState] = useState<State>({ status: "loading" });
  const [users, setUsers] = useState<UserOut[]>([]);
  const [reload, setReload] = useState(0);
  const t = labels;

  // Users are only used to turn actor / target ids into names; the log works without them.
  useEffect(() => {
    const ctrl = new AbortController();
    void listUsers(request, ctrl.signal).then((r) => {
      if (!ctrl.signal.aborted && r.ok) setUsers(r.data.items);
    });
    return () => ctrl.abort();
  }, [request]);

  useEffect(() => {
    const ctrl = new AbortController();
    void fetchAudit(request, filters, offset, ctrl.signal).then((result) => {
      if (ctrl.signal.aborted) return;
      setState(result.ok ? { status: "ready", page: result.data } : { status: "error", failure: result.failure });
    });
    return () => ctrl.abort();
  }, [request, filters, offset, reload]);

  const names = useMemo(() => new Map(users.map((u) => [u.id, u.username])), [users]);

  const actorName = useCallback(
    (item: AuditItem): string => {
      if (item.actor_type === "anonymous" || item.actor_id === "anonymous") return t.anonymous;
      if (item.actor_type === "system") return t.system;
      return names.get(item.actor_id) ?? shortId(item.actor_id);
    },
    [names, t.anonymous, t.system],
  );

  const change = (next: Partial<AuditFilters>) => {
    setFilters((f) => ({ ...f, ...next }));
    setOffset(0);
    setState((prev) => (prev.status === "ready" ? prev : { status: "loading" }));
  };

  const columns: Column<AuditItem>[] = [
    {
      key: "time",
      header: t.columns.time,
      className: "font-mono text-xs",
      cell: (i) => <span className="text-right md:text-left lg:whitespace-nowrap">{formatDateTime(i.occurred_at)}</span>,
    },
    {
      key: "actor",
      header: t.columns.actor,
      className: "text-sm",
      cell: (i) => (
        <span className="min-w-0 text-right break-all md:text-left" data-testid="audit-actor">
          {actorName(i)}
        </span>
      ),
    },
    {
      key: "action",
      header: t.columns.action,
      cell: (i) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block text-sm text-fg" data-testid="audit-action-label" title={i.action}>
            {actionName(t.actions, i.action)}
          </span>
        </span>
      ),
    },
    {
      key: "target",
      header: t.columns.target,
      className: "text-sm",
      cell: (i) => (
        <span className="min-w-0 text-right break-all md:text-left">
          {i.target_type ? (
            <>
              <span className="font-mono text-[11px] text-muted">{i.target_type}</span>{" "}
              {i.target_id ? <span>{names.get(i.target_id) ?? shortId(i.target_id)}</span> : null}
            </>
          ) : (
            "—"
          )}
        </span>
      ),
    },
    {
      key: "outcome",
      header: t.columns.outcome,
      cell: (i) => {
        const tone = (OUTCOME_TONE as Record<string, "success" | "danger" | "warning">)[i.outcome] ?? "muted";
        return (
          <Chip tone={tone} testId="audit-outcome" data={i.outcome}>
            {(t.outcomes as Record<string, string>)[i.outcome] ?? i.outcome}
          </Chip>
        );
      },
    },
    {
      key: "details",
      header: t.columns.details,
      cell: (i) => <Details item={i} labels={t} />,
    },
  ];

  const actorOptions = [{ value: "", label: t.filters.anyActor }, ...users.map((u) => ({ value: u.id, label: u.username }))];
  const actionPrefixes = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1"
    ? [...AUDIT_ACTION_PREFIXES, "incident", "replay", "capture"] as const
    : AUDIT_ACTION_PREFIXES;

  return (
    <div className="space-y-6" data-testid="audit-state" data-state={state.status}>
      <form role="search" aria-label={t.filters.label} onSubmit={(e) => e.preventDefault()} className="card-surface grid gap-4 p-4 sm:grid-cols-2 sm:p-5 lg:grid-cols-[1fr_1fr_1fr_auto] lg:items-end">
        <SelectField
          label={t.filters.action}
          value={filters.action}
          onChange={(e) => change({ action: e.target.value })}
          options={[{ value: "", label: t.filters.anyAction }, ...actionPrefixes.map((p) => ({ value: p, label: t.prefixes[p] }))]}
          data-testid="audit-filter-action"
        />
        <SelectField
          label={t.filters.outcome}
          value={filters.outcome}
          onChange={(e) => change({ outcome: e.target.value })}
          options={[{ value: "", label: t.filters.anyOutcome }, ...AUDIT_OUTCOMES.map((o) => ({ value: o, label: t.outcomes[o] }))]}
          data-testid="audit-filter-outcome"
        />
        <SelectField
          label={t.filters.actor}
          value={filters.actor_id}
          onChange={(e) => change({ actor_id: e.target.value })}
          options={actorOptions}
          data-testid="audit-filter-actor"
        />
        <Button onClick={() => change(EMPTY_AUDIT_FILTERS)} data-testid="audit-reset" className="lg:mb-0.5">
          {t.filters.reset}
        </Button>
      </form>

      {state.status === "loading" && (
        <div role="status" data-testid="audit-loading" className="space-y-2">
          <p className="sr-only">{t.loading}</p>
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
        </div>
      )}

      {state.status === "error" && (
        <div role="alert" className="card-surface p-6 sm:p-8" data-testid="audit-error">
          <p className="font-display text-xl font-semibold text-danger">
            {state.failure.kind === "network" ? t.disconnectedTitle : t.errorTitle}
          </p>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">
            {state.failure.kind === "network" ? t.disconnectedBody : errorMessage(t.errors, state.failure)}
          </p>
          <p className="mt-4 font-mono text-xs text-fg">
            {t.errorCode}: {apiFailureCode(state.failure)}
          </p>
          <div className="mt-5">
            <Button onClick={() => setReload((n) => n + 1)}>{t.retry}</Button>
          </div>
        </div>
      )}

      {state.status === "ready" && (
        <section aria-label={t.title} className="space-y-4">
          {state.page.items.length === 0 ? (
            <p className="card-surface p-6 text-sm text-muted" role="status" data-testid="audit-empty">
              {t.empty}
            </p>
          ) : (
            <DataTable
              columns={columns}
              rows={state.page.items}
              rowKey={(i) => i.id}
              rowTestId="audit-row"
              testId="audit-table"
              label={t.title}
              rowAttrs={(i) => ({ "data-action": i.action, "data-outcome": i.outcome })}
            />
          )}

          <nav aria-label={t.paging} className="flex flex-wrap items-center justify-between gap-3">
            <p className="font-mono text-xs text-muted" role="status" data-testid="audit-summary">
              {state.page.total === 0
                ? "0"
                : format(t.summary, {
                    from: state.page.offset + 1,
                    to: Math.min(state.page.offset + state.page.items.length, state.page.total),
                    total: state.page.total,
                  })}
            </p>
            <div className="flex gap-2">
              <Button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - AUDIT_PAGE_SIZE))} data-testid="audit-prev">
                {t.previous}
              </Button>
              <Button
                disabled={state.page.offset + state.page.items.length >= state.page.total}
                onClick={() => setOffset(offset + AUDIT_PAGE_SIZE)}
                data-testid="audit-next"
              >
                {t.next}
              </Button>
              <Button onClick={() => setReload((n) => n + 1)} data-testid="audit-refresh">
                {t.refresh}
              </Button>
            </div>
          </nav>
        </section>
      )}
    </div>
  );
}

function Details({ item, labels: t }: { item: AuditItem; labels: AuditLabels }) {
  const entries = Object.entries(item.details);
  const total = entries.length + (item.request_id ? 1 : 0);
  if (total === 0) return <span className="text-muted">{t.noDetails}</span>;
  return (
    <details className="group w-full min-w-0 lg:min-w-[12rem]" data-testid="audit-details">
      <summary className="cursor-pointer list-none text-right font-mono text-[11px] tracking-wide text-primary uppercase marker:hidden md:text-left [&::-webkit-details-marker]:hidden">
        <span className="group-open:hidden">
          {t.showDetails} ({total})
        </span>
        <span className="hidden group-open:inline">{t.hideDetails}</span>
      </summary>
      <dl className="mt-2 grid grid-cols-[minmax(0,auto)_1fr] gap-x-3 gap-y-1 text-left font-mono text-[11px]">
        {entries.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="break-all text-muted">{k}</dt>
            <dd className="break-all text-fg">{v === null ? "null" : String(v)}</dd>
          </div>
        ))}
        {item.request_id && (
          <div className="contents">
            <dt className="text-muted">{t.requestId}</dt>
            <dd className="break-all text-fg">{item.request_id}</dd>
          </div>
        )}
      </dl>
    </details>
  );
}
