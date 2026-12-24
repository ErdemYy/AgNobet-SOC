"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { apiFailureCode, type ApiFailure } from "@/lib/api";
import { errorMessage, failureDiagnostic } from "@/lib/error-messages";
import { formatDateTime } from "@/lib/format";
import { getSensor, type Sensor } from "@/lib/sensors";

import { Skeleton } from "../telemetry/shared";
import { Button, Notice } from "../ui/primitives";
import { SensorForm } from "./sensor-form";
import { SensorOperationsPanel } from "./sensor-operations";
import { reasonText, SensorCapabilities, SensorStatusChip, SourceHealthNote, type SensorLabels } from "./sensor-status";

type State =
  | { status: "loading" }
  | { status: "ready"; sensor: Sensor; windowMinutes: number }
  | { status: "error"; failure: ApiFailure };

function Row({ label, hint, children, testId }: { label: string; hint?: string; children: ReactNode; testId?: string }) {
  return (
    <div className="grid gap-1 py-3.5 sm:grid-cols-[minmax(0,14rem)_1fr] sm:gap-6">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="min-w-0 text-sm break-words text-fg" data-testid={testId}>
        {children}
        {hint && <span className="mt-1 block max-w-xl text-xs leading-relaxed text-muted">{hint}</span>}
      </dd>
    </div>
  );
}

