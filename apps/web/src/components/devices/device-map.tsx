import { useCallback, useEffect, useId, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";

import { Icon } from "@/components/shell/icons";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { useMotion } from "@/lib/motion";
import { bytes, KIND_ICON, type D, type Growth, type L, type Look } from "./device-look";
import { at, ENDPOINTS_MAX, FORM, fitted, groupsOf, layoutOf, moved, ZOOM, zoomed, type Shape, type Box, type Frame, type Group, type GroupBy, type GroupId, type Spot } from "./map-layout";

/** Up to this many devices are drawn one by one from the start; a larger network opens with its groups. */
export const OPEN_MAX = { wide: 22, narrow: 7 } as const;
const STEP = 1.4, DRAG = 6, NAMES_FROM = .58;

/** Turns of the light per second follow the measured growth between two readings: more bytes, a quicker light. */
export const pace = (grown: number) => Math.max(1.1, Math.min(4.6, 5.4 - Math.log10(Math.max(1, grown)) * .62));

type Mark = { id: string; x: number; y: number; line: boolean; grown: Growth | null } & ({ kind: "device" | "endpoint"; look: Look } | { kind: "group"; group: Group } | { kind: "internet" });
const sum = (all: (Growth | undefined)[]): Growth | null => {
  const some = all.filter(g => g !== undefined);
  return some.length ? { toUs: some.every(g => g.toUs !== null) ? some.reduce((n, g) => n + g.toUs!, 0) : null, all: some.reduce((n, g) => n + g.all, 0) } : null;
};

/** Watches the window that the map has on the screen, and whether anybody can see it. */
function useWindow(shape: Shape) {
  const ref = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState(shape === "wide" ? { w: 1200, h: 600 } : { w: 360, h: 460 });
  const [seen, setSeen] = useState(true);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const read = () => { const w = el.clientWidth, h = el.clientHeight; if (w && h) setSize(s => (s.w === w && s.h === h ? s : { w, h })); };
    read();
    const box = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(read);
    box?.observe(el);
    let inView = true;
    const tell = () => setSeen(inView && !document.hidden);
    const view = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver(([e]) => { inView = !!e?.isIntersecting; tell(); });
    view?.observe(el);
    document.addEventListener("visibilitychange", tell);
    return () => { box?.disconnect(); view?.disconnect(); document.removeEventListener("visibilitychange", tell); };
  }, []);
  return { ref, size, seen };
}

/**
 * What this computer sees, around this computer: the gateway and the internet above, devices in groups around it. A line
 * is drawn only where traffic with this computer was measured, and light runs along it only while that traffic grows.
 * How the devices are connected to each other is not known and is not drawn. The list is the plain alternative.
 */
