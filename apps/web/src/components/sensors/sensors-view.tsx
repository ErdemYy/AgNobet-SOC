"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { apiFailureCode, isForbidden, type ApiFailure } from "@/lib/api";
import { formatDateTime, format } from "@/lib/format";
import { errorMessage } from "@/lib/error-messages";
import { listSensors, updateSensor, type Sensor, type SensorList } from "@/lib/sensors";

import { DataTable, type Column } from "../ui/data-table";
import { Button, Dialog, Notice } from "../ui/primitives";
import { Skeleton } from "../telemetry/shared";
import { SensorForm } from "./sensor-form";
import { OperationsHealthPanel } from "./sensor-operations";
import {MetricCard} from "../ui/soc";
import { reasonText, SensorStatusChip, type SensorLabels } from "./sensor-status";

type State =
  | { status: "loading" }
  | { status: "ready"; list: SensorList }
  | { status: "error"; failure: ApiFailure };

export function SensorsView({ labels }: { labels: SensorLabels }) {
  const { request, isAdmin } = useSession();
  const [state, setState] = useState<State>({ status: "loading" });
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [confirmDisable, setConfirmDisable] = useState<Sensor | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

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
    const result = await updateSensor(request, sensor.id, change);
    setBusyId(null);
    if (!result.ok) {
      setNotice({ tone: "danger", text: errorMessage(labels.errors, result.failure) });
      return;
    }
    // Status is derived server-side; reload the list so it reflects the new evidence.
    replace(result.data);
    setReload((n) => n + 1);
  }

  const t = labels;
  const windowMinutes = state.status === "ready" ? state.list.active_window_minutes : 15;

  const columns: Column<Sensor>[] = [
    {
      key: "name",
      header: t.columns.name,
      cell: (s) => (
        <span className="min-w-0 text-right md:text-left">
          <Link href={`/sensors/${s.id}`} className="font-medium text-fg underline-offset-4 hover:text-primary hover:underline" data-testid="sensor-name-link">
            {s.name}
          </Link>
          <span className="mt-1 block font-mono text-[11px] text-muted">
            {t.kinds[s.kind]} · {t.modes[s.mode]}
          </span>
        </span>
      ),
    },
    {
      key: "status",
      header: t.columns.status,
      cell: (s) => (
        <span className="min-w-0 text-right md:text-left">
          <SensorStatusChip sensor={s} labels={t} />
          <span className="mt-2 block max-w-xs text-xs leading-relaxed text-muted" data-testid="sensor-reason">
            {reasonText(s.status_reason, t, windowMinutes)}
          </span>
        </span>
      ),
    },
    {
      key: "obs",
      header: t.columns.observations,
      className: "font-mono text-xs",
      cell: (s) => <span>{s.observation_count.toLocaleString()}</span>,
    },
    {
      key: "activity",
      header: t.columns.lastActivity,
      className: "font-mono text-xs",
      cell: (s) => <span className="text-right md:text-left">{formatDateTime(s.last_activity_at, t.never)}</span>,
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
                  onClick={() => (s.enabled ? setConfirmDisable(s) : void patch(s, { enabled: true }))}
                >
                  {s.enabled ? t.form.disable : t.form.enable}
                </Button>
                <Button
                  data-testid="sensor-toggle-visible"
                  disabled={busyId === s.id}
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

  return (
    <div className="space-y-6" data-testid="sensors-state" data-state={state.status}>
      <p className="max-w-3xl border-l border-line-strong pl-4 font-mono text-xs leading-relaxed text-muted">{t.evidenceNote}</p>
      {state.status==="ready"&&<div className="grid min-w-0 gap-3 sm:grid-cols-3"><MetricCard label={t.operations.inventory} value={state.list.items.length} note={t.operations.lead}/><MetricCard label={t.operations.offline} value={state.list.items.filter(s=>s.mode==="offline_pcap").length} note={t.operations.heartbeatNote}/><MetricCard label={t.operations.remote} value={state.list.items.filter(s=>s.mode==="remote").length} note={t.operations.disabled}/></div>}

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
            {t.states.errorCode}: <span data-testid="sensors-error-code">{apiFailureCode(state.failure)}</span>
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
          ) : (
            <DataTable
              columns={columns}
              rows={state.list.items}
              rowKey={(s) => s.id}
              rowTestId="sensor-row"
              testId="sensors-table"
              label={t.title}
              rowAttrs={(s) => ({ "data-sensor-name": s.name, "data-status": s.status, "data-mode": s.mode })}
            />
          )}
        </section>
      )}

      {/* Admin-only controls: not rendered at all for analysts (the API enforces it as well). */}
      {isAdmin&&<OperationsHealthPanel labels={t.operations}/>}
      {isAdmin && (
        <section aria-labelledby="register-sensor" className="card-surface p-5 sm:p-7" data-testid="sensor-register">
          <h2 id="register-sensor" className="font-display text-2xl font-semibold tracking-tight text-fg">
            {t.form.registerTitle}
          </h2>
          <p className="mt-1 mb-6 max-w-2xl text-sm leading-relaxed text-muted">{t.form.registerLead}</p>
          <SensorForm
            labels={t}
            onSaved={(saved) => {
              replace(saved);
              setReload((n) => n + 1);
            }}
          />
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
}
