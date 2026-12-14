"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import type { Locale } from "@/i18n/config";
import type { UserOut } from "@/lib/auth";
import { StatusPill } from "../health/status-pill";
import { LanguageSwitcher } from "./language-switcher";
import { Logo } from "./logo";
import type { HeaderLabels } from "./site-header";

const ICONS = ["M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z", "M3 12h4l3-7 4 14 3-7h4", "M12 3l9 4v5c0 5-9 9-9 9s-9-4-9-9V7zM9 12l2 2 4-4", "M4 6h16v15H4zM8 3v6M16 3v6M8 13h8M8 17h5", "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM3 12h18M12 3c5 5 5 13 0 18-5-5-5-13 0-18Z", "M9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4M7 7h10v10H7z", "M4 4h16v6H4zM4 14h16v6H4zM7 7h1M7 17h1", "M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M14 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0M20 21v-2a4 4 0 0 0-3-4", "M6 3h12v18H6zM9 7h6M9 11h6M9 15h4"];

export function AppNavigation({ labels, locale, user, links, pathname, signOut, signOutError }: {
  labels: HeaderLabels; locale: Locale; user: UserOut;
  links: { href: string; label: string; testId: string; match: string }[];
  pathname: string; signOut: ReactNode; signOutError: boolean;
}) {
  const [open, setOpen] = useState(false);
  const panel = useRef<HTMLElement>(null);
  const toggle = useRef<HTMLButtonElement>(null);
  const id = useId();
  const current = links.find((l) => pathname === l.match || pathname.startsWith(`${l.match}/`));

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    const opener = toggle.current;
    document.body.style.overflow = "hidden";
    const background = Array.from(document.querySelectorAll<HTMLElement>(".soc-content, .soc-footer, .soc-topbar, .soc-skip"))
      .map(element => ({ element, inert: element.inert }));
    background.forEach(({element}) => { element.inert = true; });
    const focusable = () => Array.from(panel.current?.querySelectorAll<HTMLElement>('a[href],button:not([disabled])') ?? []);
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
      background.forEach(({element,inert}) => { element.inert = inert; });
      document.removeEventListener("keydown", keydown);
      window.removeEventListener("resize", resize);
      if (opener?.isConnected) opener.focus({ preventScroll: true });
    };
  }, [open]);

  return <>
    <header className="soc-topbar">
      <button ref={toggle} type="button" className="soc-menu-toggle" aria-expanded={open} aria-controls={id}
        aria-label={labels.nav.openMenu} onClick={() => setOpen(true)}>
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden><path d="M4 7h16M4 12h16M4 17h16" /></svg>
      </button>
      <div className="soc-breadcrumb" data-testid="current-module"><span>{labels.nav.workspace}</span><span aria-hidden>/</span><strong title={current?.label}>{current?.label ?? "AğNöbet"}</strong></div>
      <div className="soc-topbar-tools"><StatusPill labels={labels.status} /><LanguageSwitcher current={locale} labels={labels.language} /></div>
    </header>
    {open && <div className="soc-menu-backdrop" aria-hidden onClick={() => setOpen(false)} />}
    <aside ref={panel} id={id} className={`soc-sidebar ${open ? "is-open" : ""}`} role={open ? "dialog" : undefined}
      aria-modal={open || undefined} aria-label={labels.nav.label} data-testid="app-navigation">
      <div className="soc-brand"><Link href="/" aria-label="AğNöbet"><Logo /></Link>
        <button type="button" className="soc-menu-toggle" aria-label={labels.nav.closeMenu} aria-expanded={open}
          onClick={() => setOpen(false)}><span aria-hidden>✕</span></button></div>
      <p className="soc-workspace-label"><span className="soc-workspace-dot" aria-hidden />{labels.nav.workspace}<span className="soc-workspace-tag">NDR</span></p>
      <nav aria-label={labels.nav.label}>
        <p className="soc-nav-group">{labels.nav.operations}</p>
        <ul>{links.map((l, i) => <li key={l.href}>
          {l.href === "/admin/users" && <p className="soc-nav-group">{labels.nav.administration}</p>}
          <Link href={l.href} data-testid={l.testId} aria-current={current?.href === l.href ? "page" : undefined}
            onClick={() => setOpen(false)} className="soc-nav-link">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={ICONS[({"/orbital": 4, "/live": 1, "/model-lab": 5, "/admin/users": 7, "/admin/audit": 8, "/admin/tablet": 6, "/demo": 3} as Record<string, number>)[l.href] ?? i]} /></svg>
            <span>{l.label}</span><span className="soc-nav-active" aria-hidden />
          </Link>
        </li>)}</ul>
      </nav>
      <div className="soc-sidebar-foot">
        <p className="soc-source-label" data-testid="source-label">{process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1" ? labels.nav.historicalWindows : labels.nav.historical}</p>
        <div className="soc-user" data-testid={open ? "user-menu-mobile" : "user-menu"}><span className="soc-avatar" aria-hidden>{user.display_name.slice(0, 1).toLocaleUpperCase(locale)}</span>
          <div className="min-w-0"><p data-testid="user-name" className="truncate text-sm text-fg" title={user.display_name}>{user.display_name}</p>
            <span data-testid="role-badge" data-role={user.role} className="font-mono text-[10px] text-muted uppercase tracking-widest">{labels.auth.roles[user.role]}</span></div>
        </div>
        {signOut}
        {signOutError && <p role="alert" data-testid="logout-error" className="mt-2 text-xs text-danger">{labels.auth.header.signOutFailed}</p>}
      </div>
    </aside>
  </>;
}
