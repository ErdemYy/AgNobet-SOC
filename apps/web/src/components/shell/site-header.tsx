"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useState } from "react";

import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries/tr";
import type { UserOut } from "@/lib/auth";
import { loginUrl } from "@/lib/safe-redirect";

import { useSession } from "../auth/session-provider";
import { StatusPill, type StatusLabels } from "../health/status-pill";
import { Spinner } from "../ui/primitives";
import { Logo } from "./logo";
import { LanguageSwitcher } from "./language-switcher";
import { AppNavigation } from "./app-navigation";
import { windowsLiveLabels } from "@/i18n/windows-live";
import { demoStudioLabels } from "@/i18n/demo-studio";
import { tabletLabels } from "@/i18n/tablet";

export interface HeaderLabels {
  nav: Dictionary["nav"];
  language: { label: string } & Record<Locale, string>;
  status: StatusLabels;
  auth: Pick<Dictionary["auth"], "roles" | "header">;
}

interface NavLink {
  href: string;
  label: string;
  /** Path prefix that marks the link as current. */
  match: string;
  testId: string;
}

function RoleBadge({ role, labels }: { role: UserOut["role"]; labels: HeaderLabels["auth"]["roles"] }) {
  return (
    <span
      data-testid="role-badge"
      data-role={role}
      className={`rounded-full border px-2 py-0.5 font-mono text-[10px] tracking-widest uppercase ${
        role === "admin" ? "border-violet/50 bg-violet/10 text-violet" : "border-cyan/50 bg-cyan/10 text-cyan"
      }`}
    >
      {labels[role]}
    </span>
  );
}

