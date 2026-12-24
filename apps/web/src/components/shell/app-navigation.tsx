"use client";

import Link from "next/link";
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";

import type { Locale } from "@/i18n/config";
import { commandLabels } from "@/i18n/command-center";
import { profileCommandLabels } from "@/i18n/demo-profile";
import { isDemoProfile } from "@/lib/data-profile";
import type { UserOut } from "@/lib/auth";
import { buildNavigation, currentModule, routableModules, type NavSection } from "@/lib/navigation";
import { StatusPill } from "../health/status-pill";
import { Icon } from "./icons";
import { LanguageSwitcher } from "./language-switcher";
import { Logo } from "./logo";
import { useShellState } from "./shell-state";
import type { HeaderLabels } from "./site-header";
import { DataSourceBadge, DemoBadge, ModuleSearch, NotificationBell, RangeSelect, SensorStatus, useDataSource } from "./topbar-tools";

const COLLAPSE_KEY = "agnobet.sidebar.collapsed";
const WINDOWS_LIVE = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1";

/**
 * AğNöbet 2.0 application chrome: a compact sidebar of up to nine sections (a group discloses its routes) and the
 * operations top bar.
 * ≥1024 px: fixed sidebar, collapsible to an icon rail (remembered per browser).
 * Below 1024 px: a modal drawer with a focus trap; the background is inert while it is open.
 */
