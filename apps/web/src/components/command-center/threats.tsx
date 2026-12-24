"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, type RefObject } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Icon } from "@/components/shell/icons";
import type { CommandLabels } from "@/i18n/command-center";
import { endpointName, SEVERITY_ORDER } from "@/lib/command-center";
import { getSignal, pick, SIGNAL_ORIGINS, titleOf, type Severity, type SignalItem, type SignalOrigin } from "@/lib/detections";
import { Resource } from "./panels";
import { useApi } from "./use-api";

type L = CommandLabels["cc"];

export interface ThreatFilters { severity: Severity | ""; origin: SignalOrigin | "" }

export function ThreatFiltersBar({ value, onChange, t }: { value: ThreatFilters; onChange: (f: ThreatFilters) => void; t: L }) {
  return <div className="cc-filters" role="group" aria-label={`${t.threats.title}: ${t.threats.severity}, ${t.threats.origin}`}>
    <label>{t.threats.severity}
      <select value={value.severity} data-testid="threat-severity" onChange={e => onChange({ ...value, severity: e.target.value as ThreatFilters["severity"] })}>
        <option value="">{t.threats.all}</option>
        {SEVERITY_ORDER.map(s => <option key={s} value={s}>{t.severities[s]}</option>)}
      </select>
    </label>
    <label>{t.threats.origin}
      <select value={value.origin} data-testid="threat-origin" onChange={e => onChange({ ...value, origin: e.target.value as ThreatFilters["origin"] })}>
        <option value="">{t.threats.all}</option>
        {SIGNAL_ORIGINS.map(o => <option key={o} value={o}>{t.origins[o]}</option>)}
      </select>
    </label>
  </div>;
}

