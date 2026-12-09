"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import { getIncident, isNotFound, isUnavailable, isUuid, summaryOf, titleOf, type IncidentDetail, type UserRef } from "@/lib/incidents";

import { Skeleton } from "../telemetry/shared";
import { Notice } from "../ui/primitives";
import { ActionsPanel } from "./actions-panel";
import { EntitiesSection, MitreSection, SignalsSection } from "./detail-sections";
import { EvidenceSection } from "./evidence-panel";
import { RiskBreakdown } from "./risk-breakdown";
import { FailurePanel, LINK_BUTTON, OriginBadge, riskText, SeverityChip, StatusChip, type IncidentLabels, type Load } from "./shared";
import { TimelineSection } from "./timeline";

function Fact({ label, children, testId }: { label: string; children: ReactNode; testId?: string }) {
  return (
    <div className="min-w-0">
      <dt className="font-mono text-[10px] tracking-widest text-muted uppercase">{label}</dt>
      <dd className="mt-1 text-sm break-words text-fg" data-testid={testId}>
        {children}
      </dd>
    </div>
  );
}

function BackLink({ labels, href }: { labels: IncidentLabels; href: string }) {
  return (
    <Link href={href} className={LINK_BUTTON} data-testid="incident-back">
      <span aria-hidden>←</span> {labels.detail.back}
    </Link>
  );
}

function NotFound({ labels, backHref }: { labels: IncidentLabels; backHref: string }) {
  const t = labels.detail;
  return (
    <div className="space-y-6" data-testid="incident-state" data-state="not_found">
      <div className="card-surface p-6 sm:p-8" role="status" data-testid="incident-not-found">
        <p className="font-display text-xl font-semibold text-fg">{t.notFoundTitle}</p>
        <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">{t.notFoundBody}</p>
      </div>
      <BackLink labels={labels} href={backHref} />
    </div>
  );
}

