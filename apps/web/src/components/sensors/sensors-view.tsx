"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { apiFailureCode, isForbidden, type ApiFailure } from "@/lib/api";
import { formatDateTime, format } from "@/lib/format";
import { errorMessage, failureDiagnostic } from "@/lib/error-messages";
import { SENSOR_MODES, SENSOR_STATUSES, isStaleSensorUpdate, listSensors, updateSensor, type Sensor, type SensorList } from "@/lib/sensors";

import { DataTable, type Column } from "../ui/data-table";
import { Button, Chip, Dialog, Notice, SelectField, TextField } from "../ui/primitives";
import { Skeleton } from "../telemetry/shared";
import { SensorForm } from "./sensor-form";
import { OperationsHealthPanel } from "./sensor-operations";
import { IdsEnginesPanel } from "./ids-engines-panel";
import { CaptureSpoolPanel } from "./capture-spool-panel";
import {MetricCard} from "../ui/soc";
import { Fold } from "../ui/fold";
import { Tabs } from "../ui/tabs";
import { SourcesNow, sourcesNow } from "./sources-now";
import { reasonText, SensorCapabilities, SensorStatusChip, SourceHealthNote, type SensorLabels } from "./sensor-status";

const PAGE_SIZE = 25;
const WINDOWS = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1";

type State =
  | { status: "loading" }
  | { status: "ready"; list: SensorList }
  | { status: "error"; failure: ApiFailure };

