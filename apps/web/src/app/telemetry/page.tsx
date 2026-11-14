import type { Metadata } from "next";

import { HealthProvider } from "@/components/health/health-provider";
import { SiteHeader } from "@/components/shell/site-header";
import { TelemetryView } from "@/components/telemetry/telemetry-view";
import { getDictionary, getLocale } from "@/i18n/server";
import { publicEnv } from "@/lib/env";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).telemetry;
  return { title: t.metaTitle, description: t.metaDescription };
}

export default async function TelemetryPage() {
  const locale = await getLocale();
  const t = getDictionary(locale);

  return (
    <HealthProvider apiUrl={publicEnv.apiUrl}>
      <a
        href="#icerik"
        className="sr-only z-[60] rounded-md bg-fg px-3 py-2 text-bg focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        {t.nav.skipToContent}
      </a>
      <SiteHeader locale={locale} labels={{ nav: t.nav, language: t.language, status: t.status }} />

      <main id="icerik" className="relative isolate pt-16">
        <div className="grid-backdrop absolute inset-x-0 top-0 -z-10 h-[420px]" aria-hidden />
        <div className="mx-auto max-w-7xl px-4 pt-12 pb-24 sm:px-6 sm:pt-16 lg:px-8">
          <header className="max-w-3xl">
            <p className="section-index">
              <span className="text-primary">T.01</span> <span aria-hidden>/</span> {t.telemetry.eyebrow}
            </p>
            <h1 className="mt-4 font-display text-4xl leading-tight font-semibold tracking-tight text-balance text-fg sm:text-5xl">
              {t.telemetry.title}
            </h1>
            <p className="mt-4 max-w-2xl text-base leading-relaxed text-muted">{t.telemetry.lead}</p>
          </header>
          <div className="mt-10">
            <TelemetryView apiUrl={publicEnv.apiUrl} labels={t.telemetry} locale={locale} />
          </div>
        </div>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-10 text-sm text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <p className="font-display text-fg">{t.footer.tagline}</p>
          <p className="font-mono text-[11px] tracking-wide">
            {t.footer.build} {publicEnv.version} · {t.footer.notice}
          </p>
        </div>
      </footer>
    </HealthProvider>
  );
}
