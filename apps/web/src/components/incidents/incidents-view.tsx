"use client";

import Link from "next/link";
import { useCallback, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { codeText } from "@/lib/code-text";
import { ALERT_ORIGINS } from "@/lib/detections";
import { errorMessage, failureDiagnostic } from "@/lib/error-messages";
import { fromControl, toControl } from "@/lib/clock-zone";
import { format, formatDateTime } from "@/lib/format";
import {
  DETECTOR_IDS,
  EMPTY_FILTERS,
  getSummary,
  incidentPath,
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

import { Icon } from "@/components/shell/icons";

import { FilterBar, ListSkeleton, SeverityDistribution, SeverityPill, StatePanel, StripCell, StripSkeleton } from "../ui/cc-module";
import { DataTable, type Column } from "../ui/data-table";
import { SelectField, TextField } from "../ui/primitives";
import { OriginBadge, riskText, StatusChip, useLoad, type IncidentLabels } from "./shared";

const fmtAction = (labels: IncidentLabels, action: string) => (labels.history as Record<string, string>)[action] ?? action;

function SummaryStrip({ summary, labels, locale }: { summary: Summary; labels: IncidentLabels; locale: string }) {
  const t = labels.summary;
  const c = summary.correlator;
  return (
    <section aria-label={t.label} className="cc-module-summary" data-testid="incidents-summary">
      <div className="cc-strip">
        <StripCell icon="clipboard" label={t.total}
          note={<span className="cc-cell-note" data-wrap>
            <span data-testid="summary-lab">{summary.by_origin.lab_simulation}</span> {t.lab} ·{" "}
            <span data-testid="summary-derived">{summary.by_origin.derived}</span> {t.derived}
            {ALERT_ORIGINS.filter((o) => summary.by_origin[o] > 0).map((o) => (
              <span key={o} data-testid={`summary-origin-${o}`}>{" · "}{summary.by_origin[o]} {labels.origin[o]}</span>
            ))}
          </span>}>
          <span className="cc-cell-value" data-testid="summary-total">{summary.total}</span>
        </StripCell>

        <StripCell icon="case" label={t.open}>
          <span className="cc-cell-value" data-testid="summary-open">{summary.open}</span>
          <dl className="cc-cell-dl">
            <div><dt>{t.assignedMe}</dt><dd data-testid="summary-assigned-me">{summary.assigned_to_me}</dd></div>
            <div><dt>{t.unassigned}</dt><dd data-testid="summary-unassigned">{summary.unassigned_open}</dd></div>
          </dl>
        </StripCell>

        <StripCell icon="list" label={t.byStatus}>
          <ul className="cc-legend-inline" aria-label={t.byStatus} data-testid="summary-status">
            {STATUSES.map((s) => (
              <li key={s} data-status={s} data-count={summary.by_status[s]}>{labels.status[s]} <b>{summary.by_status[s]}</b></li>
            ))}
          </ul>
        </StripCell>

        <StripCell icon="alert" label={t.bySeverity}>
          <SeverityDistribution order={SEVERITIES} counts={summary.by_severity} labels={labels.severity} testId="summary-severity"
            itemProps={(k) => ({ "data-open": summary.open_by_severity[k], title: format(t.openOf, { n: summary.open_by_severity[k] }) })} />
        </StripCell>

        <StripCell icon="cpu" label={t.correlator}
          note={<span className="cc-cell-note" data-wrap>
            {t.lastHeartbeat}: {formatDateTime(c.last_heartbeat_at)}
            <br />
            {t.configVersion}: {c.config_version ?? "—"}
          </span>}>
          <span className="cc-state-line" data-testid="correlator-status" data-state={c.state}>
            <span className="cc-source-dot" aria-hidden />{t.correlatorState[c.state]}
          </span>
        </StripCell>
      </div>

      <details className="cc-disclosure" data-testid="incident-activity-disclosure">
        <summary><Icon name="history" size={16} />{t.recent} <span className="cc-chip">{summary.recent_changes.length}</span>
          <Icon name="down" size={16} className="cc-disclosure-chevron" /></summary>
        {summary.recent_changes.length === 0 ? (
          <p className="cc-disclosure-empty" data-testid="recent-changes-empty">
            {t.recentNone}
          </p>
        ) : (
          <ul className="cc-activity" data-testid="recent-changes">
            {summary.recent_changes.map((r, i) => (
              <li key={`${r.incident_id}-${r.occurred_at}-${i}`} data-testid="recent-change" data-action={r.action}>
                <span className="cc-mono-muted">{formatDateTime(r.occurred_at)}</span>
                <span className="cc-activity-action">{fmtAction(labels, r.action)}</span>
                <Link href={`/incidents/${r.incident_id}`} className="cc-link">
                  {titleOf(r, locale)}
                </Link>
                <span className="cc-activity-actor">{r.actor_type === "user" ? t.actorUser : t.actorSystem}</span>
              </li>
            ))}
          </ul>
        )}
      </details>
    </section>
  );
}

export function IncidentsView({ labels, locale, initialFilters = EMPTY_FILTERS }: {
  labels: IncidentLabels; locale: string; initialFilters?: IncidentFilters;
}) {
  const { request } = useSession();
  const [reload, setReload] = useState(0);
  const [draft, setDraft] = useState(initialFilters);
  const [filters, setFilters] = useState(initialFilters);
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
      window.history.replaceState(null, "", incidentPath(draft));
    },
    [draft],
  );

  const reset = useCallback(() => {
    setDraft(EMPTY_FILTERS);
    setFilters(EMPTY_FILTERS);
    setOffset(0);
    window.history.replaceState(null, "", incidentPath(EMPTY_FILTERS));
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
            <span className="font-mono text-[11px] text-muted [overflow-wrap:anywhere]" data-code={i.rule_id}>{codeText(t.rules, i.rule_id, t.unknownValue)}</span>
            <OriginBadge origin={i.origin} labels={t} />
          </span>
        </span>
      ),
    },
    {
      key: "severity",
      header: t.columns.severityRisk,
      cell: (i) => (
        <span className="flex flex-col items-end gap-1 md:items-start">
          <SeverityPill severity={i.severity} label={t.severity[i.severity]} testId="incident-severity" />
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
        <Link href={incidentPath(filters, i.id)} className="cc-button" data-size="sm" data-testid="incident-open" aria-label={`${t.open}: ${titleOf(i, locale)}`}>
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
  const noMatch = filtered || offset > 0;
  return (
    <div className="cc-module" data-testid="incidents-state" data-state={page.status}>
      <div className="cc-banner">
        <Icon name="info" size={20} />
        <div className="min-w-0"><p className="cc-banner-lead" data-testid="incidents-not-compromise">{t.notCompromise}</p></div>
      </div>

      {summary.status === "ready" ? <SummaryStrip summary={summary.data} labels={t} locale={locale} />
        : summary.status === "loading" ? <StripSkeleton cells={5} label={t.summary.label} /> : null}
      {summary.status === "ready" && summary.data.by_origin.lab_simulation > 0 && (
        <div className="cc-banner" data-tone="lab" data-testid="incidents-lab-note">
          <Icon name="flask" size={20} /><div className="min-w-0"><p>{t.labNote}</p></div>
        </div>
      )}

      {filters.signal_id && <p className="cc-scope">{t.signalScope}</p>}
      <FilterBar label={t.filters.label} testId="incidents-filters" onSubmit={apply} moreLabel={t.filters.more}
        moreActive={[filters.origin, filters.rule, filters.detector, filters.since, filters.until].filter(Boolean).length}
        actions={<>
          <button type="submit" className="cc-button" data-variant="primary" data-testid="filter-apply">{t.filters.apply}</button>
          <button type="button" className="cc-button" onClick={reset} data-testid="filter-reset">{t.filters.reset}</button>
        </>}
        more={<>
        <SelectField label={t.filters.detector} value={draft.detector} options={options(DETECTOR_IDS, (d) => t.detectors[d])} onChange={(e) => set("detector", e.target.value)} data-testid="filter-detector" />
        <SelectField label={t.filters.rule} value={draft.rule} options={options(RULE_IDS, (r) => t.rules[r])} onChange={(e) => set("rule", e.target.value)} data-testid="filter-rule" />
        <SelectField label={t.filters.origin} value={draft.origin} options={options(SIGNAL_ORIGINS, (o) => t.origin[o])} onChange={(e) => set("origin", e.target.value)} data-testid="filter-origin" />
        <TextField label={t.filters.since} type="datetime-local" value={toControl(draft.since)} onChange={(e) => set("since", fromControl(e.target.value))} data-testid="filter-since" />
        <TextField label={t.filters.until} type="datetime-local" value={toControl(draft.until)} onChange={(e) => set("until", fromControl(e.target.value))} data-testid="filter-until" />
        </>}>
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
        <SelectField
          label={t.filters.sort}
          value={draft.sort}
          options={SORT_KEYS.map((k) => ({ value: k, label: t.filters.sorts[k] }))}
          onChange={(e) => set("sort", e.target.value)}
          data-testid="filter-sort"
        />
      </FilterBar>

      {page.status === "loading" && <ListSkeleton label={t.loading} testId="incidents-loading" />}

      {failed && (
        <StatePanel tone="error" icon="alert"
          testId={isUnavailable(page.failure) ? "incidents-unavailable" : "incidents-error"}
          title={isUnavailable(page.failure) ? t.states.unavailableTitle : t.states.errorTitle}
          body={isUnavailable(page.failure) ? t.states.unavailableBody : errorMessage(t.errors, page.failure)}
          action={<button type="button" className="cc-button" onClick={() => setReload((n) => n + 1)} data-testid="incidents-retry">
            <Icon name="refresh" size={14} />{t.states.retry}</button>}>
          <details className="cc-diagnostic" data-testid="incidents-diagnostic">
            <summary>{t.states.diagnostic}</summary>
            <code>{failureDiagnostic(page.failure)}</code>
          </details>
        </StatePanel>
      )}

      {page.status === "ready" && page.data.items.length === 0 && (
        <StatePanel tone="empty" icon={noMatch ? "search" : "case"} testId={noMatch ? "incidents-no-match" : "incidents-empty"}
          title={noMatch ? t.states.noMatchTitle : t.states.emptyTitle}
          body={noMatch ? t.states.noMatchBody : t.states.emptyBody} />
      )}

      {page.status === "ready" && page.data.items.length > 0 && (
        <section aria-label={t.title} className="cc-panel cc-datatable cc-records">
          <DataTable
            columns={columns}
            rows={page.data.items}
            rowKey={(i) => i.id}
            rowTestId="incident-row"
            label={t.title}
            testId="incidents-table"
            rowAttrs={(i) => ({ "data-id": i.id, "data-status": i.status, "data-severity": i.severity, "data-origin": i.origin })}
          />
          <nav aria-label={t.paging} className="cc-panel-foot">
            <p className="cc-mono-muted" role="status" data-testid="incidents-page-summary">
              {format(t.pageSummary, { from: page.data.offset + 1, to: page.data.offset + page.data.items.length, total: page.data.total })}
            </p>
            <div className="cc-pager">
              <button type="button" className="cc-button" data-size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} data-testid="incidents-prev">
                {t.prev}
              </button>
              <button type="button" className="cc-button" data-size="sm" disabled={offset + PAGE_SIZE >= page.data.total} onClick={() => setOffset(offset + PAGE_SIZE)} data-testid="incidents-next">
                {t.next}
              </button>
              <button type="button" className="cc-button" data-size="sm" onClick={() => setReload((n) => n + 1)} data-testid="incidents-refresh">
                <Icon name="refresh" size={14} />{t.refresh}
              </button>
            </div>
          </nav>
        </section>
      )}
    </div>
  );
}
