"use client";

import Link from "next/link";
import { useCallback, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { errorMessage, failureDiagnostic } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import {
  DETECTOR_IDS,
  EMPTY_FILTERS,
  getSummary,
  isFiltered,
  isUnavailable,
  listIncidents,
  PAGE_SIZE,
  RULE_IDS,
  SEVERITIES,
  SIGNAL_ORIGINS,
  SORT_KEYS,
  STATUSES,
  titleOf,
  type IncidentFilters,
  type IncidentItem,
  type IncidentPage,
  type Summary,
} from "@/lib/incidents";

import { Skeleton } from "../telemetry/shared";
import { DataTable, type Column } from "../ui/data-table";
import { Button, Chip, Notice, SelectField, TextField } from "../ui/primitives";
import { FailurePanel, Eyebrow, LabBadge, LINK_BUTTON, riskText, SeverityChip, StatusChip, useLoad, type IncidentLabels } from "./shared";

const fmtAction = (labels: IncidentLabels, action: string) => (labels.history as Record<string, string>)[action] ?? action;

function SummaryCards({ summary, labels, locale }: { summary: Summary; labels: IncidentLabels; locale: string }) {
  const t = labels.summary;
  const maxSeverity = Math.max(1, ...SEVERITIES.map((k) => summary.by_severity[k]));
  const c = summary.correlator;
  return (
    <section aria-label={t.label} className="space-y-4" data-testid="incidents-summary">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <div className="card-surface p-5">
          <Eyebrow>{t.total}</Eyebrow>
          <p className="mt-2 font-display text-4xl font-semibold text-fg" data-testid="summary-total">
            {summary.total}
          </p>
          <p className="mt-2 font-mono text-xs text-muted">
            <span data-testid="summary-open">{summary.open}</span> {t.open} ·{" "}
            <span data-testid="summary-lab">{summary.by_origin.lab_simulation}</span> {t.lab} ·{" "}
            <span data-testid="summary-derived">{summary.by_origin.derived}</span> {t.derived}
          </p>
        </div>

        <div className="card-surface p-5">
          <Eyebrow>{t.open}</Eyebrow>
          <dl className="mt-3 space-y-2.5">
            <div className="flex items-baseline justify-between gap-3">
              <dt className="text-sm text-muted">{t.assignedMe}</dt>
              <dd className="font-display text-2xl font-semibold text-fg" data-testid="summary-assigned-me">
                {summary.assigned_to_me}
              </dd>
            </div>
            <div className="flex items-baseline justify-between gap-3">
              <dt className="text-sm text-muted">{t.unassigned}</dt>
              <dd className="font-display text-2xl font-semibold text-fg" data-testid="summary-unassigned">
                {summary.unassigned_open}
              </dd>
            </div>
          </dl>
          <ul className="mt-3 flex flex-wrap gap-1.5" aria-label={t.byStatus} data-testid="summary-status">
            {STATUSES.map((s) => (
              <li key={s} data-status={s} data-count={summary.by_status[s]}>
                <Chip tone="muted">
                  {labels.status[s]} {summary.by_status[s]}
                </Chip>
              </li>
            ))}
          </ul>
        </div>

        <div className="card-surface p-5">
          <Eyebrow>{t.bySeverity}</Eyebrow>
          <ul className="mt-3 space-y-1.5" data-testid="summary-severity">
            {SEVERITIES.map((k) => (
              <li
                key={k}
                className="grid grid-cols-[4.5rem_1fr_2rem] items-center gap-2 font-mono text-xs"
                data-severity={k}
                data-count={summary.by_severity[k]}
                data-open={summary.open_by_severity[k]}
              >
                <span className="text-muted">{labels.severity[k]}</span>
                <span className="h-1.5 rounded-full bg-line" aria-hidden>
                  <span className="block h-1.5 rounded-full bg-primary motion-safe:transition-[width]" style={{ width: `${(summary.by_severity[k] / maxSeverity) * 100}%` }} />
                </span>
                <span className="text-right text-fg" title={format(t.openOf, { n: summary.open_by_severity[k] })}>
                  {summary.by_severity[k]}
                </span>
              </li>
            ))}
          </ul>
        </div>

        <div className="card-surface p-5">
          <Eyebrow>{t.correlator}</Eyebrow>
          <div className="mt-3" data-testid="correlator-status" data-state={c.state}>
            <Chip tone={c.state === "active" ? "success" : c.state === "idle" ? "muted" : "warning"}>{t.correlatorState[c.state]}</Chip>
          </div>
          <p className="mt-3 font-mono text-[11px] leading-relaxed text-muted">
            {t.lastHeartbeat}: {formatDateTime(c.last_heartbeat_at)}
            <br />
            {t.configVersion}: {c.config_version ?? "—"}
          </p>
        </div>
      </div>

      <details className="card-surface p-5" data-testid="incident-activity-disclosure">
        <summary className="cursor-pointer font-mono text-xs text-muted">{t.recent} <span className="ml-2 text-fg">{summary.recent_changes.length}</span></summary>
        {summary.recent_changes.length === 0 ? (
          <p className="mt-2 text-sm text-muted" data-testid="recent-changes-empty">
            {t.recentNone}
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-line" data-testid="recent-changes">
            {summary.recent_changes.map((r, i) => (
              <li key={`${r.incident_id}-${r.occurred_at}-${i}`} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-2 text-sm" data-testid="recent-change" data-action={r.action}>
                <span className="font-mono text-[11px] whitespace-nowrap text-muted">{formatDateTime(r.occurred_at)}</span>
                <span className="font-mono text-xs text-fg">{fmtAction(labels, r.action)}</span>
                <Link href={`/incidents/${r.incident_id}`} className="min-w-0 text-primary underline-offset-2 [overflow-wrap:anywhere] hover:underline">
                  {titleOf(r, locale)}
                </Link>
                <span className="font-mono text-[10px] tracking-wider text-muted uppercase">{r.actor_type === "user" ? t.actorUser : t.actorSystem}</span>
              </li>
            ))}
          </ul>
        )}
      </details>
    </section>
  );
}

export function IncidentsView({ labels, locale, initialSignal = null, initialStatus = "" }: {
  labels: IncidentLabels; locale: string; initialSignal?: string | null; initialStatus?: IncidentFilters["status"];
}) {
  const { request } = useSession();
  const [reload, setReload] = useState(0);
  const initial = {...EMPTY_FILTERS, ...(initialSignal ? {signal_id: initialSignal} : {}), status: initialStatus};
  const [draft, setDraft] = useState<IncidentFilters>(initial);
  const [filters, setFilters] = useState<IncidentFilters>(initial);
  const [offset, setOffset] = useState(0);
  const t = labels;

  const summary = useLoad((s) => getSummary(request, s), [request, reload]);
  const page = useLoad<IncidentPage>((s) => listIncidents(request, filters, offset, s), [request, reload, filters, offset]);
  const filtered = isFiltered(filters);

  const apply = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      setOffset(0);
      setFilters(draft);
    },
    [draft],
  );

  const reset = useCallback(() => {
    setDraft(EMPTY_FILTERS);
    setFilters(EMPTY_FILTERS);
    setOffset(0);
    const url = new URL(window.location.href);
    if (url.searchParams.has("signal") || url.searchParams.has("status")) {
      url.searchParams.delete("signal");
      url.searchParams.delete("status");
      window.history.replaceState(null, "", url);
    }
  }, []);

  const columns: Column<IncidentItem>[] = [
    {
      key: "incident",
      header: t.columns.incident,
      cell: (i) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block text-sm text-fg" data-testid="incident-title">
            {titleOf(i, locale)}
          </span>
          <span className="mt-0.5 flex flex-wrap items-center justify-end gap-1.5 md:justify-start">
            <span className="font-mono text-[11px] text-muted [overflow-wrap:anywhere]">{(t.rules as Record<string, string>)[i.rule_id] ?? i.rule_id}</span>
            {i.is_synthetic && <LabBadge labels={t} />}
          </span>
        </span>
      ),
    },
    {
      key: "severity",
      header: t.columns.severityRisk,
      cell: (i) => (
        <span className="flex flex-col items-end gap-1 md:items-start">
          <SeverityChip severity={i.severity} labels={t} />
          <span className="font-mono text-[11px] text-muted" data-testid="incident-risk">
            {riskText(i.risk_score, t)}
          </span>
          {i.severity_overridden && <span className="font-mono text-[10px] text-warning">{t.overriddenBadge}</span>}
        </span>
      ),
    },
    {
      key: "status",
      header: `${t.columns.status} · ${t.columns.assignee}`,
      cell: (i) => (
        <span className="flex min-w-0 flex-col items-end gap-1 md:items-start">
          <StatusChip status={i.status} labels={t} />
          <span className={`min-w-0 text-right text-xs break-words md:text-left ${i.assignee ? "text-fg" : "text-muted"}`} data-testid="incident-assignee">
            {i.assignee ? i.assignee.display_name : t.unassigned}
          </span>
        </span>
      ),
    },
    {
      key: "observed",
      header: t.columns.observed,
      className: "font-mono text-xs",
      cell: (i) => (
        <span className="text-right md:text-left">
          <span className="block lg:whitespace-nowrap">
            {t.first}: {formatDateTime(i.first_observed_at)}
          </span>
          <span className="block text-muted lg:whitespace-nowrap">
            {t.last}: {formatDateTime(i.last_observed_at)}
          </span>
        </span>
      ),
    },
    {
      key: "entity",
      header: `${t.columns.entity} · ${t.columns.signals}`,
      className: "font-mono text-xs",
      cell: (i) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block break-all text-fg" data-testid="incident-entity-ip">
            {i.anchor_ip}
          </span>
          <span className="block text-muted">
            {t.columns.signals}: <span data-testid="incident-signal-count">{i.signal_count}</span>
          </span>
        </span>
      ),
    },
    {
      key: "actions",
      header: t.columns.actions,
      unlabeled: true,
      cell: (i) => (
        <Link href={`/incidents/${i.id}`} className={LINK_BUTTON} data-testid="incident-open" aria-label={`${t.open}: ${titleOf(i, locale)}`}>
          {t.open}
        </Link>
      ),
    },
  ];

  const options = <T extends string>(values: readonly T[], label: (v: T) => string, extra: { value: string; label: string }[] = []) => [
    { value: "", label: t.filters.any },
    ...extra,
    ...values.map((v) => ({ value: v, label: label(v) })),
  ];
  const set = <K extends keyof IncidentFilters>(key: K, value: string) => setDraft((d) => ({ ...d, [key]: value as IncidentFilters[K] }));

  const failed = page.status === "error";
  return (
    <div className="space-y-8" data-testid="incidents-state" data-state={page.status}>
      <Notice tone="info" testId="incidents-not-compromise" live={false}>
        {t.notCompromise}
      </Notice>

      {summary.status === "ready" && <SummaryCards summary={summary.data} labels={t} locale={locale} />}
      {summary.status === "ready" && summary.data.by_origin.lab_simulation > 0 && (
        <Notice tone="warning" testId="incidents-lab-note" live={false}>
          {t.labNote}
        </Notice>
      )}

      {filters.signal_id && <p className="text-sm text-muted">{t.signalScope}</p>}
      <form
        role="search"
        aria-label={t.filters.label}
        onSubmit={apply}
        className="card-surface grid gap-4 p-4 sm:grid-cols-2 sm:p-5 lg:grid-cols-4"
        data-testid="incidents-filters"
      >
        <SelectField
          label={t.filters.status}
          value={draft.status}
          options={options(STATUSES, (s) => t.status[s], [{ value: "open", label: t.filters.statusOpen }])}
          onChange={(e) => set("status", e.target.value)}
          data-testid="filter-status"
        />
        <SelectField label={t.filters.severity} value={draft.severity} options={options(SEVERITIES, (s) => t.severity[s])} onChange={(e) => set("severity", e.target.value)} data-testid="filter-severity" />
        <SelectField
          label={t.filters.assignee}
          value={draft.assignee}
          options={[
            { value: "", label: t.filters.any },
            { value: "me", label: t.filters.assigneeMe },
            { value: "unassigned", label: t.filters.assigneeUnassigned },
          ]}
          onChange={(e) => set("assignee", e.target.value)}
          data-testid="filter-assignee"
        />
        <SelectField label={t.filters.origin} value={draft.origin} options={options(SIGNAL_ORIGINS, (o) => t.origin[o])} onChange={(e) => set("origin", e.target.value)} data-testid="filter-origin" />
        <SelectField label={t.filters.rule} value={draft.rule} options={options(RULE_IDS, (r) => t.rules[r])} onChange={(e) => set("rule", e.target.value)} data-testid="filter-rule" />
        <SelectField label={t.filters.detector} value={draft.detector} options={options(DETECTOR_IDS, (d) => t.detectors[d])} onChange={(e) => set("detector", e.target.value)} data-testid="filter-detector" />
        <TextField label={t.filters.since} type="datetime-local" value={draft.since} onChange={(e) => set("since", e.target.value)} data-testid="filter-since" />
        <TextField label={t.filters.until} type="datetime-local" value={draft.until} onChange={(e) => set("until", e.target.value)} data-testid="filter-until" />
        <SelectField
          label={t.filters.sort}
          value={draft.sort}
          options={SORT_KEYS.map((k) => ({ value: k, label: t.filters.sorts[k] }))}
          onChange={(e) => set("sort", e.target.value)}
          data-testid="filter-sort"
        />
        <div className="flex items-end gap-2 sm:col-span-2 lg:col-span-3 lg:justify-end">
          <Button type="submit" variant="primary" data-testid="filter-apply">
            {t.filters.apply}
          </Button>
          <Button onClick={reset} data-testid="filter-reset">
            {t.filters.reset}
          </Button>
        </div>
      </form>

      {page.status === "loading" && (
        <div role="status" data-testid="incidents-loading" className="space-y-2">
          <p className="text-sm text-muted">{t.loading}</p>
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
        </div>
      )}

      {failed && (
        <FailurePanel
          testId={isUnavailable(page.failure) ? "incidents-unavailable" : "incidents-error"}
          title={isUnavailable(page.failure) ? t.states.unavailableTitle : t.states.errorTitle}
          body={isUnavailable(page.failure) ? t.states.unavailableBody : errorMessage(t.errors, page.failure)}
          diagnostic={{ label: t.states.diagnostic, code: failureDiagnostic(page.failure) }}
          retryLabel={t.states.retry}
          retryTestId="incidents-retry"
          onRetry={() => setReload((n) => n + 1)}
        />
      )}

      {page.status === "ready" && page.data.items.length === 0 && (
        <div className="card-surface p-6 sm:p-8" role="status" data-testid={filtered || offset > 0 ? "incidents-no-match" : "incidents-empty"}>
          <p className="font-display text-xl font-semibold text-fg">{filtered || offset > 0 ? t.states.noMatchTitle : t.states.emptyTitle}</p>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">{filtered || offset > 0 ? t.states.noMatchBody : t.states.emptyBody}</p>
        </div>
      )}

      {page.status === "ready" && page.data.items.length > 0 && (
        <section aria-label={t.title} className="space-y-4">
          <DataTable
            columns={columns}
            rows={page.data.items}
            rowKey={(i) => i.id}
            rowTestId="incident-row"
            label={t.title}
            testId="incidents-table"
            rowAttrs={(i) => ({ "data-id": i.id, "data-status": i.status, "data-severity": i.severity, "data-origin": i.origin })}
          />
          <nav aria-label={t.paging} className="flex flex-wrap items-center justify-between gap-3">
            <p className="font-mono text-xs text-muted" role="status" data-testid="incidents-page-summary">
              {format(t.pageSummary, { from: page.data.offset + 1, to: page.data.offset + page.data.items.length, total: page.data.total })}
            </p>
            <div className="flex gap-2">
              <Button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} data-testid="incidents-prev">
                {t.prev}
              </Button>
              <Button disabled={offset + PAGE_SIZE >= page.data.total} onClick={() => setOffset(offset + PAGE_SIZE)} data-testid="incidents-next">
                {t.next}
              </Button>
              <Button onClick={() => setReload((n) => n + 1)} data-testid="incidents-refresh">
                {t.refresh}
              </Button>
            </div>
          </nav>
        </section>
      )}
    </div>
  );
}