export function SiteHeader({ labels, locale }: { labels: HeaderLabels; locale: Locale }) {
  const [open, setOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState(false);
  const menuId = useId();
  const pathname = usePathname();
  const { state, user, isAdmin, logout } = useSession();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const authenticated = state.status === "authenticated" && user !== null;

  // Authorised modules only: the nav never offers what the role cannot open.
  const links: NavLink[] = authenticated
    ? [
        { href: "/overview", label: labels.nav.overview, match: "/overview", testId: "nav-overview" },
        { href: "/telemetry", label: labels.nav.telemetry, match: "/telemetry", testId: "nav-telemetry" },
        { href: "/detections", label: labels.nav.detections, match: "/detections", testId: "nav-detections" },
        { href: "/incidents", label: labels.nav.incidents, match: "/incidents", testId: "nav-incidents" },
        { href: "/intelligence", label: labels.nav.intelligence, match: "/intelligence", testId: "nav-intelligence" },
        { href: "/ml", label: labels.nav.ml, match: "/ml", testId: "nav-ml" },
        { href: "/sensors", label: labels.nav.sensors, match: "/sensors", testId: "nav-sensors" },
        { href: "/orbital", label: labels.nav.orbital, match: "/orbital", testId: "nav-orbital" },
        ...(process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1" ? [
          { href: "/live", label: windowsLiveLabels[locale].live.title, match: "/live", testId: "nav-live" },
          { href: "/model-lab", label: windowsLiveLabels[locale].lab.title, match: "/model-lab", testId: "nav-model-lab" },
          { href: "/demo", label: demoStudioLabels[locale].title, match: "/demo", testId: "nav-demo" },
        ] : []),
        ...(isAdmin
          ? [
              { href: "/admin/users", label: labels.nav.users, match: "/admin/users", testId: "nav-users" },
              { href: "/admin/audit", label: labels.nav.audit, match: "/admin/audit", testId: "nav-audit" },
              ...(process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1"
                ? [{ href: "/admin/tablet", label: tabletLabels[locale].nav, match: "/admin/tablet", testId: "nav-tablet" }]
                : []),
            ]
          : []),
      ]
    : [
        { href: "/#platform", label: labels.nav.platform, match: "/#platform", testId: "nav-platform" },
        { href: "/#guven", label: labels.nav.security, match: "/#guven", testId: "nav-security" },
        { href: "/#baslangic", label: labels.nav.start, match: "/#baslangic", testId: "nav-start" },
      ];

  const isCurrent = (l: NavLink) => pathname === l.match || (l.match.startsWith("/") && !l.match.includes("#") && pathname.startsWith(`${l.match}/`));

  async function onSignOut() {
    setSigningOut(true);
    setSignOutError(false);
    const done = await logout();
    if (done) {
      // Hard navigation on purpose: it drops every client-side cache of protected pages.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/login");
      return;
    }
    setSigningOut(false);
    setSignOutError(true);
  }

  const signInHref = state.status === "expired" ? loginUrl(pathname || "/telemetry", "expired") : "/login";
  const onLogin = pathname === "/login";

  const signOutButton = (className: string) => (
    <button
      type="button"
      data-testid="logout"
      onClick={() => void onSignOut()}
      disabled={signingOut}
      className={`inline-flex items-center gap-2 rounded-full border border-line-strong px-3.5 py-1.5 text-sm text-fg transition-colors hover:border-fg disabled:opacity-60 ${className}`}
    >
      {signingOut && <Spinner className="size-3.5" />}
      {signingOut ? labels.auth.header.signingOut : labels.auth.header.signOut}
    </button>
  );

  const signInLink = (className: string) => (
    <Link
      href={signInHref}
      data-testid="login-link"
      className={`inline-flex items-center rounded-full bg-fg px-4 py-1.5 text-sm font-medium text-bg transition-transform hover:-translate-y-0.5 ${className}`}
    >
      {labels.auth.header.signIn}
    </Link>
  );

  return authenticated ? (
    <AppNavigation labels={labels} locale={locale} user={user} links={links} pathname={pathname}
      signOut={signOutButton("")} signOutError={signOutError} />
  ) : (
    <header className="fixed inset-x-0 top-0 z-50 border-b border-line bg-bg/70 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Link href="/" className="shrink-0" aria-label="AğNöbet">
          <Logo />
        </Link>

        <nav aria-label={labels.nav.label} className="hidden lg:block">
          <ul className="flex items-center gap-6 text-sm text-muted xl:gap-8">
            {links.map((l) => (
              <li key={l.href}>
                <Link
                  href={l.href}
                  data-testid={l.testId}
                  aria-current={isCurrent(l) ? "page" : undefined}
                  className="transition-colors hover:text-fg aria-[current=page]:text-fg"
                >
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <div className="flex items-center gap-2 sm:gap-3">
          <StatusPill labels={labels.status} />
          <div className="hidden sm:block">
            <LanguageSwitcher current={locale} labels={labels.language} />
          </div>
          {authenticated ? (
            <div className="hidden items-center gap-3 lg:flex" data-testid="user-menu">
              <span className="hidden max-w-[10rem] truncate text-sm text-fg xl:inline" data-testid="user-name" title={user.username}>
                {user.display_name}
              </span>
              <RoleBadge role={user.role} labels={labels.auth.roles} />
              {signOutButton("")}
            </div>
          ) : (
            !onLogin && <div className="hidden lg:block">{signInLink("")}</div>
          )}
          <button
            type="button"
            className="inline-flex size-9 items-center justify-center rounded-md border border-line text-fg lg:hidden"
            aria-expanded={open}
            aria-controls={menuId}
            aria-label={open ? labels.nav.closeMenu : labels.nav.openMenu}
            onClick={() => setOpen((v) => !v)}
          >
            <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden>
              {open ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 8h16M4 16h16" />}
            </svg>
          </button>
        </div>
      </div>

      {signOutError && (
        <p role="alert" data-testid="logout-error" className="border-t border-danger/40 bg-danger/10 px-4 py-2 text-center text-sm text-danger">
          {labels.auth.header.signOutFailed}
        </p>
      )}

      <div id={menuId} hidden={!open} className="border-t border-line bg-bg lg:hidden">
        <nav aria-label={labels.nav.label} className="px-4 py-4">
          {authenticated && (
            <div className="mb-3 flex items-center justify-between gap-3 border-b border-line pb-3" data-testid="user-menu-mobile">
              <div className="min-w-0">
                <p className="section-index">{labels.auth.header.signedInAs}</p>
                <p className="mt-1 truncate text-base text-fg">{user.display_name}</p>
              </div>
              <RoleBadge role={user.role} labels={labels.auth.roles} />
            </div>
          )}
          <ul className="flex flex-col gap-1">
            {links.map((l) => (
              <li key={l.href}>
                <Link
                  href={l.href}
                  onClick={() => setOpen(false)}
                  aria-current={isCurrent(l) ? "page" : undefined}
                  className="block rounded-md px-2 py-3 text-base text-fg hover:bg-surface aria-[current=page]:bg-surface"
                >
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <div className="sm:hidden">
              <LanguageSwitcher current={locale} labels={labels.language} />
            </div>
            {authenticated ? signOutButton("ml-auto") : !onLogin && signInLink("ml-auto")}
          </div>
        </nav>
      </div>
    </header>
  );
}