export function AppNavigation({ labels, locale, user, pathname, signOut, signOutError }: {
  labels: HeaderLabels; locale: Locale; user: UserOut; pathname: string; signOut: ReactNode; signOutError: boolean;
}) {
  const t = useMemo(() => profileCommandLabels(commandLabels[locale], locale), [locale]);
  const [open, setOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const panel = useRef<HTMLElement>(null);
  const toggle = useRef<HTMLButtonElement>(null);
  const id = useId();
  const sections = useMemo(() => buildNavigation({ role: user.role, windowsLive: WINDOWS_LIVE }), [user.role]);
  const current = currentModule(sections, pathname);
  const currentSection = sections.find(s => s.id === current?.section);
  const sectionLabel = currentSection ? t.sections[currentSection.id] : "AğNöbet";
  const moduleLabel = current && currentSection?.grouped ? t.modules[current.key] : null;
  const searchItems = useMemo(() => routableModules(sections).map(m => ({ href: m.href, label: t.modules[m.key] })), [sections, t]);
  const source = useDataSource(WINDOWS_LIVE);
  const { range, setRange } = useShellState();
  const showRange = pathname === "/command-center";
  const demo = isDemoProfile();

  useEffect(() => {
    // The preference lives in localStorage, which the server cannot read: apply it after hydration.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setCollapsed(window.localStorage.getItem(COLLAPSE_KEY) === "1");
  }, []);
  useEffect(() => {
    document.documentElement.dataset.sidebar = collapsed ? "collapsed" : "expanded";
    return () => { delete document.documentElement.dataset.sidebar; };
  }, [collapsed]);
  const setCollapsedPersist = (value: boolean) => {
    setCollapsed(value);
    try { window.localStorage.setItem(COLLAPSE_KEY, value ? "1" : "0"); } catch { /* private mode: session only */ }
  };

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    const opener = toggle.current;
    document.body.style.overflow = "hidden";
    const background = Array.from(document.querySelectorAll<HTMLElement>(".soc-content, .soc-footer, .soc-topbar, .soc-skip"))
      .map(element => ({ element, inert: element.inert }));
    background.forEach(({ element }) => { element.inert = true; });
    const focusable = () => Array.from(panel.current?.querySelectorAll<HTMLElement>("a[href],button:not([disabled])") ?? [])
      .filter(e => e.getClientRects().length > 0);
    focusable()[0]?.focus();
    const keydown = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); setOpen(false); }
      if (e.key === "Tab") {
        const nodes = focusable();
        const first = nodes[0]; const last = nodes.at(-1);
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last?.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first?.focus(); }
      }
    };
    const resize = () => { if (window.innerWidth >= 1024) setOpen(false); };
    document.addEventListener("keydown", keydown);
    window.addEventListener("resize", resize);
    return () => {
      document.body.style.overflow = previous;
      background.forEach(({ element, inert }) => { element.inert = inert; });
      document.removeEventListener("keydown", keydown);
      window.removeEventListener("resize", resize);
      if (opener?.isConnected) opener.focus({ preventScroll: true });
    };
  }, [open]);

  // The rail shows icons only; the drawer (open) always shows labels and every group's routes.
  const rail = collapsed && !open;
  const isOpen = (s: NavSection) => open || (expanded[s.id] ?? s.id === currentSection?.id);
  const close = () => setOpen(false);

  return <>
    <header className="soc-topbar cc-topbar">
      <button ref={toggle} type="button" className="soc-menu-toggle" aria-expanded={open} aria-controls={id}
        aria-label={labels.nav.openMenu} onClick={() => setOpen(true)}><Icon name="menu" size={20} /></button>
      <div className="soc-breadcrumb" data-testid="current-module">
        <strong title={moduleLabel ?? sectionLabel}>{moduleLabel ?? sectionLabel}</strong>
        {moduleLabel && <span className="cc-crumb-root">{sectionLabel}</span>}
      </div>
      <ModuleSearch items={searchItems} labels={t.search} />
      <div className="soc-topbar-tools">
        {showRange && <RangeSelect value={range} onChange={setRange} labels={t.range} />}
        {demo && <DemoBadge label={t.demo} hint={t.demoHint} />}
        <DataSourceBadge source={source} labels={t.source} />
        <NotificationBell labels={t.notifications} locale={locale} />
        <LanguageSwitcher current={locale} labels={labels.language} />
      </div>
    </header>
    {open && <div className="soc-menu-backdrop" aria-hidden onClick={close} />}
    <aside ref={panel} id={id} className={`soc-sidebar cc-sidebar ${open ? "is-open" : ""}`} data-collapsed={rail || undefined}
      role={open ? "dialog" : undefined} aria-modal={open || undefined} aria-label={labels.nav.label} data-testid="app-navigation">
      <div className="soc-brand">
        <Link href="/command-center" aria-label="AğNöbet" className="cc-brand-link">{rail ? <span className="cc-brand-mark"><Logo /></span> : <Logo />}</Link>
        <button type="button" className="soc-menu-toggle" aria-label={labels.nav.closeMenu} aria-expanded={open}
          onClick={close}><Icon name="close" /></button>
      </div>
      <nav aria-label={labels.nav.label} className="cc-nav">
        <ul>{sections.map(s => {
          const label = t.sections[s.id];
          const active = currentSection?.id === s.id;
          if (!s.grouped || rail) {
            const own = s.grouped ? undefined : s.modules[0];
            return <li key={s.id}>
              <Link href={s.href} data-testid={own ? own.testId : s.testId} onClick={close}
                aria-current={own && current?.key === own.key ? "page" : undefined} data-active={active || undefined}
                className="soc-nav-link" title={rail ? label : undefined} aria-label={rail ? label : undefined}>
                <Icon name={s.icon} size={20} /><span className={rail ? "sr-only" : undefined}>{label}</span>
              </Link>
              {/* The rail keeps every route in the document; only the section icons are shown. */}
              {rail && s.grouped && <ul hidden>{s.modules.map(m => <li key={m.key}>
                <Link href={m.href} data-testid={m.testId} tabIndex={-1}>{t.modules[m.key]}</Link></li>)}</ul>}
            </li>;
          }
          const listId = `${id}-${s.id}`;
          const shown = isOpen(s);
          return <li key={s.id} className="cc-nav-section">
            <button type="button" className="soc-nav-link cc-nav-toggle" aria-expanded={shown} aria-controls={listId}
              data-testid={s.testId} data-active={active || undefined} onClick={() => setExpanded(e => ({ ...e, [s.id]: !shown }))}>
              <Icon name={s.icon} size={20} /><span>{label}</span>
              <Icon name="down" size={16} className="cc-nav-chevron" />
            </button>
            <ul id={listId} className="cc-subnav" hidden={!shown}>
              {s.modules.map(m => <li key={m.key}>
                <Link href={m.href} data-testid={m.testId} onClick={close} className="soc-nav-link cc-subnav-link"
                  aria-current={current?.key === m.key ? "page" : undefined}><span>{t.modules[m.key]}</span></Link>
              </li>)}
            </ul>
          </li>;
        })}</ul>
      </nav>
      <div className="soc-sidebar-foot">
        <div className="cc-foot-status">
          <SensorStatus labels={t.sensorFoot} capture={WINDOWS_LIVE ? source : undefined} />
          <StatusPill labels={labels.status} />
        </div>
        <p className="sr-only" data-testid="source-label">{WINDOWS_LIVE ? labels.nav.historicalWindows : labels.nav.historical}</p>
        <div className="soc-user" data-testid={open ? "user-menu-mobile" : "user-menu"}>
          <span className="soc-avatar" aria-hidden><Icon name="user" size={18} /></span>
          <div className={`min-w-0 ${rail ? "sr-only" : ""}`}>
            <p data-testid="user-name" className="truncate text-sm text-fg" title={user.display_name}>{user.display_name}</p>
            <span data-testid="role-badge" data-role={user.role} className="cc-role">{labels.auth.roles[user.role]}</span>
          </div>
        </div>
        <div className="cc-mobile-only"><LanguageSwitcher current={locale} labels={labels.language} /></div>
        <div className="cc-foot-actions">
          {!rail && signOut}
          <button type="button" className="cc-collapse" data-testid="sidebar-collapse" aria-pressed={collapsed}
            aria-label={collapsed ? t.expand : t.collapseHint} title={collapsed ? t.expand : t.collapseHint}
            onClick={() => setCollapsedPersist(!collapsed)}>
            <Icon name="collapse" size={16} className={collapsed ? "cc-flip" : undefined} />
          </button>
        </div>
        {signOutError && <p role="alert" data-testid="logout-error" className="mt-2 text-xs text-danger">{labels.auth.header.signOutFailed}</p>}
      </div>
    </aside>
  </>;
}
