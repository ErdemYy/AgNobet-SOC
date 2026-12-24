"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries/tr";
import { DEFAULT_AFTER_LOGIN, loginUrl } from "@/lib/safe-redirect";

import { useSession } from "../auth/session-provider";
import type { StatusLabels } from "../health/status-pill";
import { Spinner } from "../ui/primitives";
import { AppNavigation } from "./app-navigation";
import { LanguageSwitcher } from "./language-switcher";
import { Logo } from "./logo";

export interface HeaderLabels {
  nav: Dictionary["nav"];
  language: { label: string } & Record<Locale, string>;
  status: StatusLabels;
  auth: Pick<Dictionary["auth"], "roles" | "header">;
}

/** The application shell while signed in. Once the session has ended only the way back to the sign-in is left. */
export function SiteHeader({ labels, locale }: { labels: HeaderLabels; locale: Locale }) {
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState(false);
  const pathname = usePathname();
  const { state, user, logout } = useSession();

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

  if (state.status === "authenticated" && user) return <AppNavigation labels={labels} locale={locale} user={user} pathname={pathname}
    signOutError={signOutError} signOut={<button
      type="button"
      data-testid="logout"
      onClick={() => void onSignOut()}
      disabled={signingOut}
      className="inline-flex items-center gap-2 rounded-full border border-line-strong px-3.5 py-1.5 text-sm text-fg transition-colors hover:border-fg disabled:opacity-60"
    >
      {signingOut && <Spinner className="size-3.5" />}
      {signingOut ? labels.auth.header.signingOut : labels.auth.header.signOut}
    </button>} />;

  const signInHref = state.status === "expired" ? loginUrl(`${pathname || DEFAULT_AFTER_LOGIN}${window.location.search}`, "expired") : "/login";
  return <header className="auth-bar">
    <Link href="/" aria-label="AğNöbet"><Logo /></Link>
    <div className="auth-bar-tools">
      <LanguageSwitcher current={locale} labels={labels.language} />
      <Link href={signInHref} data-testid="login-link" className="auth-button" data-kind="quiet">{labels.auth.header.signIn}</Link>
    </div>
  </header>;
}
