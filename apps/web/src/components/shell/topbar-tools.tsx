"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { fill, type CommandLabels } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { deviceLabels } from "@/i18n/device-inventory";
import { resolveSource, TIME_RANGES, type DataSource, type TimeRange } from "@/lib/command-center";
import type { DeviceRecord } from "@/lib/device-memory";
import { EMPTY_FILTERS, getSummary, listSignals, titleOf, type SignalItem } from "@/lib/detections";
import { useOpenFeed, type Feed } from "@/lib/live-feed";
import { feedUrl, parseFeed } from "@/lib/live-network";
import { searchModules } from "@/lib/navigation";
import { listSensors } from "@/lib/sensors";
import { Icon } from "./icons";

/** Closes a popover on Escape (returning focus to its trigger) and on a pointer press outside it. */
function useDismiss(open: boolean, close: () => void, root: React.RefObject<HTMLElement | null>, trigger: React.RefObject<HTMLElement | null>) {
  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { e.preventDefault(); close(); trigger.current?.focus(); } };
    const press = (e: PointerEvent) => { if (!root.current?.contains(e.target as Node)) close(); };
    document.addEventListener("keydown", key);
    document.addEventListener("pointerdown", press);
    return () => { document.removeEventListener("keydown", key); document.removeEventListener("pointerdown", press); };
  }, [open, close, root, trigger]);
}

/** Module search (combobox + listbox). Ctrl/⌘+K focuses it from anywhere in the app. */
export function ModuleSearch({ items, labels, onShortcut }: { items: { href: string; label: string }[]; labels: CommandLabels["search"];
  /** Makes the field visible; it is focused in the next frame. */ onShortcut?: () => void }) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const root = useRef<HTMLDivElement>(null);
  const listId = useId();
  const results = useMemo(() => searchModules(items, query).slice(0, 8), [items, query]);
  const close = useCallback(() => setOpen(false), []);
  useDismiss(open, close, root, input);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); onShortcut?.(); requestAnimationFrame(() => { input.current?.focus(); setOpen(true); }); }
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [onShortcut]);

  const go = (href: string) => { setOpen(false); setQuery(""); router.push(href); };
  const optionId = (i: number) => `${listId}-${i}`;
  return <div className="cc-search" ref={root}>
    <Icon name="search" size={16} className="cc-search-icon" />
    <input ref={input} type="search" role="combobox" aria-label={labels.label} placeholder={labels.placeholder}
      aria-expanded={open} aria-controls={listId} aria-autocomplete="list" data-testid="module-search"
      aria-activedescendant={open && results[active] ? optionId(active) : undefined}
      value={query} onFocus={() => setOpen(true)}
      onChange={e => { setQuery(e.target.value); setActive(0); setOpen(true); }}
      onKeyDown={e => {
        if (e.key === "ArrowDown") { e.preventDefault(); setOpen(true); setActive(i => Math.min(i + 1, results.length - 1)); }
        else if (e.key === "ArrowUp") { e.preventDefault(); setActive(i => Math.max(i - 1, 0)); }
        else if (e.key === "Enter" && open && results[active]) { e.preventDefault(); go(results[active].href); }
      }} />
    <kbd className="cc-kbd" aria-hidden>{labels.shortcut}</kbd>
    {open && <div className="cc-popover cc-search-results">
      <ul id={listId} role="listbox" aria-label={labels.label}>
        {results.map((r, i) => <li key={r.href} id={optionId(i)} role="option" aria-selected={i === active}
          onPointerDown={e => { e.preventDefault(); go(r.href); }} onPointerEnter={() => setActive(i)}>{r.label}</li>)}
      </ul>
      {results.length === 0 && <p className="cc-popover-empty" role="status">{labels.empty}</p>}
      <p className="cc-popover-foot">{labels.hint}</p>
    </div>}
  </div>;
}