export function ThreatList({ items, reviewed, t, locale, selected, onSelect, empty }: {
  /** The record that the review panel next to the list explains. */
  reviewed?: string | undefined;
  items: SignalItem[]; t: L; locale: string; selected: string | null; onSelect: (id: string, opener: HTMLElement) => void; empty: string;
}) {
  if (!items.length) return <p className="cc-empty" data-testid="threats-empty">{empty}</p>;
  return <ul className="cc-threats" data-testid="cc-threats">{items.map(s => <li key={s.id} data-reviewed={s.id === reviewed || undefined}>
    <button type="button" className="cc-threat" aria-expanded={selected === s.id} aria-haspopup="dialog"
      data-testid="threat-row" onClick={e => onSelect(s.id, e.currentTarget)}>
      <span className="cc-pill" data-severity={s.severity}>{t.severities[s.severity]}</span>
      <span className="cc-threat-main">
        <span className="cc-threat-title">{titleOf(s, locale)}</span>
        <span className="cc-threat-meta">{t.threats.source}: {endpointName(s.src_ip, locale)}{s.dst_ip ? ` → ${endpointName(s.dst_ip, locale)}${s.dst_port !== null ? `:${s.dst_port}` : ""}` : ""}
          {(s.is_synthetic || s.origin !== "derived") && <span className="cc-origin" data-origin={s.origin}>{s.is_synthetic ? t.threats.synthetic : t.origins[s.origin]}</span>}</span>
      </span>
      <time className="cc-threat-time" dateTime={s.detected_at} title={new Date(s.detected_at).toLocaleString(locale)}>
        {new Date(s.detected_at).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" })}</time>
    </button>
  </li>)}</ul>;
}

/** Signal detail as a modal side drawer: focus moves in, Tab stays inside, Escape closes and focus returns. */
export function SignalDrawer({ id, t, locale, onClose, opener }: { id: string; t: L; locale: string; onClose: () => void; opener: RefObject<HTMLElement | null> }) {
  const { request } = useSession();
  const panel = useRef<HTMLDivElement>(null);
  const closeBtn = useRef<HTMLButtonElement>(null);
  const load = useCallback((signal: AbortSignal) => getSignal(request, id, signal), [request, id]);
  const state = useApi(load, 0);

  useEffect(() => {
    const restore = opener.current;
    closeBtn.current?.focus();
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); onClose(); }
      if (e.key === "Tab") {
        const nodes = Array.from(panel.current?.querySelectorAll<HTMLElement>("a[href],button:not([disabled])") ?? []);
        const first = nodes[0], last = nodes.at(-1);
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last?.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first?.focus(); }
      }
    };
    document.addEventListener("keydown", key);
    return () => {
      document.body.style.overflow = previous;
      document.removeEventListener("keydown", key);
      if (restore?.isConnected) restore.focus({ preventScroll: true });
    };
  }, [onClose, opener]);

  const title = state.status === "ready" ? titleOf(state.data, locale) : t.drawer.title;
  const when = (iso: string) => new Date(iso).toLocaleString(locale);
  return <>
    <div className="cc-drawer-backdrop" aria-hidden onClick={onClose} />
    <div ref={panel} className="cc-drawer" role="dialog" aria-modal="true" aria-labelledby="cc-drawer-title" data-testid="signal-drawer">
      <div className="cc-drawer-head">
        <h2 id="cc-drawer-title">{title}</h2>
        <button ref={closeBtn} type="button" className="cc-icon-button" aria-label={t.drawer.close} onClick={onClose}><Icon name="close" /></button>
      </div>
      <div className="cc-drawer-body">
        <Resource state={state} t={t} onRetry={onClose} skeleton="h-48">{s => <>
          <div className="flex flex-wrap gap-2">
            <span className="cc-pill" data-severity={s.severity}>{t.severities[s.severity]}</span>
            <span className="cc-pill" data-origin={s.origin}>{s.is_synthetic ? t.threats.synthetic : t.origins[s.origin]}</span>
            <span className="cc-pill">{t.threats.confidence} {(s.confidence * 100).toFixed(0)}%</span>
          </div>
          <section>
            <h3>{t.drawer.reason}</h3>
            <p className="text-sm leading-relaxed text-fg">{pick(s.context.explanation, locale)}</p>
            <div className="mt-3">{s.context.conditions.map((c, i) =>
              <p key={i} className="cc-cond" data-met={c.met}>{c.metric} {c.operator} {String(c.threshold)} · {String(c.observed)} ({c.met ? t.drawer.met : t.drawer.notMet})</p>)}</div>
          </section>
          <section>
            <dl className="cc-rows">
              <div className="cc-row"><dt>{t.drawer.detector}</dt><dd>{s.detector} {s.detector_version}</dd></div>
              <div className="cc-row"><dt>{t.drawer.rule}</dt><dd>{s.rule}</dd></div>
              <div className="cc-row"><dt>{t.drawer.endpoints}</dt><dd>{endpointName(s.src_ip, locale)}{s.dst_ip ? ` → ${endpointName(s.dst_ip, locale)}${s.dst_port !== null ? `:${s.dst_port}` : ""}` : ""}</dd></div>
              <div className="cc-row"><dt>{t.drawer.window}</dt><dd>{when(s.window_start)} – {when(s.window_end)}</dd></div>
              <div className="cc-row"><dt>{t.drawer.evidence}</dt><dd>{s.evidence_count.toLocaleString(locale)}</dd></div>
              <div className="cc-row"><dt>{t.drawer.review}</dt><dd>{s.review_status}</dd></div>
            </dl>
          </section>
          {s.context.mitre.length > 0 && <section>
            <h3>{t.drawer.mitre}</h3>
            <ul className="grid gap-2 text-sm">{s.context.mitre.map(m => <li key={m.technique}><span className="font-mono text-primary">{m.technique}</span> — <span className="text-muted">{pick(m.rationale, locale)}</span></li>)}</ul>
          </section>}
        </>}</Resource>
      </div>
      <div className="cc-drawer-foot">
        <Link className="cc-button" href={`/detections?signal=${encodeURIComponent(id)}`}>{t.drawer.openFull}<Icon name="external" size={14} /></Link>
      </div>
    </div>
  </>;
}
