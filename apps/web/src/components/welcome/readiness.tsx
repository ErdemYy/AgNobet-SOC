"use client";

import { useCallback, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { useApi, type ApiState } from "@/components/command-center/use-api";
import { useHealth } from "@/components/health/health-provider";
import type { WelcomeLabels } from "@/i18n/welcome";
import { format } from "@/lib/format";
import type { ConnectionState } from "@/lib/health";
import { feedUrl, parseFeed, type LiveSnapshot } from "@/lib/live-network";
import { listSensors, type SensorList } from "@/lib/sensors";

type State = keyof WelcomeLabels["system"]["states"];
export interface ReadinessRow { id: "service" | "capture" | "npcap" | "permission" | "sensors"; state: State; text: string }

/** Pure: what each source said, or that it could not be read. An unread source is never called missing. */
export function readinessRows(t: WelcomeLabels["system"], windows: boolean, health: ConnectionState, live: ApiState<LiveSnapshot>,
  sensors: ApiState<SensorList>): ReadinessRow[] {
  const failed = (s: ApiState<unknown>): [State, string] => s.status === "loading" ? ["checking", ""] : ["unreachable", t.unreadable];
  const row = (id: ReadinessRow["id"], [state, text]: [State, string]): ReadinessRow => ({ id, state, text });
  const snap = live.status === "ready" ? live.data : null;
  const rows = [row("service", health === "checking" ? ["checking", ""]
    : health === "connected" || health === "restricted" ? ["ready", t.serviceReady] : ["unreachable", t.serviceDown])];
  if (!windows) rows.push(row("capture", ["unsupported", t.captureUnsupported]));
  else if (!snap) rows.push(...(["capture", "npcap", "permission"] as const).map(id => row(id, failed(live))));
  else {
    const { dependency } = snap.session, { npcap, physicalLive } = snap.authorization;
    rows.push(
      row("capture", dependency === "not_scanned" ? ["unchecked", t.captureUnscanned]
        : snap.adapters.some(a => a.ready) ? ["ready", t.captureReady] : ["missing", t.captureMissing]),
      row("npcap", npcap === "PASS" ? ["ready", t.npcapReady] : npcap === null ? ["unreachable", t.unreadable] : ["missing", t.npcapMissing]),
      row("permission", physicalLive === "ACCEPTED" ? ["ready", t.permissionOn] : ["off", t.permissionOff]));
  }
  if (sensors.status !== "ready") rows.push(row("sensors", failed(sensors)));
  else {
    const total = sensors.data.items.length, active = sensors.data.items.filter(s => s.status === "active").length;
    rows.push(row("sensors", total === 0 ? [windows ? "off" : "missing", windows ? t.sensorsNone : t.sensorsNoneServer]
      : active > 0 ? ["ready", format(t.sensorsActive, { active, total })] : ["off", format(t.sensorsIdle, { total })]));
  }
  return rows;
}

/** Reads the same status endpoints as the rest of the application. It never scans, starts or enables anything. */
export function Readiness({ labels: t, windows }: { labels: WelcomeLabels["system"]; windows: boolean }) {
  const { request } = useSession();
  const { health, refresh } = useHealth();
  const [revision, setRevision] = useState(0);
  const loadLive = useCallback((signal: AbortSignal) => request(feedUrl("snapshot"), { parse: parseFeed, signal }), [request]);
  const loadSensors = useCallback((signal: AbortSignal) => listSensors(request, signal), [request]);
  const live = useApi(windows ? loadLive : null, revision), sensors = useApi(loadSensors, revision);
  const rows = readinessRows(t, windows, health.state, live, sensors);
  return <>
    <dl className="wl-rows" data-testid="welcome-readiness">
      {rows.map(r => <div key={r.id} data-testid={`ready-${r.id}`} data-state={r.state}>
        <dt>{t[r.id]}</dt>
        <dd><span className="wl-state" data-state={r.state}>{t.states[r.state]}</span>{r.text && <span>{r.text}</span>}</dd>
      </div>)}
    </dl>
    <button type="button" className="auth-button wl-refresh" data-kind="quiet" data-testid="welcome-refresh"
      onClick={() => { refresh(); setRevision(n => n + 1); }}>{t.refresh}</button>
  </>;
}
