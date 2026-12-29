"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { codeText } from "@/lib/code-text";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import { getIncident, isNotFound, isUnavailable, isUuid, summaryOf, titleOf, type IncidentDetail, type UserRef } from "@/lib/incidents";

import { Icon } from "@/components/shell/icons";

import { Skeleton } from "../telemetry/shared";
import { SeverityPill, StatePanel } from "../ui/cc-module";
import { ActionsPanel } from "./actions-panel";
import { EntitiesSection, MitreSection, SignalsSection } from "./detail-sections";
import { EvidenceSection } from "./evidence-panel";
import { RiskBreakdown } from "./risk-breakdown";
import { OriginBadge, StatusChip, type IncidentLabels, type Load } from "./shared";
import { TimelineSection } from "./timeline";

function Fact({ label, children, testId }: { label: string; children: ReactNode; testId?: string }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd data-testid={testId}>{children}</dd>
    </div>
  );
}

function BackLink({ labels, href }: { labels: IncidentLabels; href: string }) {
  return (
    <Link href={href} className="cc-button" data-size="sm" data-testid="incident-back">
      <Icon name="chevron" size={14} className="cc-flip" />{labels.detail.back}
    </Link>
  );
}

function NotFound({ labels, backHref }: { labels: IncidentLabels; backHref: string }) {
  const t = labels.detail;
  return (
    <div className="cc-module" data-testid="incident-state" data-state="not_found">
      <StatePanel tone="empty" icon="search" testId="incident-not-found" title={t.notFoundTitle} body={t.notFoundBody}
        action={<BackLink labels={labels} href={backHref} />} />
    </div>
  );
}

/** Case header, most important first: what it is, then status, risk and evidence side by side, then the dates. */
function Header({ detail, labels, locale }: { detail: IncidentDetail; labels: IncidentLabels; locale: string }) {
  const t = labels.detail;
  return (
    <header className="cc-panel cc-case" data-testid="incident-header">
      <div className="cc-case-main">
        <div className="cc-case-tags">
          <SeverityPill severity={detail.severity} label={labels.severity[detail.severity]} testId="incident-severity" />
          <span className="cc-chip" data-code={detail.rule_id}>{codeText(labels.rules, detail.rule_id, labels.unknownValue)}</span>
          <OriginBadge origin={detail.origin} labels={labels} />
          {detail.severity_overridden && (
            <span className="cc-case-override" data-testid="incident-overridden">
              {labels.overriddenBadge} · {format(t.computedSeverity, { severity: labels.severity[detail.computed_severity] })}
            </span>
          )}
        </div>
        <h2 data-testid="incident-title">{titleOf(detail, locale)}</h2>
        <p className="cc-case-summary" data-testid="incident-summary">{summaryOf(detail, locale)}</p>
      </div>

      <dl className="cc-case-key">
        <Fact label={t.statusLabel}>
          <StatusChip status={detail.status} labels={labels} />
          <span className="cc-cell-note" data-testid="incident-assignee">{detail.assignee ? detail.assignee.display_name : labels.unassigned}</span>
        </Fact>
        <Fact label={t.riskScore}>
          <span className="cc-case-value" data-severity={detail.severity} data-testid="incident-risk">{detail.risk_score.toFixed(1)}<small> · {labels.heuristic}</small></span>
        </Fact>
        <Fact label={t.evidenceStrength}>
          <span className="cc-case-value" data-testid="incident-evidence-strength">{detail.evidence_strength.toFixed(2)}<small> · {labels.heuristic}</small></span>
        </Fact>
        <Fact label={t.anchor} testId="incident-anchor"><span className="font-mono">{detail.anchor_ip}</span></Fact>
        <Fact label={t.disposition} testId="incident-disposition">
          {detail.disposition ? (
            <>
              {labels.dispositions[detail.disposition]}
              {detail.disposition_by && detail.disposition_at && (
                <span className="cc-cell-note">
                  {format(t.dispositionBy, { who: detail.disposition_by.display_name, when: formatDateTime(detail.disposition_at) })}
                </span>
              )}
            </>
          ) : <span className="text-muted">{t.dispositionNone}</span>}
        </Fact>
      </dl>

      <dl className="cc-case-times" aria-label={t.times}>
        <Fact label={t.observed}>{formatDateTime(detail.first_observed_at)} → {formatDateTime(detail.last_observed_at)}</Fact>
        <Fact label={t.created}>{formatDateTime(detail.created_at)}</Fact>
        <Fact label={t.updated}>{formatDateTime(detail.updated_at)}</Fact>
        {detail.resolved_at && <Fact label={t.resolvedAt}>{formatDateTime(detail.resolved_at)}</Fact>}
        {detail.closed_at && <Fact label={t.closedAt}>{formatDateTime(detail.closed_at)}</Fact>}
        {detail.closure_reason && (
          <Fact label={t.closureReason} testId="incident-closure-reason"><span className="whitespace-pre-wrap">{detail.closure_reason}</span></Fact>
        )}
      </dl>
      <p className="cc-case-foot">
        <span data-testid="incident-basis" data-code={detail.rule_id}>{t.basisLabel}: {format(t.basis, { rule: codeText(labels.rules, detail.rule_id, labels.unknownValue), ruleVersion: detail.rule_version, config: detail.config_version })}</span>
        <span data-testid="incident-version">{format(t.version, { n: detail.version })}</span>
        {detail.disposition && <span>{t.dispositionNote}</span>}
      </p>
    </header>
  );
}

