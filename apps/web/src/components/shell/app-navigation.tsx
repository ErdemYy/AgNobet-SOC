"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import type { Locale } from "@/i18n/config";
import { commandLabels, fill } from "@/i18n/command-center";
import { profileCommandLabels } from "@/i18n/demo-profile";
import { deviceLabels } from "@/i18n/device-inventory";
import { useAlarmCount } from "@/lib/alarm-count";
import { isDemoProfile } from "@/lib/data-profile";
import type { UserOut } from "@/lib/auth";
import { newDevices, useDeviceMemory } from "@/lib/device-memory";
import { setMotion, useMotion } from "@/lib/motion";
import { useTabletDevice } from "@/lib/tablet-device";
import { buildNavigation, currentModule, currentPlace, homeOf, routableModules, type NavPlace } from "@/lib/navigation";
import { StatusPill } from "../health/status-pill";
import { Icon } from "./icons";
import { LanguageSwitcher } from "./language-switcher";
import { Logo } from "./logo";
import { QuitDialog } from "./quit-dialog";
import type { HeaderLabels } from "./site-header";
import { DataSourceBadge, DemoBadge, ModuleSearch, NotificationBell, SensorStatus, useDataSource } from "./topbar-tools";

const WINDOWS_LIVE = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1";

/**
 * The Akış chrome: three everyday places, three sections and one menu. Wide windows show all of them in the header;
 * phones keep the three places at the bottom edge, within reach of the thumb, and list the sections in the menu.
 * The menu also holds the remaining pages, the search, the account and the display settings.
 */
