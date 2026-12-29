"use client";

import { useSession } from "@/components/auth/session-provider";
import type { Locale } from "@/i18n/config";
import { sourceNames } from "@/i18n/source-names";
import { useLabStatus } from "@/lib/attack-lab";
import { CAPTURING, useIdsStatus } from "@/lib/ids-feed";
import { useLiveFeed } from "@/lib/live-feed";
import { staleSample } from "@/lib/live-network";
import { useStop } from "@/lib/stop-session";
import { runtimeLabel } from "./runtime-panels";
import { StopButton, StopNotice, stoppingText } from "./stop-control";

const L = {
  tr: { label: "Süren oturum", rate: "paket/sn", packets: "paket", health: "Ölçüm", alerts: (n: string) => `${n} açık uyarı`, unknown: "Bilinmiyor",
    unknownAlerts: "Uyarı sayısı bilinmiyor", on: "İzleme sürüyor", test: "Test sürüyor", ended: "Oturum bitti", lost: "Durum bilinmiyor", stop: "Durdur" },
  en: { label: "Running session", rate: "packets/s", packets: "packets", health: "Measurement", alerts: (n: string) => `${n} open alert${n === "1" ? "" : "s"}`, unknown: "Unknown",
    unknownAlerts: "Alert count unknown", on: "Monitoring", test: "Test running", ended: "Session ended", lost: "State unknown", stop: "Stop" },
};

/**
 * Phones and tablets: what matters while a session runs, and its stop button, always in reach at the bottom edge.
 * It adds no request and no stream of its own; every value comes from the readings that the page already shares.
 */
export function SessionBar({ locale }: { locale: Locale }) {
  const t = L[locale];
  const { request, expire, isAdmin } = useSession();
  const { snap, readAt } = useLiveFeed({ request, expire });
  const ids = useIdsStatus(request);
  const lab = useLabStatus(request);
  const testing = lab.data?.running ? !lab.failed || null : lab.data && !lab.failed ? false : null;
  const capturing = snap ? CAPTURING.includes(snap.session.state) : null;
  const labStop = useStop("lab", request, testing);
  const captureStop = useStop("capture", request, capturing);
  // A test owns the capture it started: stopping the test ends both, and in the right order.
  // Once a test has ended the bar speaks of the observation again, if one still runs.
  // The two states come in separate answers: a capture state read before the test's end was confirmed is not used for that.
  const settling = labStop.phase === "stopped" && !!capturing && (readAt ?? 0) <= labStop.at;
  const isLab = !!lab.data?.running || settling || (labStop.phase !== "idle" && !(labStop.phase === "stopped" && capturing));
  const stop = isLab ? labStop : captureStop;
  if (!capturing && !lab.data?.running && stop.phase === "idle") return null;

  const n = (v: number) => v.toLocaleString(locale, { maximumFractionDigits: 0 });
  const stale = !!snap && staleSample(snap);
  const health = !snap?.runtime ? "unknown" : stale ? "stale" : snap.runtime.health;
  const source = snap?.session.captureSource ?? null;
  const open = source && ids.data && !ids.failed ? ids.data.counts[source].open : null;
  const on = isLab ? testing : capturing;
  const waiting = settling || stop.phase === "stopping" || (!isLab && snap?.session.state === "stopping");
  return <aside className="sb" aria-label={t.label} data-testid="session-bar" data-target={isLab ? "lab" : "capture"}>
    <div className="sb-facts" data-testid="bar-facts">
      <p className="sb-state"><span className="lns-dot" aria-hidden />{waiting ? stoppingText(locale) : on === null ? t.lost : !on ? t.ended : isLab ? t.test : t.on}{source && <span> · {sourceNames[locale][source]}</span>}</p>
      <p className="sb-row"><span data-testid="bar-rate">{capturing && !stale ? n(snap!.traffic.pps) : "—"} {t.rate}</span>
        <span data-testid="bar-packets">{snap ? n(snap.session.packets) : "—"} {t.packets}</span></p>
      <p className="sb-row"><a href="/live/traffic#quality" data-testid="bar-health" data-state={health}>{t.health}: {runtimeLabel(health, locale)}</a>
        <a href="/threats" data-testid="bar-alerts" data-alarm={!!open || undefined}>{open === null ? t.unknownAlerts : t.alerts(n(open))}</a></p>
    </div>
    {isAdmin && (on !== false || settling) && <StopButton stop={stop} label={t.stop} locale={locale} testId="session-bar-stop" serverStopping={waiting} />}
    {!waiting && <div className="sb-note"><StopNotice stop={stop} known={on !== null} locale={locale} testId="session-bar-note" /></div>}
  </aside>;
}
