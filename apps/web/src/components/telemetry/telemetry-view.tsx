"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { isUuid } from "@/lib/incidents";
import { validUtcRange } from "@/lib/utc-range";

import {
  buildEventsQuery,
  EMPTY_FILTERS,
  eventFiltersFromQuery,
  eventViewQuery,
  failureCode,
  fetchEvents,
  fetchTelemetryHealth,
  fetchTelemetrySummary,
  type EventFilters,
  type EventItem,
  type TelemetryFailure,
  type TelemetryHealth,
  type TelemetrySummary,
} from "@/lib/telemetry";

import { EventDetailDrawer } from "./event-detail";
import { EventFiltersForm } from "./filters";
import { EventsTable } from "./events-table";
import { LastRunCard, ProvenanceBanner, SourceStatus, SummaryPanel } from "./panels";
import { Skeleton, type TelemetryLabels } from "./shared";

type Overview =
  | { status: "loading" }
  | { status: "disconnected" }
  | { status: "error"; code: string }
  | { status: "ready"; health: TelemetryHealth; summary: TelemetrySummary };

type EventsState = { key: string; items: EventItem[]; nextCursor: string | null } | { key: string; failure: TelemetryFailure };

export type ViewState = "loading" | "ready" | "empty" | "error" | "disconnected";

const eventsKey = (filters: EventFilters, reload: number) => `${reload}|${buildEventsQuery(filters)}`;

function errorHint(labels: TelemetryLabels, code: string): string {
  const hints = labels.states.errorHints as Record<string, string>;
  return hints[code] ?? labels.states.errorHints.unknown;
}

function safeFailureCode(failure: TelemetryFailure, labels: TelemetryLabels): string {
  const code = failureCode(failure);
  return failure.kind !== "api" || Object.hasOwn(labels.states.errorHints, code)
    ? code
    : `HTTP ${failure.status}`;
}

function RetryButton({ label, onClick, testId }: { label: string; onClick: () => void; testId?: string }) {
  return (
    <button
      type="button"
      data-testid={testId}
      onClick={onClick}
      className="rounded-md border border-line px-3 py-1.5 font-mono text-xs tracking-wide text-fg uppercase transition-colors hover:border-primary hover:text-primary"
    >
      {label}
    </button>
  );
}

function LoadingSkeleton({ label }: { label: string }) {
  return (
    <div role="status" data-testid="telemetry-loading" className="grid gap-4 lg:grid-cols-2">
      <p className="sr-only">{label}</p>
      <Skeleton className="h-56" />
      <Skeleton className="h-56" />
      <Skeleton className="h-40 lg:col-span-2" />
      <Skeleton className="h-64 lg:col-span-2" />
    </div>
  );
}

const isUnauthorized = (f: TelemetryFailure) => f.kind === "api" && f.status === 401;