const feedSource = ({ snap, state }: Feed): DataSource =>
  snap ? resolveSource(snap, null) : state === "absent" ? "historical"
    : state === "unavailable" || state === "ended" || state === "restricted" ? "unknown" : "checking";

/**
 * Where the data comes from. Outside the Windows build there is no live API, so the source is historical without a
 * request. In the Windows build a page that shows live data already has it; elsewhere one snapshot read every 15 s
 * (well inside the live API's rate limit) decides it.
 */
export function useDataSource(windowsLive: boolean): DataSource {
  const { request } = useSession();
  const [source, setSource] = useState<DataSource>(windowsLive ? "checking" : "historical");
  const feed = useOpenFeed();
  const open = feed !== null;
  useEffect(() => {
    if (!windowsLive || open) return;
    const ctrl = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async () => {
      if (!document.hidden) {
        const r = await request(feedUrl("snapshot"), { parse: parseFeed, signal: ctrl.signal });
        if (ctrl.signal.aborted) return;
        setSource(r.ok ? resolveSource(r.data, null) : resolveSource(null, r.failure.kind === "api" && r.failure.status === 404 ? "absent" : "error"));
      }
      timer = setTimeout(() => void tick(), 15_000);
    };
    void tick();
    return () => { ctrl.abort(); clearTimeout(timer); };
  }, [request, windowsLive, open]);
  return windowsLive && feed ? feedSource(feed) : source;
}

export function DataSourceBadge({ source, labels, href }: { source: DataSource; labels: CommandLabels["source"]; href?: string | undefined }) {
  const shared = { className: "cc-source", "data-testid": "data-source-badge", "data-source": source, title: labels.hint[source] };
  const text = <>
    <span className="cc-source-dot" aria-hidden />
    <span className="sr-only">{labels.label}: </span><span className="cc-source-text">{labels[source]}</span>
    <span className="sr-only"> — {labels.hint[source]}</span></>;
  return href ? <Link href={href} {...shared}>{text}</Link> : <span {...shared}>{text}</span>;
}

export function DemoBadge({ label, hint }: { label: string; hint: string }) {
  return <span className="cc-demo" data-testid="demo-badge" title={hint}>{label}<span className="sr-only"> — {hint}</span></span>;
}

/**
 * Two separate facts: whether this computer's Windows capture runs (`capture`, only in the Windows build) and how many
 * registered Suricata/Zeek sensors report activity. Unknown, not zero, when either cannot be read.
 */
export function SensorStatus({ labels, capture }: { labels: CommandLabels["sensorFoot"]; capture?: DataSource | undefined }) {
  const { request } = useSession();
  const [state, setState] = useState<{ active: number; total: number } | null>(null);
  useEffect(() => {
    const ctrl = new AbortController();
    void listSensors(request, ctrl.signal).then(r => {
      if (!ctrl.signal.aborted && r.ok) setState({ active: r.data.items.filter(s => s.status === "active").length, total: r.data.items.length });
    });
    return () => ctrl.abort();
  }, [request]);
  const known = capture === "unknown" ? null : state;
  const text = known === null ? labels.unknown : known.total === 0 ? labels.none : fill(labels.active, { a: known.active, t: known.total });
  return <>
    {capture && <p className="cc-sensor-status" data-testid="sidebar-capture-status" data-state={capture} title={labels.capture[capture]}>
      <span className="cc-source-dot" aria-hidden /><span className="cc-sensor-text">{labels.capture[capture]}</span></p>}
    <p className="cc-sensor-status" data-testid="sidebar-sensor-status" data-state={known === null ? "unknown" : known.active > 0 ? "active" : "idle"} title={text}>
      <span className="cc-source-dot" aria-hidden /><span className="cc-sensor-text">{text}</span></p>
  </>;
}