export function DeviceMap({ items, internet, more, matches, live, by, t, d, locale, chosen, onChoose, shape, tools, children }: {
  items: Look[]; /** Internet addresses that this computer talks to: not devices. */ internet: Look[]; /** How many addresses there are in all. */ more: number;
  /** What the search found, or null while nothing is searched. */ matches: ReadonlySet<string> | null;
  live: ReadonlyMap<string, Growth>; by: GroupBy; t: L; d: D; locale: Locale; chosen: string | null; onChoose: (id: string) => void; shape: Shape; /** Beside the groups, above the drawing. */ tools?: ReactNode;
  /** Details of the chosen mark. They cover the right side on a wide window. */ children?: ReactNode;
}) {
  const m = d.map, moving = useMotion();
  const { ref: stage, size, seen } = useWindow(shape);
  const [hand, setHand] = useState<Frame | null>(null);
  const [toggled, setToggled] = useState<ReadonlySet<GroupId>>(new Set());
  const [net, setNet] = useState(false);
  const [stop, setStop] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [full, setFull] = useState(false);
  const hint = useId(), list = useRef<HTMLUListElement>(null);
  const fingers = useRef(new Map<number, Spot>()), dragged = useRef(false), began = useRef<Spot>({ x: 0, y: 0 });

  const { gates, groups } = useMemo(() => groupsOf(items, by), [items, by]);
  const few = items.length <= OPEN_MAX[shape] || groups.length < 2;
  const open = useMemo(() => new Set(groups.filter(g => few !== toggled.has(g.id) || g.of.length === 1 || g.of.some(l => l.row.id === chosen || (matches && matches.size < items.length && matches.has(l.row.id)))).map(g => g.id)), [groups, few, toggled, chosen, matches, items.length]);
  const top = useMemo(() => (net ? [...internet].sort((a, b) => (b.row.traffic?.bytes ?? 0) - (a.row.traffic?.bytes ?? 0) || a.row.id.localeCompare(b.row.id)).slice(0, ENDPOINTS_MAX) : []), [net, internet]);
  const { sx, sy } = FORM[shape];
  const { spots, sectors, rings } = useMemo(() => layoutOf(groups, open, gates, top.map(l => l.row.id), shape), [groups, open, gates, top, shape]);

  const marks: Mark[] = [];
  const device = (look: Look): Mark => ({ id: look.row.id, ...spots.get(look.row.id)!, kind: "device", look, line: look.row.traffic !== null, grown: live.get(look.row.id) ?? null });
  gates.forEach(l => marks.push(device(l)));
  if (more > 0) marks.push({ id: "internet", ...spots.get("internet")!, kind: "internet", line: internet.some(l => l.row.traffic), grown: net ? null : sum(internet.map(l => live.get(l.row.id))) });
  top.forEach(look => marks.push({ ...device(look), kind: "endpoint" } as Mark));
  groups.forEach(g => (open.has(g.id) ? g.of.forEach(l => marks.push(device(l)))
    : marks.push({ id: `group-${g.id}`, ...spots.get(`group-${g.id}`)!, kind: "group", group: g, line: g.of.some(l => l.row.traffic !== null), grown: sum(g.of.map(l => live.get(l.row.id))) })));

  // Until somebody moves the map it keeps everything in sight: all of it, or what the search found.
  const box: Box = { ...size, covered: children && shape === "wide" ? Math.min(400, size.w * .42) : 0 };
  const found = matches && matches.size > 0 && matches.size < items.length ? marks.filter(x => matches.has(x.id)) : [];
  const home = fitted([{ x: 0, y: 0 }, ...(found.length ? found : marks)], box);
  const key0 = `${[...(matches ?? [])].join()}|${by}|${items.length}`;
  const [last, setLast] = useState(key0);
  if (last !== key0) { setLast(key0); setHand(null); }
  const frame = hand ?? home, reach = Math.max(...marks.map(x => Math.hypot(x.x, x.y)), 200);
  const names = frame.k >= NAMES_FROM;
  const tabStop = marks.find(n => n.id === stop)?.id ?? marks.find(n => n.id === chosen)?.id ?? marks[0]?.id;

  const zoom = (by: number, px = (size.w - box.covered) / 2, py = size.h / 2) => setHand(zoomed(frame, by, px, py));
  const point = (e: { clientX: number; clientY: number }): Spot => { const r = stage.current!.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  const turnGroup = (id: GroupId) => { setToggled(s => { const next = new Set(s); if (!next.delete(id)) next.add(id); return next; }); setHand(null); };
  const chose = (n: Mark & { look: Look }) => {
    onChoose(n.id);
    // A map that was moved by hand stays where it is, unless the details would cover what was just chosen.
    if (hand && shape === "wide") { const x = frame.x + n.x * frame.k, free = size.w - Math.min(400, size.w * .42) - 90; if (x > free) setHand({ ...frame, x: frame.x - (x - free) }); }
  };

  const wheel = useRef<(e: WheelEvent) => void>(() => {});
  useEffect(() => {
    // The wheel scrolls the page; only with Ctrl, two fingers on a touchpad, or on the full screen does it zoom.
    wheel.current = e => { if (!e.ctrlKey && !full) return; e.preventDefault(); const p = point(e); setHand(zoomed(frame, Math.exp(-e.deltaY / (e.ctrlKey ? 240 : 620)), p.x, p.y)); };
  });
  useEffect(() => {
    const el = stage.current, on = (e: WheelEvent) => wheel.current(e);
    el?.addEventListener("wheel", on, { passive: false });
    return () => el?.removeEventListener("wheel", on);
  }, [stage]);

  const screen = useCallback((on: boolean) => {
    setFull(on);
    // The whole page goes to the full screen, so that dialogs stay in sight. Without the browser's help the map fills the window.
    const page = document.documentElement;
    if (on) void page.requestFullscreen?.().catch(() => {}); else if (document.fullscreenElement) void document.exitFullscreen?.().catch(() => {});
  }, []);
  useEffect(() => {
    if (!full) return;
    const left = () => { if (!document.fullscreenElement) setFull(false); };
    const esc = (e: globalThis.KeyboardEvent) => { if (e.key === "Escape" && !document.querySelector("[role=dialog]")) screen(false); };
    document.addEventListener("fullscreenchange", left);
    window.addEventListener("keydown", esc);
    document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("fullscreenchange", left); window.removeEventListener("keydown", esc); document.body.style.overflow = ""; };
  }, [full, screen]);

  function down(e: PointerEvent) {
    if (e.button !== 0) return;
    fingers.current.set(e.pointerId, point(e));
    if (fingers.current.size === 1) { dragged.current = false; began.current = { x: e.clientX, y: e.clientY }; }
  }
  function move(e: PointerEvent) {
    const was = fingers.current.get(e.pointerId);
    if (!was) return;
    const now = point(e), other = [...fingers.current].find(([id]) => id !== e.pointerId)?.[1];
    if (!dragged.current && !other && Math.hypot(e.clientX - began.current.x, e.clientY - began.current.y) < DRAG) return;
    if (!dragged.current) { dragged.current = true; setDragging(true); }
    if (stage.current?.hasPointerCapture?.(e.pointerId) === false) stage.current.setPointerCapture(e.pointerId);
    fingers.current.set(e.pointerId, now);
    if (!other) return setHand(f => moved(f ?? frame, now.x - was.x, now.y - was.y, box, reach));
    const before = Math.hypot(was.x - other.x, was.y - other.y), after = Math.hypot(now.x - other.x, now.y - other.y);
    if (before > 4) setHand(f => zoomed(f ?? frame, after / before, (now.x + other.x) / 2, (now.y + other.y) / 2));
  }
  function up(e: PointerEvent) { fingers.current.delete(e.pointerId); if (!fingers.current.size) setDragging(false); }

  function key(e: KeyboardEvent) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "+" || e.key === "=") zoom(STEP);
    else if (e.key === "-") zoom(1 / STEP);
    else if (e.key === "0") setHand(null);
    else {
      const i = marks.findIndex(n => n.id === tabStop), end = marks.length - 1;
      const next = { ArrowRight: i === end ? 0 : i + 1, ArrowDown: i === end ? 0 : i + 1, ArrowLeft: i ? i - 1 : end, ArrowUp: i ? i - 1 : end, Home: 0, End: end }[e.key];
      if (next === undefined || !marks[next]) return;
      setStop(marks[next].id);
      list.current?.querySelectorAll<HTMLButtonElement>("button")[next]?.focus({ preventScroll: true });
    }
    e.preventDefault();
  }
  /** A mark reached with the keyboard is brought into sight. One that is pressed must stay under the pointer. */
  const reveal = (n: Mark, el: Element) => {
    setStop(n.id);
    const x = frame.x + n.x * frame.k, y = frame.y + n.y * frame.k;
    if (el.matches(":focus-visible") && (x < 60 || y < 60 || x > size.w - box.covered - 60 || y > size.h - 60)) setHand({ k: frame.k, x: (size.w - box.covered) / 2 - n.x * frame.k, y: size.h / 2 - n.y * frame.k });
  };
  const nameOf = (l: Look) => (l.row.roles.includes("gateway") && !l.record?.name ? d.kind.router : l.name);
  const groupName = (id: GroupId) => (by === "kind" ? d.kind[id as keyof D["kind"]] : t.groups[id as keyof L["groups"]]);
  const dim = (n: Mark) => !!matches && !(n.kind === "group" ? n.group.of.some(l => matches.has(l.row.id)) : matches.has(n.id));
  const arc = (r: number, a: number, b: number) => { const p = (x: number) => { const s = at(r, x, shape); return `${s.x.toFixed(1)} ${s.y.toFixed(1)}`; }; return `M${p(a)}A${(r * sx).toFixed(1)} ${(r * sy).toFixed(1)} 0 ${b - a > Math.PI ? 1 : 0} 1 ${p(b)}`; };
  const parted = groups.length > 1;

  return <figure className="nm" data-testid="device-map" data-shape={shape} data-full={full || undefined} data-still={!moving || !seen || undefined} aria-label={m.label}>
    {(parted || tools) && <header className="nm-head">
      {parted ? <div className="nm-groups" role="group" aria-label={m.groups}>{groups.map(g => { const shown = open.has(g.id);
      return <button key={g.id} type="button" aria-pressed={shown} data-testid={`map-chip-${g.id}`} title={shown ? m.shut : m.open} onClick={() => turnGroup(g.id)}>{by === "kind" && <Icon name={KIND_ICON[g.id as keyof typeof KIND_ICON]} size={16} />}<span>{groupName(g.id)}</span><b>{g.of.length}</b></button>; })}</div> : <span />}
      {tools}</header>}
    <div className="nm-body">
    <div ref={stage} className="nm-stage" style={{ touchAction: hand || full ? "none" : "pan-y", "--label": `${FORM[shape].label}px` } as CSSProperties} data-dragging={dragging || undefined} data-names={names || undefined}
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
      onClickCapture={e => { if (dragged.current) { e.preventDefault(); e.stopPropagation(); dragged.current = false; } }}>
      <div className="nm-layer" data-testid="map-layer" data-zoom={(frame.k / home.k).toFixed(2)} style={{ transform: `translate(${frame.x.toFixed(1)}px, ${frame.y.toFixed(1)}px) scale(${frame.k.toFixed(4)})` } as CSSProperties}>
        <svg aria-hidden className="nm-ground">
          {rings.map(r => <ellipse key={r} rx={r * sx} ry={r * sy} />)}
          {parted && sectors.filter(s => open.has(s.id)).map(s => <path key={s.id} className="nm-sector" d={arc(s.r + 62, s.from + .06, s.to - .06)} />)}
          {marks.filter(n => n.line).map(n => {
            const line = `M0 0L${n.x.toFixed(1)} ${n.y.toFixed(1)}`, move = { d: `path("${line}")` } as CSSProperties;
            const toUs = n.grown?.toUs ?? null, away = n.grown && toUs !== null ? n.grown.all - toUs : null;
            return <g key={n.id} data-testid="map-line" data-live={n.grown ? true : undefined} data-chosen={n.id === chosen || undefined} data-dim={dim(n) || undefined}>
              <path className="nm-line" d={line} style={move} />
              {n.grown && toUs === null && <path className="nm-glow" d={line} />}
              {!!toUs && <path className="nm-light" pathLength={100} d={line} style={{ ...move, animationDuration: `${pace(toUs)}s` }} data-way="in" />}
              {!!away && <path className="nm-light" pathLength={100} d={line} style={{ ...move, animationDuration: `${pace(away)}s` }} data-way="out" />}
            </g>;
          })}
        </svg>
        <span className="nm-self"><span aria-hidden><Icon name="monitor" size={28} /></span><strong>{t.self}</strong></span>
        <p id={hint} className="sr-only">{m.keys}</p>
        <ul ref={list} onKeyDown={key} aria-label={m.label} aria-describedby={hint}>{marks.map(n => {
          const common = { type: "button" as const, className: "nm-mark", tabIndex: n.id === tabStop ? 0 : -1, onFocus: (e: { currentTarget: Element }) => reveal(n, e.currentTarget), "data-dim": dim(n) || undefined };
          return <li key={n.id} style={{ transform: `translate(${n.x.toFixed(1)}px, ${n.y.toFixed(1)}px)` }}>{
            n.kind === "group" ? <button {...common} data-kind="group" data-testid="map-group" data-group={n.group.id} aria-expanded={false} onClick={() => turnGroup(n.group.id)}>
              <span className="nm-icon" aria-hidden>{n.group.of.length}</span><span className="nm-name" aria-hidden>{groupName(n.group.id)}</span>
              <span className="sr-only">{fill(m.group, { name: groupName(n.group.id), n: n.group.of.length })}{n.line && `, ${fill(m.groupTraffic, { n: n.group.of.filter(l => l.row.traffic !== null).length })}`}</span></button>
            : n.kind === "internet" ? <button {...common} data-kind="internet" data-testid="map-internet" aria-expanded={net} onClick={() => { setNet(!net); setHand(null); }}>
              <span className="nm-icon" aria-hidden><Icon name="globe" size={27} /></span><span className="nm-name">{m.internet}<small>{fill(m.addresses, { n: more.toLocaleString(locale) })}</small></span></button>
            : <button {...common} data-kind={n.kind} data-testid={n.kind === "endpoint" ? "map-endpoint" : "map-device"} data-state={n.look.row.state} data-fresh={(n.kind === "device" && n.look.fresh) || undefined} aria-pressed={n.id === chosen} title={n.look.name} onClick={() => chose(n)}>
              <span className="nm-icon" aria-hidden><Icon name={n.kind === "endpoint" ? "globe" : KIND_ICON[n.look.kind]} size={n.kind === "endpoint" ? 17 : 22} />{n.kind === "device" && <span className="ak-device-mark" data-state={n.look.row.state} />}</span>
              <span className="nm-name">{nameOf(n.look)}{n.kind === "endpoint" && n.look.row.traffic && <small aria-hidden>{bytes(n.look.row.traffic.bytes, locale)}</small>}</span>{n.kind === "device" && n.look.fresh && <span className="ak-tag">{d.fresh.tag}</span>}
              <span className="sr-only">, {t.states[n.look.row.state]}, {n.line ? t.legendSolid : t.legendNone}</span></button>}</li>;
        })}</ul>
      </div>
      {!names && <p className="nm-hint">{m.closer}</p>}
    </div>
    <div className="nm-tools" role="group" aria-label={m.tools}>
      <button type="button" aria-label={m.zoomIn} title={m.zoomIn} disabled={frame.k >= ZOOM.max} data-testid="map-zoom-in" onClick={() => zoom(STEP)}><Icon name="plus" /></button>
      <button type="button" aria-label={m.zoomOut} title={m.zoomOut} disabled={frame.k <= ZOOM.min} data-testid="map-zoom-out" onClick={() => zoom(1 / STEP)}><Icon name="minus" /></button>
      <button type="button" aria-label={m.centre} title={m.centre} disabled={!hand && !toggled.size && !net} data-testid="map-centre" onClick={() => { setHand(null); setToggled(new Set()); setNet(false); }}><Icon name="centre" /></button>
      <button type="button" aria-label={full ? m.small : m.full} title={full ? m.small : m.full} aria-pressed={full} data-testid="map-full" onClick={() => screen(!full)}><Icon name={full ? "shrink" : "expand"} /></button>
    </div>
    {children && shape === "wide" && <aside className="nm-panel" data-testid="map-panel">{children}</aside>}
    </div>
    <figcaption><span><i aria-hidden />{t.legendSolid}</span><span><i data-way="in" aria-hidden />{m.lightIn}</span><span><i data-way="out" aria-hidden />{m.lightOut}</span><p data-testid="map-topology">{t.legendNote}</p></figcaption>
  </figure>;
}