/** `apiUrl` defaults to "" = same-origin: the BFF rewrite forwards `/api/*` to the API. */
export function TelemetryView({ apiUrl = "", labels, locale, initialFilters = EMPTY_FILTERS, initialEvent = null }: {
  apiUrl?: string; labels: TelemetryLabels; locale: string; initialFilters?: EventFilters; initialEvent?: string | null;
}) {
  const { expire, role } = useSession();
  const [overview, setOverview] = useState<Overview>({ status: "loading" });
  const [filters, setFilters] = useState<EventFilters>(initialFilters);
  const [events, setEvents] = useState<EventsState | null>(null);
  const [more, setMore] = useState<{ loading: boolean; failure: TelemetryFailure | null }>({ loading: false, failure: null });
  const [selected, setSelected] = useState<string | null>(initialEvent);
  const [reload, setReload] = useState(0);
  const moreController = useRef<AbortController | null>(null);

  useEffect(() => {
    function restore() {
      const query = new URLSearchParams(window.location.search);
      const event = query.get("event");
      setFilters(eventFiltersFromQuery(query));
      setSelected(isUuid(event) ? event : null);
    }
    window.addEventListener("popstate", restore);
    return () => window.removeEventListener("popstate", restore);
  }, []);

  const changeFilters = useCallback((next: EventFilters) => {
    setFilters(next);
    window.history.pushState(null, "", window.location.pathname + eventViewQuery(next, selected));
  }, [selected]);

  const openDetail = useCallback((id: string) => {
    setSelected(id);
    window.history.pushState(null, "", window.location.pathname + eventViewQuery(filters, id));
  }, [filters]);

  // Overview: data-source health + summary (+ last run), fetched together.
  useEffect(() => {
    const ctrl = new AbortController();
    void (async () => {
      const [health, summary] = await Promise.all([
        fetchTelemetryHealth(apiUrl, { signal: ctrl.signal }),
        fetchTelemetrySummary(apiUrl, { signal: ctrl.signal }),
      ]);
      if (ctrl.signal.aborted) return;
      if (health.ok && summary.ok) {
        setOverview({ status: "ready", health: health.data, summary: summary.data });
        return;
      }
      const failures = [health, summary].flatMap((r) => (r.ok ? [] : [r.failure]));
      if (failures.some(isUnauthorized)) {
        // The session ended: the AuthGate replaces this view with the expired state.
        expire();
        return;
      }
      // An unreachable API takes precedence over an API-reported error.
      if (failures.some((f) => f.kind === "network")) setOverview({ status: "disconnected" });
      else setOverview({ status: "error", code: safeFailureCode(failures[0]!, labels) });
    })();
    return () => ctrl.abort();
  }, [apiUrl, reload, expire, labels]);

  // Events: first page for the current filters. Filter changes refetch from scratch.
  const currentKey = useMemo(() => eventsKey(filters, reload), [filters, reload]);
  useEffect(() => {
    const ctrl = new AbortController();
    const key = eventsKey(filters, reload);
    void fetchEvents(apiUrl, filters, {}, { signal: ctrl.signal }).then((result) => {
      if (ctrl.signal.aborted) return;
      if (!result.ok && isUnauthorized(result.failure)) {
        expire();
        return;
      }
      moreController.current?.abort();
      setMore({ loading: false, failure: null });
      setEvents(
        result.ok
          ? { key, items: result.data.items, nextCursor: result.data.next_cursor }
          : { key, failure: result.failure },
      );
    });
    return () => {
      ctrl.abort();
      moreController.current?.abort();
    };
  }, [apiUrl, filters, reload, expire]);

  const refresh = useCallback(() => {
    setOverview((prev) => (prev.status === "ready" ? prev : { status: "loading" }));
    setReload((n) => n + 1);
  }, []);

  const loadMore = useCallback(async () => {
    if (!events || "failure" in events || !events.nextCursor) return;
    moreController.current?.abort();
    const ctrl = new AbortController();
    moreController.current = ctrl;
    const key = events.key;
    setMore({ loading: true, failure: null });
    const result = await fetchEvents(apiUrl, filters, { cursor: events.nextCursor }, { signal: ctrl.signal });
    if (ctrl.signal.aborted) return;
    if (!result.ok) {
      if (isUnauthorized(result.failure)) {
        expire();
        return;
      }
      setMore({ loading: false, failure: result.failure });
      return;
    }
    const page = result.data;
    setEvents((cur) => {
      if (!cur || "failure" in cur || cur.key !== key) return cur;
      const seen = new Set(cur.items.map((e) => e.id));
      return { key, items: [...cur.items, ...page.items.filter((e) => !seen.has(e.id))], nextCursor: page.next_cursor };
    });
    setMore({ loading: false, failure: null });
  }, [apiUrl, events, filters, expire]);

  const closeDetail = useCallback(() => {
    setSelected(null);
    window.history.replaceState(null, "", window.location.pathname + eventViewQuery(filters, null));
  }, [filters]);

  const protocols = useMemo(
    () => (overview.status === "ready" ? Object.keys(overview.summary.by_app_protocol).sort() : []),
    [overview],
  );

  const state: ViewState =
    overview.status === "ready"
      ? overview.summary.total_events === 0
        ? "empty"
        : "ready"
      : overview.status;

  const t = labels;
  const current = events !== null && events.key === currentKey ? events : null;
  const invalidRange = !validUtcRange(filters);
  const filterForm = (
    <div className="card-surface p-4 sm:p-5">
      <EventFiltersForm filters={filters} protocols={protocols} labels={t} locale={locale} onChange={changeFilters} />
      {invalidRange && <p className="mt-3 text-sm text-danger" role="alert">{t.states.errorHints.invalid_time_range}</p>}
    </div>
  );

  return (
    <div data-testid="telemetry-state" data-state={state} aria-busy={state === "loading"} className="space-y-6">
      {state === "loading" && <LoadingSkeleton label={t.states.loading} />}

      {state === "disconnected" && (
        <div role="alert" className="card-surface p-6 sm:p-8" data-testid="telemetry-disconnected">
          <p className="font-display text-xl font-semibold text-danger">{t.states.disconnectedTitle}</p>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">{t.states.disconnectedBody}</p>
          <div className="mt-5">
            <RetryButton label={t.states.retry} onClick={refresh} testId="telemetry-retry" />
          </div>
        </div>
      )}

      {overview.status === "error" && (
        <div role="alert" className="card-surface p-6 sm:p-8" data-testid="telemetry-error">
          <p className="font-display text-xl font-semibold text-danger">{t.states.errorTitle}</p>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">{errorHint(t, overview.code)}</p>
          <p className="mt-4 font-mono text-xs text-fg">
            {t.states.errorCode}: <span data-testid="telemetry-error-code">{overview.code}</span>
          </p>
          <div className="mt-5">
            <RetryButton label={t.states.retry} onClick={refresh} testId="telemetry-retry" />
          </div>
        </div>
      )}

      {overview.status === "ready" && (
        <>
          {overview.summary.last_run && <ProvenanceBanner run={overview.summary.last_run} labels={t.provenance} />}

          {overview.summary.last_run && ["running", "published"].includes(overview.summary.last_run.status) && (
            <div role="status" className="card-surface flex flex-wrap items-center justify-between gap-3 p-4 text-sm text-muted" data-testid="telemetry-processing">
              <span>{t.states.processing}</span>
              <RetryButton label={t.refresh} onClick={refresh} />
            </div>
          )}

          {state !== "empty" && <SummaryPanel summary={overview.summary} labels={t} locale={locale} />}

          <details className="card-surface p-4" data-testid="telemetry-processing-details" open={overview.summary.last_run?.status === "failed" || undefined}>
            <summary className="cursor-pointer font-mono text-xs text-muted">{t.source.title} · {t.run.title}</summary>
          <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
            <SourceStatus health={overview.health} labels={t} locale={locale} />
            {overview.summary.last_run ? (
              <LastRunCard run={overview.summary.last_run} labels={t} locale={locale} />
            ) : (
              <div className="hidden lg:block" />
            )}
          </div>
          </details>

          {state === "empty" && invalidRange && filterForm}
          {state === "empty" ? (
            <section className="card-surface p-6 sm:p-8" data-testid="telemetry-empty">
              {role === "analyst" ? (
                // Analysts only see sensors marked visible to them: never claim that no data exists.
                <>
                  <h2 className="font-display text-xl font-semibold text-fg" data-testid="telemetry-empty-analyst">
                    {t.states.emptyAnalystTitle}
                  </h2>
                  <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">{t.states.emptyAnalystBody}</p>
                </>
              ) : (
                <>
                  <h2 className="font-display text-xl font-semibold text-fg">{t.states.emptyTitle}</h2>
                  <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">{t.states.emptyBody}</p>
                </>
              )}
              {overview.summary.runs_total === 0 && process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1" ? (
                <p className="mt-4 text-sm text-muted" data-testid="telemetry-windows-hint">{t.states.windowsHint}</p>
              ) : overview.summary.runs_total === 0 ? (
                <div className="mt-4 space-y-2">
                  <p className="text-sm text-muted">{t.states.labHint}</p>
                  {t.states.emptySteps.map((step) => <code key={step} className="block w-fit max-w-full break-all rounded-md border border-line bg-surface px-3 py-1.5 text-xs">{step}</code>)}
                  {role === "admin" && <p className="text-sm text-muted">{t.states.localImportHint}</p>}
                </div>
              ) : (
                <p className="mt-4 text-sm text-muted">{t.states.noOutput}</p>
              )}
            </section>
          ) : (
            <>
              <p className="max-w-3xl border-l border-line-strong pl-4 font-mono text-xs leading-relaxed text-muted">{t.scopeNote}</p>

              <section aria-labelledby="events-title" className="space-y-5">
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <div>
                    <h2 id="events-title" className="font-display text-2xl font-semibold tracking-tight text-fg">
                      {t.events.title}
                    </h2>
                    <p className="mt-1 text-sm text-muted">{t.events.lead}</p>
                  </div>
                  <RetryButton label={t.refresh} onClick={refresh} testId="telemetry-refresh" />
                </div>

                {filterForm}

                {invalidRange ? null : current === null ? (
                  <div role="status" data-testid="events-loading" className="space-y-2">
                    <p className="sr-only">{t.events.loadingList}</p>
                    <Skeleton className="h-14" />
                    <Skeleton className="h-14" />
                    <Skeleton className="h-14" />
                  </div>
                ) : "failure" in current ? (
                  <div role="alert" className="card-surface p-5" data-testid="events-error">
                    <p className="font-display text-lg font-semibold text-danger">{t.events.listError}</p>
                    <p className="mt-2 text-sm text-muted">{errorHint(t, safeFailureCode(current.failure, t))}</p>
                    <p className="mt-3 font-mono text-xs text-fg">
                      {t.states.errorCode}: <span data-testid="events-error-code">{safeFailureCode(current.failure, t)}</span>
                    </p>
                    <RetryButton label={t.states.retry} onClick={refresh} />
                  </div>
                ) : current.items.length === 0 ? (
                  <p className="card-surface p-6 text-sm text-muted" data-testid="events-empty" role="status">
                    {role === "analyst" ? t.events.filterEmptyAnalyst : t.events.filterEmpty}
                  </p>
                ) : (
                  <>
                    <EventsTable items={current.items} labels={t} onOpen={openDetail} selectedId={selected} />
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <p className="font-mono text-xs text-muted" role="status" data-testid="events-count">
                        {t.events.loadedCount}: {current.items.length.toLocaleString(locale)}
                        {!current.nextCursor ? ` · ${t.events.allLoaded}` : ""}
                      </p>
                      {current.nextCursor && (
                        <button
                          type="button"
                          data-testid="events-load-more"
                          disabled={more.loading}
                          onClick={() => void loadMore()}
                          className="rounded-md border border-line-strong px-4 py-2 font-mono text-xs tracking-wide text-fg uppercase transition-colors hover:border-primary hover:text-primary disabled:opacity-50"
                        >
                          {more.loading ? t.events.loadingMore : t.events.loadMore}
                        </button>
                      )}
                    </div>
                    {more.failure && (
                      <p role="alert" className="font-mono text-xs text-danger" data-testid="events-more-error">
                        {t.events.listError} · {t.states.errorCode}: {safeFailureCode(more.failure, t)}
                      </p>
                    )}
                  </>
                )}
              </section>
            </>
          )}
        </>
      )}

      {selected && <EventDetailDrawer key={selected} apiUrl={apiUrl} eventId={selected} showRelationships locale={locale} labels={t} onClose={closeDetail} onUnauthorized={expire} />}
    </div>
  );
}
