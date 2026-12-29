"use client";

import Link from "next/link";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import type { ApiFailure } from "@/lib/api";
import { endpointName } from "@/lib/command-center";
import {
  DETECTOR_IDS,
  EMPTY_FILTERS,
  getCatalog,
  getSummary,
  listSignals,
  PAGE_SIZE,
  SEVERITIES,
  ALERT_ORIGINS,
  SIGNAL_ORIGINS,
  titleOf,
  type DetectorCatalog,
  type SignalFilters,
  type SignalItem,
  type SignalPage,
  type Summary,
} from "@/lib/detections";
import { errorMessage, failureDiagnostic } from "@/lib/error-messages";
import { fromControl, toControl } from "@/lib/clock-zone";
import { format, formatDateTime } from "@/lib/format";

import { Icon } from "@/components/shell/icons";

import { FilterBar, ListSkeleton, SeverityDistribution, SeverityPill, StatePanel, StripCell, StripSkeleton } from "../ui/cc-module";
import { DataTable, type Column } from "../ui/data-table";
import { Chip, SelectField, TextField } from "../ui/primitives";
import { DetectorCatalogView } from "./detector-catalog";
import { detectorName, KindBadge, OriginBadge } from "./shared";
import { Tabs } from "../ui/tabs";
import { CoverageSection } from "./threat-coverage";

const TABS = {
  tr: { label: "Sinyal bölümleri", signals: "Sinyaller", coverage: "Hangi kontroller çalışıyor?", rules: "Kayıt inceleme kuralları" },
  en: { label: "Signal sections", signals: "Signals", coverage: "Which checks are running?", rules: "Rules for recordings" },
} as const;
import { SignalDetailDialog, type DetectionLabels } from "./signal-detail";

type Load<T> = { status: "loading" } | { status: "ready"; data: T } | { status: "error"; failure: ApiFailure };

const IPV4 = /^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$/;
const IPV6 = /^[0-9a-fA-F:]{2,39}$/;
export const looksLikeIp = (v: string) => IPV4.test(v) || (v.includes(":") && IPV6.test(v));

function useLoad<T>(load: (signal: AbortSignal) => Promise<{ ok: true; data: T } | { ok: false; failure: ApiFailure }>, deps: unknown[]) {
  const [state, setState] = useState<Load<T>>({ status: "loading" });
  useEffect(() => {
    const ctrl = new AbortController();
    void load(ctrl.signal).then((r) => {
      if (!ctrl.signal.aborted) setState(r.ok ? { status: "ready", data: r.data } : { status: "error", failure: r.failure });
    });
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- callers pass the exact dependencies
  }, deps);
  return state;
}

const unavailable = (f: ApiFailure) => f.kind === "api" && f.status === 503;

function target(s: SignalItem, locale: string): string {
  if (s.domain) return s.domain;
  if (s.dst_ip) return `${endpointName(s.dst_ip, locale)}${s.dst_port !== null ? `:${s.dst_port}` : ""}`;
  if (s.dst_port !== null) return `*:${s.dst_port}`;
  return "—";
}

function SummaryStrip({ summary, labels }: { summary: Summary; labels: DetectionLabels }) {
  const t = labels.summary;
  return (
    <section aria-label={t.label} className="cc-strip" data-testid="detections-summary">
      <StripCell icon="pulse" label={t.total}
        note={<span className="cc-cell-note" data-wrap>
          <span data-testid="summary-lab">{summary.by_origin.lab_simulation}</span> {t.lab} ·{" "}
          <span data-testid="summary-derived">{summary.by_origin.derived}</span> {t.derived}
          {ALERT_ORIGINS.filter((o) => summary.by_origin[o] > 0).map((o) => (
            <span key={o} data-testid={`summary-origin-${o}`}>
              {" · "}{summary.by_origin[o]} {labels.origin[o]}
            </span>
          ))}
        </span>}>
        <span className="cc-cell-value" data-testid="summary-total">{summary.total}</span>
      </StripCell>
      <StripCell icon="alert" label={t.bySeverity}>
        <SeverityDistribution order={SEVERITIES} counts={summary.by_severity} labels={labels.severity} testId="summary-severity" />
      </StripCell>
      <StripCell icon="clock" label={t.range}
        note={<span className="cc-cell-note" data-wrap>{t.lastDetected}: {formatDateTime(summary.range.last_detected_at)}</span>}>
        <span className="cc-cell-text" data-testid="summary-range">
          {summary.range.first_window_start === null && summary.range.last_window_end === null ? "—"
            : <>{formatDateTime(summary.range.first_window_start)}<br />→ {formatDateTime(summary.range.last_window_end)}</>}
        </span>
      </StripCell>
      <StripCell icon="shield" label={t.recent}>
        <ul className="cc-chips" data-testid="summary-recent">
          {summary.recent_detectors.length === 0 && <li className="cc-cell-note">{t.none}</li>}
          {summary.recent_detectors.map((d) => <li key={d} className="cc-chip" data-code={d}>{detectorName(labels, d)}</li>)}
        </ul>
      </StripCell>
    </section>
  );
}