/** Jump links in investigation order; the targets keep clear of the fixed top bar through scroll-padding. */
function SectionNav({ labels }: { labels: IncidentLabels }) {
  const items = [["risk", labels.risk.title], ["signals", labels.signals.title], ["evidence", labels.evidence.title], ["timeline", labels.timeline.title]] as const;
  return <nav className="cc-section-nav" aria-label={labels.detail.sections} data-testid="incident-sections">
    {items.map(([id, label]) => <a key={id} href={`#incident-${id}`}>{label}</a>)}
  </nav>;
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
      <div className="cc-module" data-testid="incident-state" data-state="error">
        <StatePanel tone="error" icon="alert" testId={unavailable ? "incident-unavailable" : "incident-error"}
          title={unavailable ? t.unavailableTitle : t.errorTitle}
          body={unavailable ? t.unavailableBody : errorMessage(labels.errors, f)}
          action={<button type="button" className="cc-button" onClick={retry} data-testid="incident-retry"><Icon name="refresh" size={14} />{t.retry}</button>} />
        <div><BackLink labels={labels} href={backHref} /></div>
      </div>
    );
  }

  const detail = state.data;
  const known: UserRef[] = [detail.assignee, detail.disposition_by].filter((u): u is UserRef => u !== null);

  return (
    <div className="cc-module" data-testid="incident-state" data-state="ready" data-version={detail.version}>
      <div className="cc-case-bar">
        <BackLink labels={labels} href={backHref} />
        <SectionNav labels={labels} />
        <Link href={`/orbital?incident=${detail.id}`} className="cc-button" data-size="sm" data-testid="incident-orbital-link"><Icon name="orbit" size={14} />{t.orbital}</Link>
      </div>

      <div className="cc-banner">
        <Icon name="info" size={20} /><div className="min-w-0"><p data-testid="incident-not-compromise">{t.notCompromise}</p></div>
      </div>
      {detail.is_synthetic && (
        <div className="cc-banner" data-tone="lab" data-testid="incident-lab-note">
          <Icon name="flask" size={20} /><div className="min-w-0"><p>{labels.labNote}</p></div>
        </div>
      )}

      <Header detail={detail} labels={labels} locale={locale} />

      {detail.related_incident_id && (
        <div className="cc-banner" data-testid="incident-related">
          <Icon name="history" size={20} />
          <div className="min-w-0"><p><span className="text-fg">{t.relatedIncident}.</span> {t.relatedIncidentBody}{" "}
            <Link href={`/incidents/${detail.related_incident_id}`} className="cc-link" data-testid="incident-related-link">{t.relatedOpen}</Link></p></div>
        </div>
      )}

      <div className="soc-investigation grid gap-3 min-[1440px]:grid-cols-[minmax(0,1fr)_22rem] min-[1440px]:items-start">
        <aside className="min-w-0 min-[1440px]:col-start-2 min-[1440px]:row-start-1">
          <ActionsPanel detail={detail} labels={labels} conflict={conflict} onReload={reload} onUpdated={onUpdated} onConflict={onConflict} onNoteAdded={onNoteAdded} />
        </aside>
        <div className="grid min-w-0 gap-3 min-[1440px]:col-start-1 min-[1440px]:row-start-1">
          <RiskBreakdown detail={detail} labels={labels} locale={locale} />
          <SignalsSection detail={detail} labels={labels} locale={locale} />
          <EvidenceSection id={id} reloadKey={reloadKey} labels={labels} locale={locale} />
          <TimelineSection id={id} reloadKey={timelineKey} labels={labels} locale={locale} known={known} />
          <div className="grid gap-3 lg:grid-cols-2">
            <EntitiesSection detail={detail} labels={labels} />
            <MitreSection detail={detail} labels={labels} />
          </div>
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
