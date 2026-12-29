"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { SessionControls } from "@/components/live-network/session-controls";
import { StopNotice } from "@/components/live-network/stop-control";
import { Icon } from "@/components/shell/icons";
import { Dialog } from "@/components/ui/primitives";
import { akisLabels, type AkisLabels } from "@/i18n/akis";
import { plainAlert } from "@/i18n/alert-plain";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { profileLiveLabels } from "@/i18n/demo-profile";
import { liveNetworkLabels } from "@/i18n/live-network";
import { useIdsStatus } from "@/lib/ids-feed";
import { useLabStatus } from "@/lib/attack-lab";
import { refreshLive, useLiveFeed } from "@/lib/live-feed";
import { atLeast, connectionsCapped, type LiveSnapshot } from "@/lib/live-network";
import { byteParts, clockTime, flowOf, isRunning, monitorPhase, readingState, wayRates, type MonitorPhase } from "@/lib/monitor-state";
import { useMotion } from "@/lib/motion";
import { useStop } from "@/lib/stop-session";
import { homeLabels } from "@/i18n/home";
import { FlowRing, type RingMode } from "./flow-ring";
import { HomePanels } from "./home-panels";

type L = AkisLabels["monitor"];
const RING: Record<MonitorPhase, RingMode> = { connecting: "unknown", lost: "unknown", off: "off", starting: "busy", on: "on", test: "on", stopping: "busy" };
/** Old addresses of the page that held everything: each section now has its own place. */
const MOVED: Record<string, string> = { "#traffic": "/live/traffic", "#quality": "/live/traffic#quality", "#detectors": "/live/traffic#detectors", "#alerts": "/threats", "#lab": "/live/lab" };