export function RangeSelect({ value, onChange, labels }: { value: TimeRange; onChange: (r: TimeRange) => void; labels: CommandLabels["range"] }) {
  return <label className="cc-range">
    <Icon name="clock" size={16} />
    <span className="sr-only">{labels.label}</span>
    <select value={value} data-testid="time-range" onChange={e => onChange(e.target.value as TimeRange)}>
      {TIME_RANGES.map(r => <option key={r} value={r}>{labels[r]}</option>)}
    </select>
  </label>;
}

/**
 * High-priority signals (critical, high) from the detections API; the badge counts them, the panel lists the newest.
 * `fresh`: devices that were not seen before, listed apart because a new device is not a signal. Each stays here until
 * the person has looked at it, and never comes back.
 */
export function NotificationBell({ labels, locale, fresh = [] }: { labels: CommandLabels["notifications"]; locale: Locale; fresh?: DeviceRecord[] }) {
  const { request } = useSession();
  const [count, setCount] = useState<number | null>(null);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<SignalItem[] | "error" | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const root = useRef<HTMLDivElement>(null);
  const panelId = useId();
  const close = useCallback(() => setOpen(false), []);
  const d = deviceLabels[locale].fresh, total = (count ?? 0) + fresh.length;
  useDismiss(open, close, root, button);

  useEffect(() => {
    const ctrl = new AbortController();
    void getSummary(request, ctrl.signal).then(r => {
      if (!ctrl.signal.aborted && r.ok) setCount(r.data.by_severity.critical + r.data.by_severity.high);
    });
    return () => ctrl.abort();
  }, [request]);

  useEffect(() => {
    if (!open) return;
    const ctrl = new AbortController();
    void Promise.all((["critical", "high"] as const).map(severity =>
      listSignals(request, { ...EMPTY_FILTERS, severity }, 0, ctrl.signal, 5))).then(results => {
      if (ctrl.signal.aborted) return;
      if (results.some(r => !r.ok)) { setItems("error"); return; }
      const all = results.flatMap(r => (r.ok ? r.data.items : []));
      setItems(all.sort((a, b) => Date.parse(b.detected_at) - Date.parse(a.detected_at)).slice(0, 6));
    });
    return () => ctrl.abort();
  }, [open, request]);

  return <div className="cc-notify" ref={root}>
    <button ref={button} type="button" className="cc-icon-button" aria-expanded={open} aria-controls={panelId}
      data-testid="notifications" aria-label={`${labels.label}${total ? ` (${total})` : ""}`} onClick={() => setOpen(v => !v)}>
      <Icon name="bell" />
      {total > 0 && <span className="cc-badge" aria-hidden>{total > 99 ? "99+" : total}</span>}
    </button>
    {open && <div id={panelId} className="cc-popover cc-notify-panel" role="region" aria-label={labels.title}>
      {fresh.length > 0 && <><p className="cc-popover-title">{d.bell}</p>
        <Link className="cc-popover-link" href="/devices" data-testid="bell-new-device" onClick={close}>{fresh.length === 1 ? d.title : fill(d.titleMany, { n: fresh.length })}</Link></>}
      <p className="cc-popover-title">{labels.title}</p>
      {items === null ? <div className="cc-skeleton h-16" role="status"><span className="sr-only">…</span></div>
        : items === "error" ? <p className="cc-popover-empty" role="alert">{labels.unavailable}</p>
        : items.length === 0 ? <p className="cc-popover-empty">{labels.empty}</p>
        : <ul className="cc-notify-list">{items.map(s => <li key={s.id}>
            <Link href={`/detections?signal=${encodeURIComponent(s.id)}`} onClick={close}>
              <span className="cc-sev" data-severity={s.severity} aria-hidden />
              <span className="min-w-0 truncate">{titleOf(s, locale)}</span>
              <time className="cc-mono-muted" dateTime={s.detected_at}>{new Date(s.detected_at).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" })}</time>
            </Link></li>)}</ul>}
      <Link className="cc-popover-link" href="/detections" onClick={close}>{labels.viewAll}</Link>
    </div>}
  </div>;
}
