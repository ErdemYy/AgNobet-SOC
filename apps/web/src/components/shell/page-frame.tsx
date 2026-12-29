import type { ReactNode } from "react";

import { getDictionary, getLocale } from "@/i18n/server";
import type { Role, Session } from "@/lib/auth";
import { publicEnv } from "@/lib/env";
import { guardPage } from "@/lib/server-session";

import { AuthGate } from "../auth/auth-gate";
import { SessionProvider } from "../auth/session-provider";
import { AuthUnavailable, Forbidden } from "../auth/states";
import { HealthProvider } from "../health/health-provider";
import { ResourceNotice } from "../health/resource-notice";
import { EntryFrame } from "./entry-frame";
import { ShellStateProvider } from "./shell-state";
import { SiteHeader } from "./site-header";

/** Shared page chrome: skip link, header (session aware), content column, footer. */
export async function PageFrame({ session, footer = true, children }: { session: Session; footer?: boolean; children: ReactNode }) {
  const locale = await getLocale();
  const t = getDictionary(locale);

  return (
    <SessionProvider initialSession={session}>
      <ShellStateProvider>
      <div className="soc-app cc-app">
      <HealthProvider>
        <a
          href="#icerik"
          className="soc-skip sr-only z-[60] rounded-md bg-fg px-3 py-2 text-bg focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
        >
          {t.nav.skipToContent}
        </a>
        <SiteHeader locale={locale} labels={{ nav: t.nav, language: t.language, status: t.status, auth: t.auth }} />

        <main id="icerik" className="soc-content relative isolate pt-16" tabIndex={-1}>
          <div className="grid-backdrop absolute inset-x-0 top-0 -z-10 h-[420px]" aria-hidden />
          <div className="soc-page mx-auto max-w-7xl px-4 pt-12 pb-24 sm:px-6 sm:pt-16 lg:px-8"><ResourceNotice locale={locale} />{children}</div>
        </main>

        {footer && <footer className="soc-footer border-t border-line">
          <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-10 text-sm text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
            <p className="font-display text-fg">{t.footer.tagline}</p>
            <p className="font-mono text-[11px] tracking-wide">
              {t.footer.build} {publicEnv.version} · {t.footer.notice}
            </p>
          </div>
        </footer>}
      </HealthProvider>
      </div>
      </ShellStateProvider>
    </SessionProvider>
  );
}

export function PageHeading({ title, lead }: { title: string; lead?: string }) {
  return (
    <header className="soc-page-heading max-w-3xl">
      <h1 className="font-display text-4xl leading-tight font-semibold tracking-tight text-balance text-fg sm:text-5xl">{title}</h1>
      <p className="mt-4 max-w-2xl text-base leading-relaxed text-muted">{lead}</p>
    </header>
  );
}

/**
 * Wraps a protected page. The API session is verified server-side first:
 * no session -> redirect to /login; wrong role -> a 403 view that never
 * renders (or fetches) the protected module; API down -> an explicit notice.
 */
export async function ProtectedFrame({
  path,
  role = "any",
  footer = true,
  children,
}: {
  path: string;
  role?: Role | "any";
  /** The start page fills one screen and leaves the footer out. */
  footer?: boolean;
  children: ReactNode;
}) {
  const access = await guardPage(path, role);
  const locale = await getLocale();
  const t = getDictionary(locale);

  if (access.kind === "unavailable") {
    return (
      <EntryFrame locale={locale} language={t.language} home={t.auth.login.home} skip={t.nav.skipToContent}>
        <div className="auth-panel"><AuthUnavailable labels={t.auth.states} retryHref={path} /></div>
      </EntryFrame>
    );
  }
  if (access.kind === "forbidden") {
    return (
      <PageFrame session={access.session}>
        <Forbidden labels={t.auth.states} />
      </PageFrame>
    );
  }
  return (
    <PageFrame session={access.session} footer={footer}>
      <AuthGate labels={t.auth.states}>{children}</AuthGate>
    </PageFrame>
  );
}
