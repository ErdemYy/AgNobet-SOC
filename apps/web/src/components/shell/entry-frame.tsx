import Link from "next/link";
import type { ReactNode } from "react";

import type { Locale } from "@/i18n/config";

import { LanguageSwitcher } from "./language-switcher";
import { Logo } from "./logo";
import { NetBackdrop } from "./net-backdrop";

/** Frame of the screens outside the application: sign-in, not found, error. No request, no session, no live data. */
export function EntryFrame({ locale, language, home, skip, split = false, children }: {
  locale: Locale; language: { label: string } & Record<Locale, string>; home: string; skip: string; split?: boolean; children: ReactNode;
}) {
  return <div className="cc-app auth-screen">
    <NetBackdrop />
    <a href="#icerik" className="sr-only z-[60] rounded-md bg-fg px-3 py-2 text-bg focus:not-sr-only focus:fixed focus:top-3 focus:left-3">{skip}</a>
    <header className="auth-bar">
      <Link href="/" aria-label={`AğNöbet · ${home}`}><Logo /></Link>
      <LanguageSwitcher current={locale} labels={language} />
    </header>
    <main id="icerik" className="auth-main" data-split={split || undefined} tabIndex={-1}>{children}</main>
  </div>;
}

export function StatePage({ code, title, children, actions, testId, tone }: {
  code?: string; title: string; children: ReactNode; actions: ReactNode; testId: string; tone?: "warning" | "danger";
}) {
  return <section className="auth-panel" data-testid={testId}><div className="state-page">
    <h1 className="state-title" data-tone={tone}>{title}</h1>
    {children}
    <div className="state-actions">{actions}</div>
    {code && <p className="state-code">{code}</p>}
  </div></section>;
}