/** Keeps the deep-link parameters of the address bar in step with the applied filters (a reload shows the same list). */
function syncUrl(f: SignalFilters) {
  const url = new URL(window.location.href);
  for (const [param, value] of [["event", f.event_id], ["origin", f.origin], ["severity", f.severity], ["since", f.since]] as const) {
    if (value) url.searchParams.set(param, value);
    else url.searchParams.delete(param);
  }
  window.history.replaceState(null, "", url);
}

export function DetectionsView({
  labels, locale, initialSignal = null, initialEvent = null, initialOrigin = "", initialSeverity = "", initialSince = "", windows = false,
}: {
  labels: DetectionLabels; locale: string; initialSignal?: string | null; initialEvent?: string | null; initialOrigin?: SignalFilters["origin"];
  initialSeverity?: SignalFilters["severity"]; initialSince?: string;
  /** The Windows profile has its own live engine and can say what it covers. */
  windows?: boolean;
}) {
  const { request } = useSession();
  const [reload, setReload] = useState(0);
  const initial = {...EMPTY_FILTERS, ...(initialEvent ? {event_id: initialEvent} : {}), origin: initialOrigin, severity: initialSeverity, since: initialSince};
  const [draft, setDraft] = useState<SignalFilters>(initial);
  const [filters, setFilters] = useState<SignalFilters>(initial);
  const [offset, setOffset] = useState(0);
  const [openId, setOpenId] = useState<string | null>(initialSignal);
  const [ipError, setIpError] = useState(false);

  const summary = useLoad<Summary>((s) => getSummary(request, s), [request, reload]);
  const catalog = useLoad<DetectorCatalog>((s) => getCatalog(request, s), [request, reload]);
  const page = useLoad<SignalPage>((s) => listSignals(request, filters, offset, s), [request, reload, filters, offset]);

  const filtered = useMemo(() => Object.values(filters).some((v) => v !== ""), [filters]);
  const t = labels;

  const apply = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      const ip = draft.src_ip.trim();
      if (ip && !looksLikeIp(ip)) {
        setIpError(true);
        return;
      }
      setIpError(false);
      setOffset(0);
      setFilters({ ...draft, src_ip: ip });
      syncUrl(draft);
    },
    [draft],
  );

  const reset = useCallback(() => {
    setIpError(false);
    setDraft(EMPTY_FILTERS);
    setFilters(EMPTY_FILTERS);
    setOffset(0);
    syncUrl(EMPTY_FILTERS);
  }, []);

  const columns: Column<SignalItem>[] = [
    {
      key: "time",
      header: t.columns.time,
      className: "font-mono text-xs",
      cell: (s) => <span className="text-right md:text-left lg:whitespace-nowrap">{formatDateTime(s.window_end)}</span>,
    },
    {
      key: "detector",
      header: t.columns.detector,
      cell: (s) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block text-sm text-fg" data-testid="signal-title" title={`${s.detector}.${s.rule}`}>{titleOf(s, locale)}</span>
          <span className="mt-0.5 flex flex-wrap items-center justify-end gap-1.5 md:justify-start">
            <KindBadge detector={s.detector} labels={t} />
            <OriginBadge origin={s.origin} labels={t} />
          </span>
        </span>
      ),
    },
    {
      key: "severity",
      header: `${t.columns.severity} · ${t.columns.confidence}`,
      cell: (s) => (
        <span className="flex flex-col items-end gap-1 md:items-start">
          <SeverityPill severity={s.severity} label={t.severity[s.severity]} testId="signal-severity" />
          <span className="font-mono text-[11px] text-muted" data-testid="signal-confidence" title={t.detail.heuristicNote}>
            {s.confidence.toLocaleString(locale, {minimumFractionDigits: 2, maximumFractionDigits: 2})} · {t.confidenceHeuristic}
          </span>
        </span>
      ),
    },
    {
      key: "entity",
      header: `${t.columns.source} → ${t.columns.target}`,
      className: "font-mono text-xs",
      cell: (s) => (
        <span className="min-w-0 text-right break-all md:text-left">
          <span className="block text-fg">{endpointName(s.src_ip, locale)}</span>
          <span className="block text-muted">→ {target(s, locale)}</span>
        </span>
      ),
    },
    {
      key: "evidence",
      header: `${t.columns.evidence} · ${t.columns.status}`,
      cell: (s) => (
        <span className="flex flex-col items-end gap-1 md:items-start">
          <span className="font-mono text-xs text-fg" data-testid="signal-evidence">
            {s.evidence_count}
          </span>
          <Chip tone="muted">{(t.reviewStatus as Record<string, string>)[s.review_status] ?? s.review_status}</Chip>
        </span>
      ),
    },
    {
      key: "actions",
      header: t.columns.actions,
      unlabeled: true,
      cell: (s) => (
        <button type="button" className="cc-button" data-size="sm" onClick={() => setOpenId(s.id)} data-testid="signal-open" aria-label={`${t.open}: ${titleOf(s, locale)}`}>
          {t.open}
        </button>
      ),
    },
  ];

  const options = <T extends string>(values: readonly T[], label: (v: T) => string) => [
    { value: "", label: t.filters.any },
    ...values.map((v) => ({ value: v, label: label(v) })),
  ];

  const noMatch = filtered || offset > 0;
  const rules = catalog.status === "ready" ? <DetectorCatalogView catalog={catalog.data} labels={t} locale={locale} /> : null;
  const list = (
    <div className="cc-module" data-testid="detections-state" data-state={page.status}>
      <div className="cc-banner">
        <Icon name="info" size={20} />
        <div className="min-w-0">
          <p className="cc-banner-lead" data-testid="detections-not-incident">{t.notIncident}</p>
          <p data-testid="detections-not-telemetry">
            {t.notTelemetry} <Link href="/telemetry" className="cc-link">{t.openTelemetry}</Link>
          </p>
        </div>
      </div>

      {summary.status === "ready" ? <SummaryStrip summary={summary.data} labels={t} />
        : summary.status === "loading" ? <StripSkeleton cells={4} label={t.summary.label} /> : null}
      {summary.status === "ready" && summary.data.synthetic > 0 && (
        <div className="cc-banner" data-tone="lab" data-testid="detections-lab-note">
          <Icon name="flask" size={20} /><div className="min-w-0"><p>{t.labNote}</p></div>
        </div>
      )}

      {filters.event_id && <p className="cc-scope">{t.eventScope}</p>}
      <FilterBar label={t.filters.label} testId="detections-filters" onSubmit={apply} moreLabel={t.filters.more}
        moreActive={[filters.origin, filters.since, filters.until].filter(Boolean).length}
        actions={<>
          <button type="submit" className="cc-button" data-variant="primary" data-testid="filter-apply">{t.filters.apply}</button>
          <button type="button" className="cc-button" onClick={reset} data-testid="filter-reset">{t.filters.reset}</button>
        </>}
        more={<>
        <SelectField label={t.filters.origin} value={draft.origin} options={options(SIGNAL_ORIGINS, (o) => t.origin[o])}
          onChange={(e) => setDraft({ ...draft, origin: e.target.value as SignalFilters["origin"] })} data-testid="filter-origin" />
        <TextField label={t.filters.since} type="datetime-local" value={toControl(draft.since)}
          onChange={(e) => setDraft({ ...draft, since: fromControl(e.target.value) })} data-testid="filter-since" />
        <TextField label={t.filters.until} type="datetime-local" value={toControl(draft.until)}
          onChange={(e) => setDraft({ ...draft, until: fromControl(e.target.value) })} data-testid="filter-until" />
        </>}>
        <SelectField label={t.filters.severity} value={draft.severity} options={options(SEVERITIES, (s) => t.severity[s])}
          onChange={(e) => setDraft({ ...draft, severity: e.target.value as SignalFilters["severity"] })} data-testid="filter-severity" />
        <SelectField label={t.filters.detector} value={draft.detector} options={options(DETECTOR_IDS, (d) => detectorName(t, d))}
          onChange={(e) => setDraft({ ...draft, detector: e.target.value as SignalFilters["detector"] })} data-testid="filter-detector" />
        <TextField label={t.filters.source} value={draft.src_ip} placeholder={t.filters.sourcePlaceholder} spellCheck={false} autoComplete="off"
          error={ipError ? t.filters.invalidIp : null} onChange={(e) => setDraft({ ...draft, src_ip: e.target.value })} data-testid="filter-source" />
      </FilterBar>

      {page.status === "loading" && <ListSkeleton label={t.loading} testId="detections-loading" />}

      {page.status === "error" && (
        <StatePanel tone="error" icon="alert" testId={unavailable(page.failure) ? "detections-unavailable" : "detections-error"}
          title={unavailable(page.failure) ? t.states.unavailableTitle : t.states.errorTitle}
          body={unavailable(page.failure) ? t.states.unavailableBody : errorMessage(t.errors, page.failure)}
          action={<button type="button" className="cc-button" onClick={() => setReload((n) => n + 1)} data-testid="detections-retry">
            <Icon name="refresh" size={14} />{t.states.retry}</button>}>
          <details className="cc-diagnostic" data-testid="detections-diagnostic">
            <summary>{t.states.diagnostic}</summary>
            <code>{failureDiagnostic(page.failure)}</code>
          </details>
        </StatePanel>
      )}

      {page.status === "ready" && page.data.items.length === 0 && (
        <StatePanel tone="empty" icon={noMatch ? "search" : "shield"} testId={noMatch ? "detections-no-match" : "detections-empty"}
          title={noMatch ? t.states.noMatchTitle : t.states.emptyTitle}
          body={noMatch ? t.states.noMatchBody : t.states.emptyBody} />
      )}

      {page.status === "ready" && page.data.items.length > 0 && (
        <section aria-label={t.title} className="cc-panel cc-datatable cc-records">
          <DataTable
            columns={columns}
            rows={page.data.items}
            rowKey={(s) => s.id}
            rowTestId="signal-row"
            label={t.title}
            testId="signals-table"
            rowAttrs={(s) => ({ "data-detector": s.detector, "data-severity": s.severity, "data-origin": s.origin })}
          />
          <nav aria-label={t.paging} className="cc-panel-foot">
            <p className="cc-mono-muted" role="status" data-testid="signals-summary">
              {format(t.pageSummary, {
                from: page.data.offset + 1,
                to: page.data.offset + page.data.items.length,
                total: page.data.total,
              })}
            </p>
            <div className="cc-pager">
              <button type="button" className="cc-button" data-size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} data-testid="signals-prev">
                {t.prev}
              </button>
              <button type="button" className="cc-button" data-size="sm" disabled={offset + PAGE_SIZE >= page.data.total} onClick={() => setOffset(offset + PAGE_SIZE)} data-testid="signals-next">
                {t.next}
              </button>
              <button type="button" className="cc-button" data-size="sm" onClick={() => setReload((n) => n + 1)} data-testid="signals-refresh">
                <Icon name="refresh" size={14} />{t.refresh}
              </button>
            </div>
          </nav>
        </section>
      )}

      {!windows && rules}

      {openId && <SignalDetailDialog key={openId} id={openId} labels={t} locale={locale} onClose={() => {
        setOpenId(null);
        const url = new URL(window.location.href);
        if (url.searchParams.has("signal")) {
          url.searchParams.delete("signal");
          window.history.replaceState(null, "", url);
        }
      }} />}
    </div>
  );
  if (!windows) return list;
  const w = TABS[locale === "en" ? "en" : "tr"];
  return <Tabs label={w.label} testId="detection-tabs" tabs={[
    { id: "signals", label: w.signals, aside: page.status === "ready" ? page.data.total : undefined, content: list },
    { id: "coverage", label: w.coverage, content: <CoverageSection locale={locale} /> }, { id: "rules", label: w.rules, content: rules }]} />;
}
