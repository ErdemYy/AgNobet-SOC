"use client";

import Link from "next/link";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import type { ApiFailure } from "@/lib/api";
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
import { format, formatDateTime } from "@/lib/format";

import { DataTable, type Column } from "../ui/data-table";
import { Button, Chip, Notice, SelectField, TextField } from "../ui/primitives";
import { Skeleton } from "../telemetry/shared";
import { DetectorCatalogView } from "./detector-catalog";
import { detectorName, KindBadge, OriginBadge, SeverityChip } from "./shared";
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

function target(s: SignalItem): string {
  if (s.domain) return s.domain;
  if (s.dst_ip) return s.dst_port !== null ? `${s.dst_ip}:${s.dst_port}` : s.dst_ip;
  if (s.dst_port !== null) return `*:${s.dst_port}`;
  return "—";
}

function SummaryCards({ summary, labels }: { summary: Summary; labels: DetectionLabels }) {
  const t = labels.summary;
  const max = Math.max(1, ...SEVERITIES.map((k) => summary.by_severity[k]));
  return (
    <section aria-label={t.label} className="grid gap-4 md:grid-cols-2 xl:grid-cols-4" data-testid="detections-summary">
      <div className="card-surface p-5">
        <p className="font-mono text-[10px] tracking-widest text-muted uppercase">{t.total}</p>
        <p className="mt-2 font-display text-4xl font-semibold text-fg" data-testid="summary-total">
          {summary.total}
        </p>
        <p className="mt-2 font-mono text-xs text-muted">
          <span data-testid="summary-lab">{summary.by_origin.lab_simulation}</span> {t.lab} ·{" "}
          <span data-testid="summary-derived">{summary.by_origin.derived}</span> {t.derived}
          {ALERT_ORIGINS.filter((o) => summary.by_origin[o] > 0).map((o) => (
            <span key={o} data-testid={`summary-origin-${o}`}>
              {" · "}{summary.by_origin[o]} {labels.origin[o]}
            </span>
          ))}
        </p>
      </div>
      <div className="card-surface p-5">
        <p className="font-mono text-[10px] tracking-widest text-muted uppercase">{t.bySeverity}</p>
        <ul className="mt-3 space-y-1.5" data-testid="summary-severity">
          {SEVERITIES.map((k) => (
            <li key={k} className="grid grid-cols-[4.5rem_1fr_2rem] items-center gap-2 font-mono text-xs" data-severity={k} data-count={summary.by_severity[k]}>
              <span className="text-muted">{labels.severity[k]}</span>
              <span className="h-1.5 rounded-full bg-line" aria-hidden>
                <span className="block h-1.5 rounded-full bg-primary" style={{ width: `${(summary.by_severity[k] / max) * 100}%` }} />
              </span>
              <span className="text-right text-fg">{summary.by_severity[k]}</span>
            </li>
          ))}
        </ul>
      </div>
      <div className="card-surface p-5">
        <p className="font-mono text-[10px] tracking-widest text-muted uppercase">{t.range}</p>
        <p className="mt-2 font-mono text-xs leading-relaxed break-words text-fg" data-testid="summary-range">
          {formatDateTime(summary.range.first_window_start)}
          <br />→ {formatDateTime(summary.range.last_window_end)}
        </p>
        <p className="mt-2 font-mono text-[11px] text-muted">
          {t.lastDetected}: {formatDateTime(summary.range.last_detected_at)}
        </p>
      </div>
      <div className="card-surface p-5">
        <p className="font-mono text-[10px] tracking-widest text-muted uppercase">{t.recent}</p>
        <ul className="mt-2 flex flex-wrap gap-1.5" data-testid="summary-recent">
          {summary.recent_detectors.length === 0 && <li className="text-sm text-muted">{t.none}</li>}
          {summary.recent_detectors.map((d) => (
            <li key={d}>
              <Chip tone="primary">{detectorName(labels, d)}</Chip>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export function DetectionsView({ labels, locale, initialSignal = null, initialEvent = null, initialOrigin = "" }: {
  labels: DetectionLabels; locale: string; initialSignal?: string | null; initialEvent?: string | null; initialOrigin?: SignalFilters["origin"];
}) {
  const { request } = useSession();
  const [reload, setReload] = useState(0);
  const initial = {...EMPTY_FILTERS, ...(initialEvent ? {event_id: initialEvent} : {}), origin: initialOrigin};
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
    },
    [draft],
  );

  const reset = useCallback(() => {
    setIpError(false);
    setDraft(EMPTY_FILTERS);
    setFilters(EMPTY_FILTERS);
    setOffset(0);
    const url = new URL(window.location.href);
    if (url.searchParams.has("event") || url.searchParams.has("origin")) {
      url.searchParams.delete("event");
      url.searchParams.delete("origin");
      window.history.replaceState(null, "", url);
    }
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
          <span className="block text-sm text-fg" data-testid="signal-title">{titleOf(s, locale)}</span>
          <span className="mt-0.5 flex flex-wrap items-center justify-end gap-1.5 md:justify-start">
            <span className="font-mono text-[11px] text-muted [overflow-wrap:anywhere]">
              {s.detector}.{s.rule}
            </span>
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
          <SeverityChip severity={s.severity} labels={t} />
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
          <span className="block text-fg">{s.src_ip}</span>
          <span className="block text-muted">→ {target(s)}</span>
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
        <Button onClick={() => setOpenId(s.id)} data-testid="signal-open" aria-label={`${t.open}: ${titleOf(s, locale)}`}>
          {t.open}
        </Button>
      ),
    },
  ];

  const options = <T extends string>(values: readonly T[], label: (v: T) => string) => [
    { value: "", label: t.filters.any },
    ...values.map((v) => ({ value: v, label: label(v) })),
  ];

  return (
    <div className="space-y-8" data-testid="detections-state" data-state={page.status}>
      <Notice tone="info" testId="detections-not-incident" live={false}>
        {t.notIncident}
      </Notice>
      <p className="max-w-3xl text-xs leading-relaxed text-muted" data-testid="detections-not-telemetry">
        {t.notTelemetry} <Link href="/telemetry" className="text-primary underline">/telemetry</Link>
      </p>

      {summary.status === "ready" && <SummaryCards summary={summary.data} labels={t} />}
      {summary.status === "ready" && summary.data.synthetic > 0 && (
        <Notice tone="warning" testId="detections-lab-note" live={false}>
          {t.labNote}
        </Notice>
      )}

      {filters.event_id && <p className="text-sm text-muted">{t.eventScope}</p>}
      <form role="search" aria-label={t.filters.label} onSubmit={apply} className="card-surface grid gap-4 p-4 sm:grid-cols-2 sm:p-5 lg:grid-cols-3 xl:grid-cols-[repeat(6,minmax(0,1fr))_auto]" data-testid="detections-filters">
        <SelectField label={t.filters.detector} value={draft.detector} options={options(DETECTOR_IDS, (d) => detectorName(t, d))}
          onChange={(e) => setDraft({ ...draft, detector: e.target.value as SignalFilters["detector"] })} data-testid="filter-detector" />
        <SelectField label={t.filters.severity} value={draft.severity} options={options(SEVERITIES, (s) => t.severity[s])}
          onChange={(e) => setDraft({ ...draft, severity: e.target.value as SignalFilters["severity"] })} data-testid="filter-severity" />
        <SelectField label={t.filters.origin} value={draft.origin} options={options(SIGNAL_ORIGINS, (o) => t.origin[o])}
          onChange={(e) => setDraft({ ...draft, origin: e.target.value as SignalFilters["origin"] })} data-testid="filter-origin" />
        <TextField label={t.filters.source} value={draft.src_ip} placeholder={t.filters.sourcePlaceholder} spellCheck={false} autoComplete="off"
          error={ipError ? t.filters.invalidIp : null} onChange={(e) => setDraft({ ...draft, src_ip: e.target.value })} data-testid="filter-source" />
        <TextField label={t.filters.since} type="datetime-local" value={draft.since}
          onChange={(e) => setDraft({ ...draft, since: e.target.value })} data-testid="filter-since" />
        <TextField label={t.filters.until} type="datetime-local" value={draft.until}
          onChange={(e) => setDraft({ ...draft, until: e.target.value })} data-testid="filter-until" />
        <div className="flex items-end gap-2">
          <Button type="submit" variant="primary" data-testid="filter-apply">{t.filters.apply}</Button>
          <Button onClick={reset} data-testid="filter-reset">{t.filters.reset}</Button>
        </div>
      </form>

      {page.status === "loading" && (
        <div role="status" data-testid="detections-loading" className="space-y-2">
          <p className="text-sm text-muted">{t.loading}</p>
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
          <Skeleton className="h-14" />
        </div>
      )}

      {page.status === "error" && (
        <div role="alert" className="card-surface p-6 sm:p-8" data-testid={unavailable(page.failure) ? "detections-unavailable" : "detections-error"}>
          <p className="font-display text-xl font-semibold text-danger">
            {unavailable(page.failure) ? t.states.unavailableTitle : t.states.errorTitle}
          </p>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">
            {unavailable(page.failure) ? t.states.unavailableBody : errorMessage(t.errors, page.failure)}
          </p>
          <details className="mt-3 text-xs text-muted" data-testid="detections-diagnostic">
            <summary className="cursor-pointer">{t.states.diagnostic}</summary>
            <code>{failureDiagnostic(page.failure)}</code>
          </details>
          <div className="mt-5">
            <Button onClick={() => setReload((n) => n + 1)} data-testid="detections-retry">{t.states.retry}</Button>
          </div>
        </div>
      )}

      {page.status === "ready" && page.data.items.length === 0 && (
        <div className="card-surface p-6 sm:p-8" role="status" data-testid={filtered || offset > 0 ? "detections-no-match" : "detections-empty"}>
          <p className="font-display text-xl font-semibold text-fg">
            {filtered || offset > 0 ? t.states.noMatchTitle : t.states.emptyTitle}
          </p>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">
            {filtered || offset > 0 ? t.states.noMatchBody : t.states.emptyBody}
          </p>
        </div>
      )}

      {page.status === "ready" && page.data.items.length > 0 && (
        <section aria-label={t.title} className="space-y-4">
          <DataTable
            columns={columns}
            rows={page.data.items}
            rowKey={(s) => s.id}
            rowTestId="signal-row"
            label={t.title}
            testId="signals-table"
            rowAttrs={(s) => ({ "data-detector": s.detector, "data-severity": s.severity, "data-origin": s.origin })}
          />
          <nav aria-label={t.paging} className="flex flex-wrap items-center justify-between gap-3">
            <p className="font-mono text-xs text-muted" role="status" data-testid="signals-summary">
              {format(t.pageSummary, {
                from: page.data.offset + 1,
                to: page.data.offset + page.data.items.length,
                total: page.data.total,
              })}
            </p>
            <div className="flex gap-2">
              <Button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} data-testid="signals-prev">
                {t.prev}
              </Button>
              <Button disabled={offset + PAGE_SIZE >= page.data.total} onClick={() => setOffset(offset + PAGE_SIZE)} data-testid="signals-next">
                {t.next}
              </Button>
              <Button onClick={() => setReload((n) => n + 1)} data-testid="signals-refresh">{t.refresh}</Button>
            </div>
          </nav>
        </section>
      )}

      {catalog.status === "ready" && <DetectorCatalogView catalog={catalog.data} labels={t} locale={locale} />}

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
}
