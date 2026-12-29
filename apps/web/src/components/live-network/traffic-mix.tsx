"use client";

import type { Locale } from "@/i18n/config";
import { mixLabels } from "@/i18n/traffic-mix";
import { endpointName } from "@/lib/command-center";
import { endpointsCapped, type LiveSnapshot } from "@/lib/live-network";

const R = 42, ROUND = 2 * Math.PI * R, SHOWN = 4, TOP = 5;

/** What the traffic of this session is made of: protocols, near or far, and the addresses that took part most. Shares of packets
 * that were counted; what the server did not send is said, not drawn. */
export function TrafficMix({ snap, locale }: { snap: LiveSnapshot; locale: Locale }) {
  const t = mixLabels[locale], pct = (v: number) => (v > 0 && v < 0.01 ? t.under : `${t.percent[0]}${Math.round(v * 100)}${t.percent[1]}`), n = (v: number) => v.toLocaleString(locale);
  const head = snap.protocols.slice(0, SHOWN), rest = snap.protocols.slice(SHOWN).reduce((s, p) => s + p.share, 0);
  const parts = [...head.map(p => ({ name: p.protocol, share: p.share })), ...(rest > 0 ? [{ name: t.other, share: rest }] : [])];
  const starts = parts.map((_, i) => parts.slice(0, i).reduce((s, p) => s + p.share, 0));
  const others = snap.devices.items?.filter(d => d.role === "peer") ?? null;
  const total = others?.reduce((s, d) => s + d.packets, 0) ?? 0;
  const sum = (classes: string[]) => (others ?? []).filter(d => classes.includes(d.addressClass)).reduce((s, d) => s + d.packets, 0);
  const near = sum(["private", "link_local"]), far = sum(["public"]), places = [["near", near], ["far", far], ["rest", total - near - far]] as const;
  const top = [...(others ?? [])].sort((a, b) => b.packets - a.packets).slice(0, TOP), most = top[0]?.packets ?? 1;
  if (!parts.length) return null;
  return <div className="tm" data-testid="traffic-mix">
    <section className="sf tm-panel" data-testid="mix-protocols"><h3>{t.protocols}</h3>
      <div className="tm-round"><svg viewBox="0 0 100 100" role="img" aria-label={parts.map(p => `${p.name} ${pct(p.share)}`).join(", ")}>
        <circle className="tm-track" cx="50" cy="50" r={R} />
        {parts.map((p, i) => <circle key={p.name} className="tm-part" data-n={p.name === t.other ? "rest" : i} cx="50" cy="50" r={R} strokeDasharray={`${Math.max(0.5, p.share * ROUND - (parts.length > 1 ? 1.4 : 0))} ${ROUND}`} strokeDashoffset={-starts[i]! * ROUND} />)}
        <text x="50" y="49">{pct(parts[0]!.share)}</text><text className="tm-small" x="50" y="62">{parts[0]!.name}</text></svg>
        <ul>{parts.map((p, i) => <li key={p.name}><i data-n={p.name === t.other ? "rest" : i} aria-hidden />{p.name}<b>{pct(p.share)}</b></li>)}</ul></div></section>
    <section className="sf tm-panel" data-testid="mix-places"><h3>{t.places}</h3>
      {!others || total === 0 ? <p className="hp-quiet">{others ? t.nothing : t.admin}</p>
        : <><div className="tm-split" role="img" aria-label={places.map(([k, v]) => `${t.place[k]} ${pct(v / total)}`).join(", ")}>{places.map(([k, v]) => v > 0 && <i key={k} data-place={k} style={{ flexGrow: v }} />)}</div>
          <dl>{places.map(([k, v]) => (k !== "rest" || v > 0) && <div key={k}><dt><i data-place={k} aria-hidden />{t.place[k]}</dt><dd>{pct(v / total)}<small>{n(v)} {t.packets}</small></dd></div>)}</dl></>}</section>
    <section className="sf tm-panel" data-testid="mix-top"><h3>{t.top}</h3>
      {!top.length ? <p className="hp-quiet">{others ? t.nothing : t.admin}</p>
        : <ol className="tm-top">{top.map(d => <li key={d.tag}><span className="mono">{endpointName(d.tag, locale)}</span><b>{n(d.packets)}</b><i aria-hidden><i data-place={d.addressClass === "public" ? "far" : "near"} style={{ width: `${Math.max(1.5, d.packets / most * 100)}%` }} /></i></li>)}</ol>}</section>
    <p className="ak-fine">{t.note}{endpointsCapped(snap.devices) && ` ${t.capped}`}</p>
  </div>;
}
