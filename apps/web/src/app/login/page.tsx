import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { LoginForm } from "@/components/auth/login-form";
import { SessionProvider } from "@/components/auth/session-provider";
import { HealthProvider } from "@/components/health/health-provider";
import { Logo } from "@/components/shell/logo";
import { SiteHeader } from "@/components/shell/site-header";
import { NetworkField } from "@/components/visual/network-field";
import { getDictionary, getLocale } from "@/i18n/server";
import { sanitizeNext } from "@/lib/safe-redirect";
import { getServerSession } from "@/lib/server-session";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).auth.login;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function LoginPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams;
  const rawNext = typeof params.next === "string" ? params.next : undefined;
  const next = sanitizeNext(rawNext);
  const expired = params.reason === "expired";

  // Already signed in (valid session): skip the form.
  const current = await getServerSession();
  if (current.status === "ok") redirect(next);

  const locale = await getLocale();
  const t = getDictionary(locale);

  return (
    <SessionProvider initialSession={null}>
      <HealthProvider>
        <a
          href="#icerik"
          className="sr-only z-[60] rounded-md bg-fg px-3 py-2 text-bg focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
        >
          {t.nav.skipToContent}
        </a>
        <SiteHeader locale={locale} labels={{ nav: t.nav, language: t.language, status: t.status, auth: t.auth }} />

        <main id="icerik" className="relative isolate grid min-h-dvh overflow-hidden pt-16 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
          <div className="grid-backdrop absolute inset-0 -z-20" aria-hidden />

          {/* Brand side: decorative network illustration (a faint backdrop on small screens). */}
          <section className="relative hidden overflow-hidden border-r border-line lg:flex lg:flex-col lg:justify-end lg:p-12 xl:p-16" aria-hidden>
            <NetworkField className="absolute inset-0 -z-10 opacity-90" />
            <div className="max-w-md">
              <Logo />
              <p className="mt-6 font-display text-3xl leading-tight font-semibold tracking-tight text-balance text-fg xl:text-4xl">
                <span className="text-gradient">{t.auth.login.brandLine}</span>
              </p>
            </div>
          </section>
          <NetworkField className="absolute inset-0 -z-10 opacity-35 lg:hidden" />

          <section className="relative flex items-center justify-center px-4 py-12 sm:px-8 lg:py-16" aria-labelledby="login-title">
            <div className="card-surface w-full max-w-md animate-rise p-6 shadow-2xl sm:p-9">
              <p className="section-index">
                <span className="text-success">●</span> {t.auth.login.eyebrow}
              </p>
              <h1 id="login-title" className="mt-4 font-display text-3xl leading-tight font-semibold tracking-tight text-fg sm:text-4xl">
                {t.auth.login.title}
              </h1>
              <p className="mt-3 text-sm leading-relaxed text-muted">{t.auth.login.lead}</p>

              <div className="mt-8">
                <LoginForm labels={t.auth.login} next={next} expired={expired} />
              </div>

              <div className="mt-8 space-y-3 border-t border-line pt-5 text-xs leading-relaxed text-muted">
                <p data-testid="login-admin-managed">{t.auth.login.adminManaged}</p>
                <p>{t.auth.login.sessionNote}</p>
              </div>
            </div>
          </section>
        </main>
      </HealthProvider>
    </SessionProvider>
  );
}
