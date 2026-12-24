"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { Icon, type AnyIcon } from "@/components/shell/icons";
import { fill, type CommandLabels } from "@/i18n/command-center";
import { buildTree, ENDPOINT_KINDS, endpointParts, linkLevel, LOCAL_ROLE, type EndpointKind, type TreeNode } from "@/lib/command-center";
import { atLeast, type Pair } from "@/lib/live-network";

/** Width of an element; 0 until measured (and in environments without ResizeObserver). */
function useWidth<T extends HTMLElement>(): [React.RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([entry]) => setWidth(entry?.contentRect.width ?? 0));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width];
}

// An icon stands for the address class the sensor reported. No icon suggests a computer, phone or server except the
// monitored computer itself, whose address the capture knows.
const ICON: Record<EndpointKind, AnyIcon> =
  { self: "monitor", private: "node", link_local: "link", loopback: "loop", internet: "globe", multicast: "broadcast", unknown: "unknown" };
const ROW = 44, HEAD = 28, FIRST = 6, FIRST_NARROW = 3, WIDE = 640;

/**
 * Who talks to the monitored computer. The hub is on the left (on top when narrow), the other endpoints are readable
 * rows grouped by address class. Line weight is the measured packet share; red is used only for the source of a live
 * alert. Every endpoint is a toggle that opens its details below.
 */