export function AppNavigation({ labels, locale, user, pathname, signOut, signOutError }: {
  labels: HeaderLabels; locale: Locale; user: UserOut; pathname: string; signOut: ReactNode; signOutError: boolean;
}) {
  const t = useMemo(() => profileCommandLabels(commandLabels[locale], locale), [locale]);
  const { request } = useSession();
  const [open, setOpen] = useState(false);
  const panel = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLButtonElement | null>(null);
  const id = useId();
  const tablet = useTabletDevice();
  const nav = useMemo(() => buildNavigation({ role: user.role, windowsLive: WINDOWS_LIVE, tablet }), [user.role, tablet]);
  const current = currentModule(nav, pathname);
  const place = currentPlace(nav, pathname);
  const items = useMemo(() => routableModules(nav).map(m => ({ href: m.href, label: t.modules[m.key] })), [nav, t]);
  const source = useDataSource(WINDOWS_LIVE);
  const alarms = useAlarmCount(request, WINDOWS_LIVE);
  const fresh = newDevices(useDeviceMemory(request, WINDOWS_LIVE && user.role === "admin").data);
  const moving = useMotion();
  // A tablet could not open the application again, and it is always signed in: neither is offered there.
  const mayQuit = WINDOWS_LIVE && user.role === "admin" && !tablet;
  const [quitting, setQuitting] = useState(false);

  const close = useCallback((back = false) => { setOpen(false); if (back) opener.current?.focus({ preventScroll: true }); }, []);
  const show = useCallback(() => setOpen(true), []);
  useEffect(() => {
    if (!open) return;
    panel.current?.focus({ preventScroll: true });
    const own = (n: EventTarget | null) => n instanceof Node && (panel.current?.contains(n) || !!opener.current?.contains(n));
    const key = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented) { e.preventDefault(); close(true); } };
    const press = (e: PointerEvent) => { if (!own(e.target)) close(); };
    const focus = (e: FocusEvent) => { if (e.target instanceof Element && !own(e.target)) close(); };
    document.addEventListener("keydown", key);
    document.addEventListener("pointerdown", press);
    document.addEventListener("focusin", focus);
    document.documentElement.dataset.menu = "open";
    return () => {
      document.removeEventListener("keydown", key);
      document.removeEventListener("pointerdown", press);
      document.removeEventListener("focusin", focus);
      delete document.documentElement.dataset.menu;
    };
  }, [open, close]);

  const alarm = alarms ? fill(t.alarms, { n: alarms }) : "";
  // Without the Windows sensor the first place is the overall status; it must not be called monitoring.
  const placeName = (p: NavPlace) => (p.id === "monitor" && p.key === "commandCenter" ? t.modules.commandCenter : t.places[p.id]);
  const links = (where: "top" | "bottom") => nav.places.filter(p => where === "top" || p.daily).map((p: NavPlace) => <li key={p.id} data-wide={!p.daily || undefined}>
    <Link href={p.href} data-testid={where === "top" ? p.barId : `${p.barId}-bottom`} className="ak-place" onClick={() => close()}
      aria-current={current?.key === p.key ? "page" : place?.id === p.id ? "true" : undefined}>
      {where === "bottom" && <Icon name={p.icon} size={22} />}
      <span>{placeName(p)}</span>
      {p.id === "threats" && alarm && <><span className="ak-alarm" data-testid={where === "top" ? "nav-alarm" : undefined} aria-hidden /><span className="sr-only">, {alarm}</span></>}
      {p.key === "devices" && fresh.length > 0 && <><span className="ak-alarm" data-kind="news" data-testid={where === "top" ? "nav-new-device" : undefined} aria-hidden /><span className="sr-only">, {deviceLabels[locale].fresh.bell}: {fresh.length}</span></>}
    </Link></li>);
  const more = (where: "top" | "bottom") => <button type="button" className="ak-place" aria-expanded={open} aria-controls={id}
    data-testid={where === "top" ? "nav-more" : "nav-more-bottom"} data-active={current && !place ? "always" : place && !place.daily ? "narrow" : undefined}
    onClick={e => { opener.current = e.currentTarget; setOpen(v => !v); }}>
    {where === "bottom" && <Icon name={open ? "close" : "menu"} size={22} />}<span>{t.more}</span>{where === "top" && <Icon name="down" size={14} className="ak-caret" />}</button>;

  return <>
    <header className="ak-top soc-topbar">
      <Link href={homeOf(WINDOWS_LIVE)} aria-label="AğNöbet" className="ak-brand" onClick={() => close()}><Logo /></Link>
      <nav className="ak-places" aria-label={labels.nav.label}><ul>{links("top")}<li>{more("top")}</li></ul></nav>
      <div className="ak-tools">
        {isDemoProfile() && <DemoBadge label={t.demo} hint={t.demoHint} />}
        <DataSourceBadge source={source} labels={t.source} href={WINDOWS_LIVE ? "/live" : undefined} />
        <button type="button" className="cc-icon-button ak-motion" data-testid="motion-toggle" aria-pressed={!moving} onClick={() => setMotion(!moving)}
          aria-label={moving ? t.motion.pause : t.motion.play} title={`${moving ? t.motion.pause : t.motion.play}. ${t.motion.note}`}><Icon name={moving ? "motion" : "still"} /></button>
        <NotificationBell labels={t.notifications} locale={locale} fresh={fresh} />
      </div>
    </header>

    <div ref={panel} id={id} className="ak-menu" role="region" aria-label={t.moreTitle} tabIndex={-1} hidden={!open} data-testid="app-navigation">
      <div className="ak-menu-head"><h2>{t.moreTitle}</h2><ModuleSearch items={items} labels={t.search} onShortcut={show} />
        <button type="button" className="cc-icon-button ak-menu-close" aria-label={labels.nav.closeMenu} onClick={() => close(true)}><Icon name="close" /></button></div>
      <div className="ak-menu-body">
        <nav aria-label={t.moreTitle} className="ak-groups">
          {/* What the header already offers with tabs is listed here only where the header has no room for it. */}
          {[...nav.places.filter(p => p.views.length > 0).map(p => ({ id: p.id, title: placeName(p), modules: p.daily ? p.views : [p, ...p.views], inBar: p.tabs })),
            ...nav.groups.map(g => ({ id: g.id, title: t.groups[g.id], modules: g.modules.filter(m => !nav.places.some(p => p.views.some(v => v.key === m.key))), inBar: false }))]
            .filter(g => g.modules.length > 0).map(g => <section key={g.id} data-in-bar={g.inBar || undefined} aria-labelledby={`${id}-${g.id}`}>
              <h3 id={`${id}-${g.id}`}>{g.title}</h3>
              <ul>{g.modules.map(m => <li key={m.key}><Link href={m.href} data-testid={m.testId} onClick={() => close()} className="ak-item"
                aria-current={current?.key === m.key ? "page" : undefined}><span>{t.modules[m.key]}</span><small>{t.hints[m.key]}</small></Link></li>)}</ul>
            </section>)}
        </nav>
        <section className="ak-account" aria-labelledby={`${id}-account`}>
          <h3 id={`${id}-account`}>{t.account}</h3>
          <div data-testid="user-menu"><p data-testid="user-name" title={user.display_name}>{user.display_name}</p>
            <span data-testid="role-badge" data-role={user.role} className="cc-role">{labels.auth.roles[user.role]}</span></div>
          <LanguageSwitcher current={locale} labels={labels.language} />
          <button type="button" className="cc-button ak-motion-text" aria-pressed={!moving} onClick={() => setMotion(!moving)} title={t.motion.note}>
            <Icon name={moving ? "motion" : "still"} size={16} />{moving ? t.motion.pause : t.motion.play}</button>
          <div className="ak-foot-status">
            <SensorStatus labels={t.sensorFoot} capture={WINDOWS_LIVE ? source : undefined} />
            <StatusPill labels={labels.status} />
          </div>
          <p className="sr-only" data-testid="source-label">{WINDOWS_LIVE ? labels.nav.historicalWindows : labels.nav.historical}</p>
          {!tablet && signOut}
          {mayQuit && <button type="button" className="cc-button" data-testid="quit" onClick={() => { close(true); setQuitting(true); }}><Icon name="power" size={16} />{t.quit.open}</button>}
          {signOutError && <p role="alert" data-testid="logout-error" className="text-sm text-danger">{labels.auth.header.signOutFailed}</p>}
        </section>
      </div>
    </div>

    {place?.tabs && <nav className="ak-views" aria-label={t.views} data-testid="place-views"><ul>{[place, ...place.views].map(m => <li key={m.key}>
      <Link href={m.href} data-testid={`view-${m.key}`} aria-current={current?.key === m.key ? "page" : undefined}>{t.modules[m.key]}</Link></li>)}</ul></nav>}

    {quitting && <QuitDialog locale={locale} onClose={() => setQuitting(false)} />}
    <nav className="ak-bottom" aria-label={labels.nav.label}><ul>{links("bottom")}<li>{more("bottom")}</li></ul></nav>
  </>;
}
