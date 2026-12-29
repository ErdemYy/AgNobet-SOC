import { DETECTOR_NAMES } from "@/components/live-network/attack-lab";
import Link from "next/link";
import type { ReactNode } from "react";

import { Icon } from "@/components/shell/icons";
import type { CommandLabels } from "@/i18n/command-center";
import { fill } from "@/i18n/command-center";
import { EndReason } from "@/components/ui/end-reason";
import { endpointName } from "@/lib/command-center";
import type { Locale } from "@/i18n/config";
import { titleOf, type SignalItem } from "@/lib/detections";
import type { FeedState } from "@/lib/live-feed";
import { atLeast, endpointsCapped, type LiveSnapshot } from "@/lib/live-network";

type L = CommandLabels["cc"];
const clock = (at: string | number, locale: string) => new Date(at).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", second: "2-digit" });

function Facts({ title, rows, children, testId }: { title: string; rows?: [string, ReactNode, "ok" | "off" | undefined][]; children?: ReactNode; testId: string }) {
  return <div className="cc-facts" data-testid={testId}><h3>{title}</h3>{children}
    {rows && <dl>{rows.map(([label, value, state]) => <div key={label}><dt>{label}</dt><dd data-state={state}>{value}</dd></div>)}</dl>}</div>;
}

/** What the API still knows about the session that ended, or a plain statement that there was none. */
export function LastSession({ snap, t, locale }: { snap: LiveSnapshot; t: L; locale: Locale }) {
  const s = snap.session, w = t.last, n = (v: number) => v.toLocaleString(locale);
  if (!s.captureSource) return <Facts title={w.title} testId="last-session"><p>{w.none}</p></Facts>;
  return <Facts title={w.title} testId="last-session" rows={[
    [w.source, t.origins[s.captureSource], undefined],
    [w.started, snap.runtime?.startedAt ? clock(snap.runtime.startedAt, locale) : w.unknown, undefined],
    [w.duration, s.elapsedSeconds === null ? w.unknown : `${n(Math.round(s.elapsedSeconds))} ${w.seconds}`, undefined],
    [w.packets, n(s.packets), undefined],
    [w.devices, atLeast(snap.devices.count, endpointsCapped(snap.devices), locale), undefined],
    ...(s.reason ? [[w.reason, <EndReason key="reason" code={s.reason} locale={locale} />, undefined] as [string, ReactNode, undefined]] : []),
  ]} />;
}

/** Replaces the empty topology and traffic panels while nothing is monitored. */
export function IdleOverview({ snap, t, locale, admin }: { snap: LiveSnapshot; t: L; locale: Locale; admin: boolean }) {
  const a = snap.authorization, r = t.readiness, ready = snap.adapters.filter(x => x.ready).length;
  const canStart = admin && a.canStart;
  return <section className="cc-idle" data-testid="monitor-idle" aria-labelledby="cc-idle-title">
    <div className="cc-idle-lead">
      <Icon name="pulse" size={22} />
      <div><h2 id="cc-idle-title">{t.monitor.idleTitle}</h2><p>{t.monitor.idleBody}</p>
        {canStart
          ? <Link href="/live#capture" className="cc-button" data-variant="primary" data-testid="monitor-start" title={t.monitor.startNote}>{t.monitor.start}</Link>
          : <p className="cc-idle-note" data-testid="monitor-no-start">{admin ? t.monitor.blocked : t.monitor.noPermission}</p>}</div>
    </div>
    <Facts title={r.title} testId="readiness" rows={[
      [r.npcap, a.npcap === "PASS" ? r.ready : a.npcap === null ? t.unknown : r.notReady, a.npcap === "PASS" ? "ok" : "off"],
      [r.physical, a.physicalLive === "ACCEPTED" ? r.on : r.off, a.physicalLive === "ACCEPTED" ? "ok" : "off"],
      [r.adapters, snap.adapters.length ? `${ready}/${snap.adapters.length}` : r.notScanned, ready > 0 ? "ok" : "off"],
      [r.permission, a.canStart ? r.granted : r.denied, a.canStart ? "ok" : "off"],
    ]} />
    <LastSession snap={snap} t={t} locale={locale} />
  </section>;
}

/** The one place that says the connection is lost. Panels below only say that their value is unknown. */
export function ConnectionAlert({ state, readAt, t, locale }: { state: FeedState; readAt: number | null; t: L; locale: string }) {
  if (state === "polling") return <div className="cc-banner" data-tone="info" role="status" data-testid="cc-fallback"><Icon name="refresh" size={18} />
    <div className="min-w-0"><strong>{t.monitor.pollingTitle}</strong><p>{t.monitor.polling}</p></div></div>;
  if (state !== "unavailable" && state !== "ended") return null;
  return <div className="cc-banner" data-tone="error" role="alert" data-testid="cc-disconnected"><Icon name="alert" size={20} />
    <div className="min-w-0"><strong>{t.monitor.lostTitle}</strong><p>{state === "ended" ? t.monitor.endedBody : t.monitor.lostBody}</p></div>
    <p className="cc-banner-time" data-testid="last-read">{readAt === null ? t.monitor.neverRead
      : <>{t.monitor.lastRead}: <time dateTime={new Date(readAt).toISOString()}>{clock(readAt, locale)}</time></>}</p></div>;
}

/**
 * The first signal of the rule-based ranking. `data-method` names how it was chosen; a future assessment by a model
 * would be a different method with its own label, never this one.
 */
export function PriorityReview({ top, t, locale, onInspect }: { top: SignalItem | null; t: L; locale: Locale; onInspect: (id: string, el: HTMLElement) => void }) {
  const r = t.review;
  if (!top) return <p className="cc-empty" data-testid="review-empty">{r.nothing}</p>;
  return <div className="cc-panel-body cc-review" data-testid="priority-review">
    <div className="cc-review-head"><span className="cc-pill" data-severity={top.severity}>{t.severities[top.severity]}</span>
      <strong>{titleOf(top, locale)}</strong></div>
    <dl>
      <div><dt>{r.detected}</dt><dd><time dateTime={top.detected_at}>{new Date(top.detected_at).toLocaleString(locale, { dateStyle: "short", timeStyle: "short" })}</time> · {fill(r.confidence, { n: Math.round(top.confidence * 100) })}</dd></div>
      <div><dt>{t.threats.source}</dt><dd>{endpointName(top.src_ip, locale)} · {top.is_synthetic ? t.threats.synthetic : t.origins[top.origin]}</dd></div>
      <div><dt>{r.detector}</dt><dd>{DETECTOR_NAMES[locale === "en" ? "en" : "tr"][top.detector] ?? top.detector}</dd></div>
    </dl>
    <div className="cc-review-foot"><button type="button" className="cc-button" data-size="sm" aria-haspopup="dialog" onClick={e => onInspect(top.id, e.currentTarget)}>{r.inspect}</button>
      <p className="cc-fine">{r.basis}</p></div>
  </div>;
}