export function Topology({ pairs, devices, deviceCount, capped = false, alertSources, t, locale }: {
  pairs: Pair[]; devices: { tag: string; role: "local" | "peer"; addressClass?: string; packets: number }[]; deviceCount: number; capped?: boolean;
  alertSources: (string | null)[]; t: CommandLabels["cc"]; locale: string;
}) {
  const [box, width] = useWidth<HTMLDivElement>();
  const wide = width >= WIDE;
  const [selected, setSelected] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  const tree = useMemo(() => buildTree(pairs, devices, alertSources, 64), [pairs, devices, alertSources]);
  const T = t.topology;
  if (!tree) return <div ref={box} className="cc-empty-block"><p>{T.emptyPairs}</p></div>;

  // A phone shows the busiest three; an endpoint with an alert is never among the hidden ones.
  const first = width > 0 && !wide ? Math.max(FIRST_NARROW, tree.leaves.findLastIndex(l => l.alerts > 0) + 1) : FIRST;
  const own = LOCAL_ROLE[locale === "en" ? "en" : "tr"];
  const leaves = all ? tree.leaves : tree.leaves.slice(0, first);
  const total = tree.leaves.reduce((sum, l) => sum + l.packets, 0);
  const groups = ENDPOINT_KINDS.map(kind => ({ kind, items: leaves.filter(l => l.kind === kind) })).filter(g => g.items.length > 0);
  const centre = new Map<string, number>();
  let height = 0;
  for (const g of groups) { height += HEAD; for (const l of g.items) { centre.set(l.id, height + ROW / 2); height += ROW; } }
  const sel = [tree.hub, ...tree.leaves].find(x => x.id === selected) ?? null;
  const num = (v: number) => v.toLocaleString(locale);
  const share = (l: TreeNode) => total > 0 ? (l.packets / total).toLocaleString(locale, { style: "percent", maximumFractionDigits: 0 }) : "—";
  const name = (x: TreeNode) => { const p = endpointParts(x.id); return p.code ?? (p.role === "local" ? own : p.family ? `${T.peers} ${p.family}` : x.id); };
  const role = (x: TreeNode) => (x.role === "local" && x.kind !== "self" && endpointParts(x.id).code ? own : null);
  const kind = (x: TreeNode) => T.kinds[x.kind];
  const toggle = (id: string) => setSelected(s => (s === id ? null : id));
  const describe = (x: TreeNode) => `${name(x)}${role(x) ? `, ${role(x)}` : ""}, ${kind(x)}, ${num(x.packets)} ${T.packets}${x.alerts ? `, ${x.alerts} ${T.alerts}` : ""}`;
  const y = (id: string) => centre.get(id)!;
  const shown = 1 + leaves.length;

  return <div ref={box} className="topo" data-wide={wide || undefined}>
    <div className="topo-map">
      <button type="button" className="topo-hub" data-testid="topo-node" data-kind={tree.hub.kind} data-alert={tree.hub.alerts > 0 || undefined}
        aria-pressed={selected === tree.hub.id} aria-label={`${tree.hub.role === "local" ? T.kinds.self : T.hub}: ${describe(tree.hub)}`} onClick={() => toggle(tree.hub.id)}>
        <Icon name={ICON[tree.hub.kind]} size={26} />
        <span className="topo-hub-name">{tree.hub.role === "local" ? T.kinds.self : T.hub}</span>
        <span className="topo-code">{name(tree.hub)}</span>
        <span className="topo-hub-sub">{num(tree.hub.packets)} {T.packets}</span>
        {tree.hub.alerts > 0 && <span className="topo-alert">{tree.hub.alerts} {T.alerts}</span>}
      </button>
      <svg className="topo-links" style={{ height }} viewBox={`0 0 100 ${height}`} preserveAspectRatio="none" aria-hidden>
        {[...tree.edges].filter(e => centre.has(e.target)).sort((a, b) => Number(a.target === selected) - Number(b.target === selected)).map(e =>
          <path key={e.target} className="topo-link" data-level={linkLevel(e.packets, total)} data-suspicious={e.suspicious || undefined}
            data-selected={e.target === selected || undefined} vectorEffect="non-scaling-stroke"
            d={wide ? `M0,${height / 2} C45,${height / 2} 55,${y(e.target)} 100,${y(e.target)}` : `M40,0 V${y(e.target) - 10} Q40,${y(e.target)} 70,${y(e.target)} H100`} />)}
      </svg>
      <div className="topo-groups">{groups.map((g, i) => <section key={g.kind} aria-label={T.kinds[g.kind]}>
        <p className="topo-group" style={{ height: HEAD }}>{T.kinds[g.kind]}{i === 0 && <span>{T.share}</span>}</p>
        <ul>{g.items.map(l => <li key={l.id}><button type="button" className="topo-row" style={{ height: ROW }} data-testid="topo-node" data-kind={l.kind}
          data-alert={l.alerts > 0 || undefined} aria-pressed={selected === l.id} aria-label={describe(l)} onClick={() => toggle(l.id)}>
          <Icon name={ICON[l.kind]} size={18} /><span className="topo-code">{name(l)}{role(l) && <span className="topo-role">{role(l)}</span>}</span>
          {l.alerts > 0 && <span className="topo-alert">{l.alerts} {T.alerts}</span>}
          <span className="topo-num">{num(l.packets)}</span><span className="topo-share">{share(l)}</span></button></li>)}</ul></section>)}</div>
    </div>
    <div className="topo-foot">
      <p className="topo-detail" aria-live="polite" data-testid="topo-detail">{sel
        ? <><b>{name(sel)}</b>{role(sel) && ` · ${role(sel)}`} · {kind(sel)} · {num(sel.packets)} {T.packets} · {num(sel.connections)} {T.connections}
          {sel.id !== tree.hub.id && ` · ${fill(T.shareOf, { p: share(sel) })}`}{sel.alerts > 0 && <span className="topo-alert"> {sel.alerts} {T.alerts}</span>}</>
        : T.selectHint}</p>
      <p className="topo-count">{fill(T.shown, { a: num(shown), t: atLeast(Math.max(deviceCount, shown), capped, locale) })}
        {tree.leaves.length > first && <button type="button" className="cc-link" aria-expanded={all} onClick={() => setAll(v => !v)}>
          {all ? T.less : fill(T.more, { n: tree.leaves.length - first })}</button>}</p>
    </div>
  </div>;
}