export function SensorsView({ labels, locale }: { labels: SensorLabels; locale: string }) {
  const { request, isAdmin } = useSession();
  const [state, setState] = useState<State>({ status: "loading" });
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [confirmDisable, setConfirmDisable] = useState<Sensor | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [source, setSource] = useState("");
  const [status, setStatus] = useState("");
  const [connection, setConnection] = useState("");
  const [offset, setOffset] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    void listSensors(request, ctrl.signal).then((result) => {
      if (ctrl.signal.aborted) return;
      setState(result.ok ? { status: "ready", list: result.data } : { status: "error", failure: result.failure });
    });
    return () => ctrl.abort();
  }, [request, reload]);

  const refresh = useCallback(() => {
    setState((prev) => (prev.status === "ready" ? prev : { status: "loading" }));
    setReload((n) => n + 1);
  }, []);

  const replace = useCallback((saved: Sensor) => {
    setState((prev) =>
      prev.status === "ready"
        ? {
            status: "ready",
            list: {
              ...prev.list,
              items: prev.list.items.some((s) => s.id === saved.id)
                ? prev.list.items.map((s) => (s.id === saved.id ? saved : s))
                : [...prev.list.items, saved].sort((a, b) => a.name.localeCompare(b.name)),
            },
          }
        : prev,
    );
  }, []);

  async function patch(sensor: Sensor, change: { enabled?: boolean; analyst_visible?: boolean }) {
    setBusyId(sensor.id);
    setNotice(null);
    const result = await updateSensor(request, sensor.id, { ...change, expected_updated_at: sensor.updated_at });
    setBusyId(null);
    if (!result.ok) {
      const code = apiFailureCode(result.failure);
      const conflict = isStaleSensorUpdate(code);
      setNotice({ tone: "danger", text: conflict ? labels.errors.sensor_changed : errorMessage(labels.errors, result.failure) });
      if (conflict) refresh();
      return;
    }
    // Status is derived server-side; reload the list so it reflects the new evidence.
    replace(result.data);
    setReload((n) => n + 1);
    setNotice({ tone: "success", text: labels.form.updated });
  }

  const t = labels;
  const windowMinutes = state.status === "ready" ? state.list.active_window_minutes : 15;
  const items = state.status === "ready" ? state.list.items : [];
  const needle = query.trim().toLowerCase();
  const matches = items.filter(s =>
    (!source || s.mode === source) && (!status || s.status === status)
    && (!connection || s.connection_state === connection)
    && (!needle || [s.name, s.description, s.hostname].some(value => value?.toLowerCase().includes(needle)))
  );
  const start = Math.min(offset, Math.max(0, Math.floor((matches.length - 1) / PAGE_SIZE) * PAGE_SIZE));
  const page = matches.slice(start, start + PAGE_SIZE);

  const columns: Column<Sensor>[] = [
    {
      key: "name",
      header: t.columns.name,
      cell: (s) => (
        <div className="min-w-0 space-y-2 break-words text-right md:text-left">
          <Link href={`/sensors/${s.id}`} className="touch-target inline-flex min-h-8 items-center font-medium text-fg underline-offset-4 hover:text-primary hover:underline" data-testid="sensor-name-link">
            {s.name}
          </Link>
          <span className="mt-1 block font-mono text-[11px] text-muted">
            {t.kinds[s.kind]} · {t.modes[s.mode]}
          </span>
          <SensorCapabilities mode={s.mode} {...(s.capabilities ? { capabilities: s.capabilities } : {})} labels={t} />
        </div>
      ),
    },
    {
      key: "status",
      header: t.columns.status,
      cell: (s) => (
        <div className="min-w-0 text-right md:text-left">
          <SensorStatusChip sensor={s} labels={t} />
          <span className="mt-2 block max-w-xs text-xs leading-relaxed text-muted" data-testid="sensor-reason">
            {reasonText(s.status_reason, t, windowMinutes)}
          </span>
          {s.source_health && <div className="mt-2"><SourceHealthNote health={s.source_health} labels={t.sourceHealth} never={t.never} /></div>}
        </div>
      ),
    },
    {
      key: "trust",
      header: t.panel.trust,
      cell: (s) => <div className="min-w-0 space-y-2 text-xs" data-testid="sensor-row-trust">
        <p>{s.trust_state ? t.operations.states[s.trust_state] : t.panel.missing}</p>
        {s.mode === "remote" && <p className="text-muted">{t.operations.certificateStates[s.certificate_state ?? "unknown"]}</p>}
      </div>,
    },
    {
      key: "activity",
      header: t.panel.traffic,
      cell: (s) => <dl className="min-w-0 space-y-2 break-words text-xs" data-testid="sensor-row-evidence">
        <div><dt className="text-muted">{t.detail.lastActivity}</dt><dd>{formatDateTime(s.last_activity_at, t.never)}</dd></div>
        <div><dt className="text-muted">{t.detail.lastTraffic}</dt><dd>{formatDateTime(s.last_traffic_at, t.never)}</dd></div>
        <div><dt className="text-muted">{t.columns.observations}</dt><dd>{s.observation_count.toLocaleString()}</dd></div>
      </dl>,
    },
    {
      key: "heartbeat", header: t.panel.heartbeat,
      cell: (s) => <div className="min-w-0 space-y-2 break-words text-xs" data-testid="sensor-row-heartbeat">
        {s.mode === "offline_pcap" ? <span className="text-muted">—</span> : <>
          <Chip tone={s.connection_state === "verified_recent" ? "success" : s.connection_state === "stale" ? "warning" : "muted"}>
            {s.connection_state ? t.operations.connectionStates[s.connection_state] : t.panel.missing}
          </Chip>
          <p className="text-muted">{formatDateTime(s.last_authenticated_heartbeat_at ?? null, t.never)}</p>
        </>}
      </div>,
    },
    ...(isAdmin
      ? [
          {
            key: "visibility",
            header: t.columns.visibility,
            className: "text-xs",
            cell: (s: Sensor) => <span className="text-right md:text-left">{s.analyst_visible ? t.visibility.visible : t.visibility.hidden}</span>,
          },
          {
            key: "actions",
            header: t.columns.actions,
            unlabeled: true,
            cell: (s: Sensor) => (
              <span className="flex w-full flex-wrap gap-2 md:w-auto">
                <Button
                  data-testid="sensor-toggle-enabled"
                  loading={busyId === s.id}
                  disabled={busyId !== null}
                  onClick={() => (s.enabled ? setConfirmDisable(s) : void patch(s, { enabled: true }))}
                >
                  {s.enabled ? t.form.disable : t.form.enable}
                </Button>
                <Button
                  data-testid="sensor-toggle-visible"
                  disabled={busyId !== null}
                  onClick={() => void patch(s, { analyst_visible: !s.analyst_visible })}
                >
                  {s.analyst_visible ? t.form.makeHidden : t.form.makeVisible}
                </Button>
              </span>
            ),
          },
        ]
      : []),
  ];

  const engines = <IdsEnginesPanel labels={t.engines} source={t.sourceHealth} never={t.never} />;
  const spool = <CaptureSpoolPanel labels={t} never={t.never} locale={locale} />;
  const register = <SensorForm labels={t} onSaved={(saved) => {
    replace(saved);
    setReload((n) => n + 1);
  }} />;
  const list = (
    <div className="space-y-6" data-testid="sensors-state" data-state={state.status}>
      <p className="max-w-3xl text-sm leading-relaxed text-muted">{t.evidenceNote}</p>
      {state.status==="ready"&&<div className="soc-metric-grid"><MetricCard label={t.operations.inventory} value={state.list.items.length} note={t.operations.lead}/><MetricCard label={t.operations.offline} value={state.list.items.filter(s=>s.mode==="offline_pcap").length} note={t.operations.heartbeatNote}/><MetricCard label={t.operations.remote} value={state.list.items.filter(s=>s.mode==="remote").length} note={t.operations.disabled}/></div>}
      {!WINDOWS && <>{engines}{spool}</>}

      {state.status === "loading" && (
        <div role="status" data-testid="sensors-loading" className="space-y-2">
          <p className="sr-only">{t.states.loading}</p>
          <Skeleton className="h-20" />
          <Skeleton className="h-20" />
          <Skeleton className="h-20" />
        </div>
      )}

      {state.status === "error" && (
        <div role="alert" className="card-surface p-6 sm:p-8" data-testid="sensors-error">
          <p className="font-display text-xl font-semibold text-danger">
            {state.failure.kind === "network" ? t.states.disconnectedTitle : isForbidden(state.failure) ? t.states.forbiddenTitle : t.states.errorTitle}
          </p>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">
            {state.failure.kind === "network" ? t.states.disconnectedBody : errorMessage(t.errors, state.failure)}
          </p>
          <p className="mt-4 font-mono text-xs text-fg">
            {t.states.errorCode}: <span data-testid="sensors-error-code">{Object.hasOwn(t.errors, apiFailureCode(state.failure)) ? apiFailureCode(state.failure) : failureDiagnostic(state.failure)}</span>
          </p>
          <div className="mt-5">
            <Button onClick={refresh}>{t.retry}</Button>
          </div>
        </div>
      )}

      {state.status === "ready" && (
        <section aria-label={t.title} className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="font-mono text-xs text-muted" data-testid="sensors-window">
              {format(t.windowNote, { minutes: windowMinutes })}
            </p>
            <Button onClick={refresh} data-testid="sensors-refresh">
              {t.refresh}
            </Button>
          </div>

          {notice && (
            <Notice tone={notice.tone} testId="sensors-notice">
              {notice.text}
            </Notice>
          )}

          {state.list.items.length === 0 ? (
            <div className="card-surface p-6 sm:p-8" data-testid="sensors-empty" role="status">
              <p className="font-display text-xl font-semibold text-fg">{t.states.emptyTitle}</p>
              <p className="mt-2 text-sm text-muted">{isAdmin ? t.states.emptyAdmin : t.states.emptyAnalyst}</p>
            </div>
          ) : <>
            <div className="card-surface grid min-w-0 gap-4 p-4 sm:grid-cols-2 xl:grid-cols-4">
              <TextField label={t.panel.search} placeholder={t.panel.searchHint} value={query} onChange={e => {setQuery(e.target.value);setOffset(0);}} data-testid="sensor-search" />
              <SelectField label={t.panel.source} value={source} onChange={e => {setSource(e.target.value);setOffset(0);}}
                options={[{value:"",label:t.panel.all}, ...SENSOR_MODES.map(value => ({value,label:t.modes[value]}))]} />
              <SelectField label={t.panel.traffic} value={status} onChange={e => {setStatus(e.target.value);setOffset(0);}}
                options={[{value:"",label:t.panel.all}, ...SENSOR_STATUSES.map(value => ({value,label:t.statuses[value]}))]} />
              <SelectField label={t.panel.heartbeat} value={connection} onChange={e => {setConnection(e.target.value);setOffset(0);}}
                options={[{value:"",label:t.panel.all}, ...Object.entries(t.operations.connectionStates).map(([value,label]) => ({value,label}))]} />
            </div>
            {page.length ? <DataTable
              columns={columns}
              rows={page}
              rowKey={(s) => s.id}
              rowTestId="sensor-row"
              testId="sensors-table"
              label={t.title}
              rowAttrs={(s) => ({ "data-sensor-name": s.name, "data-status": s.status, "data-mode": s.mode })}
            /> : <p className="card-surface p-5 text-sm text-muted" role="status">{t.panel.noMatch}</p>}
            <div className="flex flex-wrap items-center gap-3">
              {(needle || source || status || connection) && <Button onClick={() => {setQuery("");setSource("");setStatus("");setConnection("");setOffset(0);}}>{t.panel.clear}</Button>}
              {matches.length > 0 && <p role="status" className="mr-auto text-xs text-muted">{format(t.panel.rows, {from:start+1,to:start+page.length,total:matches.length})}</p>}
              {matches.length > PAGE_SIZE && <>
                <Button disabled={start === 0} onClick={() => setOffset(start-PAGE_SIZE)}>{t.panel.previous}</Button>
                <Button disabled={start+PAGE_SIZE >= matches.length} onClick={() => setOffset(start+PAGE_SIZE)}>{t.panel.next}</Button>
              </>}
            </div>
          </>}
        </section>
      )}

      {/* Admin-only controls: not rendered at all for analysts (the API enforces it as well). */}
      {isAdmin && !WINDOWS && <OperationsHealthPanel labels={t.operations}/>}
      {isAdmin && WINDOWS && <Fold title={t.form.registerTitle} testId="sensor-register"><p className="ak-fine">{t.form.registerLead}</p>{register}</Fold>}
      {isAdmin && !WINDOWS && (
        <section aria-labelledby="register-sensor" className="card-surface p-5 sm:p-7" data-testid="sensor-register">
          <h2 id="register-sensor" className="font-display text-2xl font-semibold tracking-tight text-fg">
            {t.form.registerTitle}
          </h2>
          <p className="mt-1 mb-6 max-w-2xl text-sm leading-relaxed text-muted">{t.form.registerLead}</p>
          {register}
        </section>
      )}

      {confirmDisable && (
        <Dialog title={t.form.disableConfirmTitle} onClose={() => setConfirmDisable(null)} testId="sensor-disable-dialog">
          <p className="text-sm leading-relaxed text-muted">{format(t.form.disableConfirmBody, { name: confirmDisable.name })}</p>
          <div className="mt-6 flex flex-wrap justify-end gap-3">
            <Button onClick={() => setConfirmDisable(null)}>{t.form.cancel}</Button>
            <Button
              variant="danger"
              data-testid="sensor-disable-confirm"
              onClick={() => {
                const target = confirmDisable;
                setConfirmDisable(null);
                void patch(target, { enabled: false });
              }}
            >
              {t.form.confirm}
            </Button>
          </div>
        </Dialog>
      )}
    </div>
  );
  if (!WINDOWS) return list;
  // The Windows page answers "where does the data come from?" first; inventory and engines follow, one at a time.
  const s = sourcesNow(locale).tabs;
  return <div><SourcesNow locale={locale} /><Tabs label={s.label} testId="sensor-tabs" tabs={[
    { id: "list", label: s.list, aside: state.status === "ready" ? state.list.items.length : undefined, content: list },
    { id: "engines", label: s.engines, content: engines }, { id: "spool", label: s.spool, content: spool }]} /></div>;
}