function Header({ detail, labels, locale }: { detail: IncidentDetail; labels: IncidentLabels; locale: string }) {
  const t = labels.detail;
  const rules = labels.rules as Record<string, string>;
  return (
    <header className="card-surface p-5 sm:p-6" data-testid="incident-header">
      <div className="flex flex-wrap items-center gap-2">
        <StatusChip status={detail.status} labels={labels} />
        <SeverityChip severity={detail.severity} labels={labels} />
        {detail.severity_overridden && (
          <span className="font-mono text-[11px] text-warning" data-testid="incident-overridden">
            {labels.overriddenBadge} · {format(t.computedSeverity, { severity: labels.severity[detail.computed_severity] })}
          </span>
        )}
        <OriginBadge origin={detail.origin} labels={labels} />
        <span className="ml-auto font-mono text-[10px] text-muted" data-testid="incident-version" title="expected_version">
          {format(t.version, { n: detail.version })}
        </span>
      </div>

      <h2 className="mt-4 font-display text-2xl leading-snug font-semibold tracking-tight text-balance text-fg sm:text-3xl [overflow-wrap:anywhere]" data-testid="incident-title">
        {titleOf(detail, locale)}
      </h2>
      <p className="mt-1.5 font-mono text-xs text-muted [overflow-wrap:anywhere]">{rules[detail.rule_id] ?? detail.rule_id}</p>

      <p className="mt-4 max-w-4xl text-sm leading-relaxed text-fg [overflow-wrap:anywhere]" data-testid="incident-summary">
        {summaryOf(detail, locale)}
      </p>
      <p className="mt-2 font-mono text-[11px] text-muted [overflow-wrap:anywhere]" data-testid="incident-basis">
        {t.basisLabel}: {format(t.basis, { rule: detail.rule_id, ruleVersion: detail.rule_version, config: detail.config_version })}
      </p>

      <dl className="mt-6 grid gap-x-6 gap-y-4 border-t border-line pt-5 sm:grid-cols-2 lg:grid-cols-4">
        <Fact label={t.riskScore} testId="incident-risk">
          <span className="font-display text-2xl font-semibold">{riskText(detail.risk_score, labels)}</span>
        </Fact>
        <Fact label={t.evidenceStrength} testId="incident-evidence-strength">
          <span className="font-mono">
            {detail.evidence_strength.toFixed(2)} · {labels.heuristic}
          </span>
        </Fact>
        <Fact label={t.anchor} testId="incident-anchor">
          <span className="font-mono text-xs break-all">{detail.anchor_ip}</span>
        </Fact>
        <Fact label={t.assignee} testId="incident-assignee">
          {detail.assignee ? detail.assignee.display_name : <span className="text-muted">{labels.unassigned}</span>}
        </Fact>
        <Fact label={t.observed}>
          <span className="font-mono text-xs">
            {formatDateTime(detail.first_observed_at)}
            <br />→ {formatDateTime(detail.last_observed_at)}
          </span>
        </Fact>
        <Fact label={t.created}>
          <span className="font-mono text-xs">{formatDateTime(detail.created_at)}</span>
        </Fact>
        <Fact label={t.updated}>
          <span className="font-mono text-xs">{formatDateTime(detail.updated_at)}</span>
        </Fact>
        <Fact label={t.disposition} testId="incident-disposition">
          {detail.disposition ? (
            <>
              {labels.dispositions[detail.disposition]}
              {detail.disposition_by && detail.disposition_at && (
                <span className="mt-0.5 block text-xs text-muted">
                  {format(t.dispositionBy, { who: detail.disposition_by.display_name, when: formatDateTime(detail.disposition_at) })}
                </span>
              )}
            </>
          ) : (
            <span className="text-muted">{t.dispositionNone}</span>
          )}
        </Fact>
        {detail.resolved_at && (
          <Fact label={t.resolvedAt}>
            <span className="font-mono text-xs">{formatDateTime(detail.resolved_at)}</span>
          </Fact>
        )}
        {detail.closed_at && (
          <Fact label={t.closedAt}>
            <span className="font-mono text-xs">{formatDateTime(detail.closed_at)}</span>
          </Fact>
        )}
        {detail.closure_reason && (
          <Fact label={t.closureReason} testId="incident-closure-reason">
            <span className="whitespace-pre-wrap">{detail.closure_reason}</span>
          </Fact>
        )}
      </dl>
      {detail.disposition && <p className="mt-4 text-xs leading-relaxed text-muted">{t.dispositionNote}</p>}
    </header>
  );
}

type DetailProps = { id: string; labels: IncidentLabels; locale: string; backHref?: string };