/** The start page: whether monitoring is on, what it looks at, and the one action that changes it. */
export function MonitorView({ locale }: { locale: Locale }) {
  const t = akisLabels[locale].monitor;
  const live = profileLiveLabels(liveNetworkLabels[locale], locale);
  const { request, expire, isAdmin } = useSession();
  const feed = useLiveFeed({ request, expire });
  const { snap, readAt } = feed;
  const lab = useLabStatus(request);
  const testing = lab.data?.running ? !lab.failed || null : lab.data && !lab.failed ? false : null;
  const capturing = snap ? ["starting", "running", "stopping"].includes(snap.session.state) : null;
  const captureStop = useStop("capture", request, capturing), labStop = useStop("lab", request, testing);
  // A test owns the capture that it started: stopping the test ends both, in the right order.
  const isLab = !!lab.data?.running || labStop.phase === "stopping";
  const stop = isLab ? labStop : captureStop;
  const phase = monitorPhase(feed, stop.phase);
  const moving = useMotion();
  const [setup, setSetup] = useState(false);
  const running = isRunning(phase);
  // What was last known to run decides whether a stop may be tried again without a connection.
  const [ran, setRan] = useState(false);
  if (running && !ran) setRan(true);
  if (phase === "off" && ran) setRan(false);

  useEffect(() => {
    const follow = () => {
      const { hash } = window.location;
      if (hash === "#capture") setSetup(true);
      else if (Object.hasOwn(MOVED, hash)) window.location.replace(MOVED[hash]!);
    };
    follow();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  const canStart = isAdmin && phase === "off", canStop = isAdmin && (running || (phase === "lost" && ran));
  // The window for a new session leaves as soon as one runs, whoever started it.
  const open = setup && canStart;
  const action = phase === "stopping" || phase === "starting" || phase === "connecting" ? t.phase[phase]
    : !canStart && !canStop ? null  // a button that does nothing does not promise anything
      : phase === "lost" ? t.retryStop : running ? (isLab ? t.stopTest : t.stop) : t.start;
  const act = () => { if (canStart) setSetup(true); else if (canStop) void stop.stop().then(refreshLive); };
  const s = snap?.session, reading = running && snap ? readingState(snap) : "ok";
  const known = phase !== "lost" && phase !== "connecting";
  // Nothing is wrong, but a person has to allow it first: the button leads to that step.
  const needs = canStart && snap?.authorization.physicalLive === "BLOCKED", h = homeLabels[locale];
  const watched = phase === "on" ? s?.selectedAdapter?.name : null;

  return <div className="ak-home" data-testid="monitor" data-phase={phase} data-needs={needs || undefined}>
    <div className="ak-hero">
    <h1 className="sr-only">{t.title}</h1>
    <section className="ak-state" aria-live="polite">
      <p className="ak-status" data-testid="monitor-status"><span className="ak-status-dot" aria-hidden />{needs ? h.needs : t.phase[phase]}</p>
      <p className="ak-note">{needs ? h.needsNote : t.note[phase]}</p>
      {watched && <p className="ak-fine" data-testid="monitor-connection">{fill(h.watched, { n: watched })}</p>}
      {phase === "lost" && readAt !== null && <p className="ak-fine" data-testid="monitor-last-read">{t.lastRead}: {new Date(readAt).toLocaleTimeString(locale)}</p>}
    </section>
    <p className="ak-timer" data-idle={!running || undefined} data-testid="monitor-timer">
      <span className="sr-only">{t.timer}: </span>{known && running && s ? clockTime(s.elapsedSeconds ?? 0) : known ? "00:00:00" : "--:--:--"}</p>
    <p className="ak-fine ak-limit">{running && s?.limitSeconds ? fill(t.limit, { n: Math.round(s.limitSeconds / 60) }) : "\u00a0"}</p>

    <div className="ak-stage">
      <FlowRing mode={RING[phase]} moving={moving} flow={running && snap && reading !== "stale" ? flowOf(snap.traffic.bps) : 0} />
      <button type="button" className="ak-power" data-testid="monitor-action" data-kind={canStop ? "stop" : "start"} disabled={!canStart && !canStop}
        aria-busy={phase === "starting" || phase === "stopping" || undefined} aria-haspopup={canStart ? "dialog" : undefined} onClick={act}>
        <span className="ak-disc" aria-hidden><Icon name="power" size={46} /></span>
        <span className="ak-action">{action ?? <span className="sr-only">{t.phase[phase]}</span>}</span>
      </button>
      <p className="ak-fine ak-scope">{phase === "lost" ? t.lostNote : !known ? "\u00a0" : !isAdmin ? t.analyst : canStart ? t.startNote : canStop && running ? t.stopNote : "\u00a0"}</p>
    </div>

    <div className="ak-stop-note"><StopNotice stop={stop} known={snap !== null} locale={locale} testId="monitor-stop-note" /></div>
    {reading !== "ok" && <p className="ak-attention" data-testid="monitor-reading" data-state={reading} data-tone={reading === "stale" || reading === "loss" ? "warning" : undefined}>
      {(reading === "stale" || reading === "loss") && <Icon name="alert" size={18} />}<span>{t.reading[reading]}</span>
      {(reading === "stale" || reading === "loss" || reading === "partial") && <Link className="cc-link" href="/live/traffic#quality">{t.readingLink}</Link>}</p>}

    {snap && <Attention snap={snap} t={t} locale={locale} running={running}>{running && <Readings snap={snap} t={t} locale={locale} stale={reading === "stale"} />}</Attention>}
    </div>
    {snap && known && <HomePanels snap={snap} locale={locale} running={running} stale={reading === "stale"} admin={isAdmin} />}

    {open && <Dialog title={t.dialog} size="wide" testId="start-dialog" closeLabel={t.dialogClose} closeOnBackdrop={false} onClose={() => {
      setSetup(false);
      if (window.location.hash === "#capture") window.history.replaceState(window.history.state, "", window.location.pathname + window.location.search);
    }}><SessionControls snap={snap} t={live} locale={locale} onChanged={refreshLive} /></Dialog>}
  </div>;
}

function Readings({ snap, t, locale, stale }: { snap: LiveSnapshot; t: L; locale: Locale; stale: boolean }) {
  const ways = stale ? null : wayRates(snap), full = connectionsCapped(snap);
  const rate = (label: string, bytes: number | null, tone: "in" | "out" | undefined, testId: string) => {
    const p = bytes === null ? null : byteParts(bytes, locale);
    return <div data-tone={tone}><dt>{tone && <span aria-hidden>{tone === "in" ? "↓" : "↑"}</span>}{label}</dt>
      <dd data-testid={testId}>{p ? <><b>{p.value}</b> {p.unit}/{t.perSecond}</> : t.unknown}</dd></div>;
  };
  return <section className="ak-strip" aria-label={t.details} data-testid="monitor-readings">
    <dl title={t.mean}>
      <div><dt>{t.connections}</dt><dd data-testid="monitor-connections"><b>{stale ? "—" : atLeast(snap.connections.active, full, locale)}</b></dd></div>
      {ways ? <>{rate(t.inbound, ways.inbound, "in", "monitor-in")}{rate(t.outbound, ways.outbound, "out", "monitor-out")}</>
        : rate(t.total, stale ? null : snap.traffic.bps, undefined, "monitor-total")}
    </dl>
    <Link href="/live/traffic" className="ak-go" data-testid="monitor-details">{t.details}<Icon name="chevron" size={18} /></Link>
  </section>;
}

/** One calm line about open alerts, before the figures; without an alert it stands after them. The text comes from the newest one. */
function Attention({ snap, t, locale, running, children }: { snap: LiveSnapshot; t: L; locale: Locale; running: boolean; children: ReactNode }) {
  const { request } = useSession();
  const ids = useIdsStatus(request);
  const counts = ids.data?.counts;
  if (!counts || ids.failed) return <>{children}{ids.failed && <p className="ak-fine" data-testid="monitor-alarm-unknown">{t.alarmUnknown}</p>}</>;
  const n = counts.live.open + counts.lab_live.open;
  if (!n) return <>{children}{running && <p className="ak-fine" data-testid="monitor-no-alarm">{t.noAlarm}</p>}</>;
  const newest = snap.events.items[0];
  return <><Link href="/threats" className="ak-alert" data-testid="monitor-alarm">
    <Icon name="alert" size={20} /><span><strong>{n === 1 ? t.alarmOne : fill(t.alarmMany, { n })}</strong>
      {newest && <span>{plainAlert(newest.attackType, locale).happened}</span>}</span><span className="ak-go">{t.alarmOpen}<Icon name="chevron" size={18} /></span></Link>{children}</>;
}