export function SensorDetail({ id, labels }: { id: string; labels: SensorLabels }) {
  const { request, isAdmin } = useSession();
  const [state, setState] = useState<State>({ status: "loading" });
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(false);
  const [revision, setRevision] = useState(0);
  const t = labels;
  const d = t.detail;

  useEffect(() => {
    const ctrl = new AbortController();
    void (async () => {
      const one = await getSensor(request, id, ctrl.signal);
      if (ctrl.signal.aborted) return;
      if (!one.ok) {
        setState({ status: "error", failure: one.failure });
        return;
      }
      setState({ status: "ready", sensor: one.data, windowMinutes: one.data.active_window_minutes ?? 15 });
    })();
    return () => ctrl.abort();
  }, [request, id, revision]);

  function refresh() {
    setEditing(false);
    setSaved(false);
    setState({ status: "loading" });
    setRevision(value => value + 1);
  }

  const none = d.none;

  return (
    <div className="space-y-6" data-testid="sensor-detail-state" data-state={state.status}>
      <Link href="/sensors" className="inline-flex font-mono text-xs tracking-wide text-muted uppercase transition-colors hover:text-fg">
        ← {d.back}
      </Link>

      {state.status === "loading" && (
        <div role="status" className="space-y-3">
          <p className="sr-only">{t.states.loading}</p>
          <Skeleton className="h-32" />
          <Skeleton className="h-48" />
        </div>
      )}

      {state.status === "error" && (
        <div role="alert" className="card-surface p-6 sm:p-8" data-testid="sensor-detail-error">
          {state.failure.kind === "api" && state.failure.status === 404 ? (
            <>
              <p className="font-display text-xl font-semibold text-fg">{t.states.notFoundTitle}</p>
              <p className="mt-2 text-sm text-muted">{t.states.notFoundBody}</p>
            </>
          ) : (
            <>
              <p className="font-display text-xl font-semibold text-danger">
                {state.failure.kind === "network" ? t.states.disconnectedTitle : t.states.errorTitle}
              </p>
              <p className="mt-2 text-sm text-muted">{errorMessage(t.errors, state.failure)}</p>
              <p className="mt-4 font-mono text-xs text-fg">
                {t.states.errorCode}: {Object.hasOwn(t.errors, apiFailureCode(state.failure)) ? apiFailureCode(state.failure) : failureDiagnostic(state.failure)}
              </p>
              <Button onClick={refresh} className="mt-4">{t.retry}</Button>
            </>
          )}
        </div>
      )}

      {state.status === "ready" && (
        <>
          <section className="card-surface p-5 sm:p-7" aria-labelledby="sensor-title">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="min-w-0">
                <p className="section-index">
                  {t.kinds[state.sensor.kind]} · {t.modes[state.sensor.mode]}
                </p>
                <h2 id="sensor-title" className="mt-2 font-display text-3xl font-semibold tracking-tight break-words text-fg" data-testid="sensor-title">
                  {state.sensor.name}
                </h2>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <SensorStatusChip sensor={state.sensor} labels={t} />
                <Button onClick={refresh} disabled={editing}>{t.refresh}</Button>
              </div>
            </div>
            <p className="mt-4 max-w-2xl text-sm leading-relaxed text-muted" data-testid="sensor-reason">
              {reasonText(state.sensor.status_reason, t, state.windowMinutes)}
            </p>
            {state.sensor.mode === "remote" && (
              <p className="mt-3 max-w-2xl border-l border-line-strong pl-3 font-mono text-xs leading-relaxed text-muted" data-testid="sensor-remote-note">
                {t.remoteNote}
              </p>
            )}
            <div className="mt-4">
              <SensorCapabilities mode={state.sensor.mode} {...(state.sensor.capabilities ? {capabilities:state.sensor.capabilities} : {})} labels={t} />
            </div>
          </section>

          {process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1"
            ? <Notice live={false}>{t.windowsOperationsUnavailable}</Notice>
            : <SensorOperationsPanel key={state.sensor.updated_at} sensor={state.sensor} labels={t.operations} identityLabel={t.panel.identity}/>}
          <section className="card-surface p-5 sm:p-7" aria-labelledby="evidence-title">
            <h2 id="evidence-title" className="section-index">
              {d.evidence}
            </h2>
            <dl className="mt-3 divide-y divide-line">
              <Row label={d.lastActivity} hint={d.lastActivityHint} testId="sensor-last-activity">
                <span className="font-mono text-xs">{formatDateTime(state.sensor.last_activity_at, t.never)}</span>
              </Row>
              <Row label={d.lastTraffic} hint={d.lastTrafficHint} testId="sensor-last-traffic">
                <span className="font-mono text-xs">{formatDateTime(state.sensor.last_traffic_at, t.never)}</span>
              </Row>
              {state.sensor.source_health && <Row label={t.sourceHealth.title}>
                <SourceHealthNote health={state.sensor.source_health} labels={t.sourceHealth} never={t.never} />
              </Row>}
              <Row label={d.observations} testId="sensor-observations">
                <span className="font-mono text-xs">{state.sensor.observation_count.toLocaleString()}</span>
              </Row>
            </dl>
            {state.sensor.observation_count > 0 && (
              <Link href={`/orbital?sensor=${encodeURIComponent(state.sensor.id)}`} data-testid="sensor-evidence-link" className="mt-3 inline-flex min-h-10 items-center text-sm font-medium text-primary underline underline-offset-4">
                {t.panel.openEvidence}
              </Link>
            )}
          </section>

          <section className="card-surface p-5 sm:p-7" aria-labelledby="meta-title">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="meta-title" className="section-index">
                {d.metadata}
              </h2>
              {isAdmin && !editing && (
                <Button onClick={() => { setSaved(false); setEditing(true); }} data-testid="sensor-edit">
                  {d.edit}
                </Button>
              )}
            </div>
            {saved && <div className="mt-4"><Notice tone="success" testId="sensor-edit-saved">{t.form.updated}</Notice></div>}
            {editing && isAdmin ? (
              <div className="mt-5">
                <h3 className="font-display text-xl font-semibold text-fg">{d.editTitle}</h3>
                <p className="mt-1 mb-5 text-sm text-muted">{d.editLead}</p>
                <SensorForm
                  labels={t}
                  sensor={state.sensor}
                  onCancel={() => setEditing(false)}
                  onReload={refresh}
                  onSaved={(saved) => {
                    setState({ status: "ready", sensor: saved, windowMinutes: state.windowMinutes });
                    setEditing(false);
                    setSaved(true);
                  }}
                />
              </div>
            ) : (
              <dl className="mt-3 divide-y divide-line">
                <Row label={d.id}>
                  <span className="font-mono text-xs break-all">{state.sensor.id}</span>
                </Row>
                <Row label={d.enabled}>{state.sensor.enabled ? d.yes : d.no}</Row>
                {isAdmin && <Row label={t.columns.visibility}>{state.sensor.analyst_visible ? t.visibility.visible : t.visibility.hidden}</Row>}
                <Row label={d.engineVersion}>{state.sensor.engine_version ?? none}</Row>
                <Row label={d.configVersion}>{state.sensor.config_version ?? none}</Row>
                <Row label={d.hostname}>{state.sensor.hostname ?? none}</Row>
                <Row label={d.networkScope}>
                  <span className="font-mono text-xs">{state.sensor.network_scope ?? none}</span>
                </Row>
                <Row label={d.description}>{state.sensor.description ?? none}</Row>
                <Row label={d.registeredAt}>
                  <span className="font-mono text-xs">{formatDateTime(state.sensor.registered_at)}</span>
                </Row>
                <Row label={d.updatedAt}>
                  <span className="font-mono text-xs">{formatDateTime(state.sensor.updated_at)}</span>
                </Row>
              </dl>
            )}
          </section>
        </>
      )}
    </div>
  );
}