function Loaded({ id, labels, locale, backHref }: DetailProps & { backHref: string }) {
  const { request } = useSession();
  const [state, setState] = useState<Load<IncidentDetail>>({ status: "loading" });
  const [reloadKey, setReloadKey] = useState(0);
  const [timelineKey, setTimelineKey] = useState(0);
  const [conflict, setConflict] = useState(false);
  const t = labels.detail;

  useEffect(() => {
    const ctrl = new AbortController();
    void getIncident(request, id, ctrl.signal).then((r) => {
      if (!ctrl.signal.aborted) setState(r.ok ? { status: "ready", data: r.data } : { status: "error", failure: r.failure });
    });
    return () => ctrl.abort();
  }, [request, id, reloadKey]);

  /** Refetches detail, timeline and evidence (never retries a rejected action on its own). */
  const reload = useCallback(() => {
    setConflict(false);
    setReloadKey((n) => n + 1);
    setTimelineKey((n) => n + 1);
  }, []);

  const retry = useCallback(() => {
    setState({ status: "loading" });
    reload();
  }, [reload]);

  const onUpdated = useCallback((detail: IncidentDetail) => {
    setConflict(false);
    setState({ status: "ready", data: detail });
    setTimelineKey((n) => n + 1);
  }, []);
  const onNoteAdded = useCallback(() => setTimelineKey((n) => n + 1), []);
  const onConflict = useCallback(() => setConflict(true), []);

  if (state.status === "loading") {
    return (
      <div role="status" className="space-y-3" data-testid="incident-state" data-state="loading">
        <div data-testid="incident-loading" className="space-y-3">
          <p className="sr-only">{t.loading}</p>
          <Skeleton className="h-40" />
          <Skeleton className="h-64" />
        </div>
      </div>
    );
  }

  if (state.status === "error") {
    const f = state.failure;
    if (isNotFound(f)) return <NotFound labels={labels} backHref={backHref} />;
    const unavailable = isUnavailable(f);
    return (
      <div className="space-y-6" data-testid="incident-state" data-state="error">
        <FailurePanel
          testId={unavailable ? "incident-unavailable" : "incident-error"}
          title={unavailable ? t.unavailableTitle : t.errorTitle}
          body={unavailable ? t.unavailableBody : errorMessage(labels.errors, f)}
          retryLabel={t.retry}
          retryTestId="incident-retry"
          onRetry={retry}
        />
        <BackLink labels={labels} href={backHref} />
      </div>
    );
  }

  const detail = state.data;
  const known: UserRef[] = [detail.assignee, detail.disposition_by].filter((u): u is UserRef => u !== null);

  return (
    <div className="space-y-6" data-testid="incident-state" data-state="ready" data-version={detail.version}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <BackLink labels={labels} href={backHref} />
      </div>

      <Notice tone="info" testId="incident-not-compromise" live={false}>
        {t.notCompromise}
      </Notice>
      {detail.is_synthetic && (
        <Notice tone="warning" testId="incident-lab-note" live={false}>
          {labels.labNote}
        </Notice>
      )}

      <Header detail={detail} labels={labels} locale={locale} />
      <Link href={`/orbital?incident=${detail.id}`} className="inline-flex min-h-11 items-center rounded-md border border-line-strong px-4 text-sm text-primary" data-testid="incident-orbital-link">{t.orbital} ↗</Link>

      {detail.related_incident_id && (
        <Notice tone="info" testId="incident-related" live={false}>
          <span className="font-medium">{t.relatedIncident}.</span> {t.relatedIncidentBody}{" "}
          <Link href={`/incidents/${detail.related_incident_id}`} className="text-primary underline underline-offset-2" data-testid="incident-related-link">
            {t.relatedOpen}
          </Link>
        </Notice>
      )}

      <div className="soc-investigation grid gap-6 xl:grid-cols-[minmax(0,1fr)_23rem] xl:items-start">
        <aside className="min-w-0 xl:col-start-2 xl:row-start-1">
          <ActionsPanel detail={detail} labels={labels} conflict={conflict} onReload={reload} onUpdated={onUpdated} onConflict={onConflict} onNoteAdded={onNoteAdded} />
        </aside>
        <div className="min-w-0 space-y-6 xl:col-start-1 xl:row-start-1">
          <RiskBreakdown detail={detail} labels={labels} locale={locale} />
          <SignalsSection detail={detail} labels={labels} locale={locale} />
          <div className="grid gap-6 lg:grid-cols-2">
            <EntitiesSection detail={detail} labels={labels} />
            <MitreSection detail={detail} labels={labels} />
          </div>
          <TimelineSection id={id} reloadKey={timelineKey} labels={labels} locale={locale} known={known} />
          <EvidenceSection id={id} reloadKey={reloadKey} labels={labels} locale={locale} />
        </div>
      </div>
    </div>
  );
}

/** Incident case page. The id is validated before any request is made. */
export function IncidentDetailView({ id, labels, locale, backHref = "/incidents" }: DetailProps) {
  if (!isUuid(id)) return <NotFound labels={labels} backHref={backHref} />;
  return <Loaded id={id} labels={labels} locale={locale} backHref={backHref} />;
}
