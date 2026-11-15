import { SessionProvider } from "@/components/auth/session-provider";
import { HealthProvider } from "@/components/health/health-provider";
import { StatusPanel } from "@/components/health/status-panel";
import { SiteHeader } from "@/components/shell/site-header";
import { OrbitalField } from "@/components/visual/orbital-field";
import { getDictionary, getLocale } from "@/i18n/server";
import { publicEnv } from "@/lib/env";
import { getServerSession } from "@/lib/server-session";

function SectionHeading({ index, label, title, lead }: { index: string; label: string; title: string; lead?: string }) {
  return (
    <div className="max-w-3xl">
      <p className="section-index">
        <span className="text-primary">{index}</span> <span aria-hidden>/</span> {label}
      </p>
      <h2 className="mt-4 font-display text-3xl leading-tight font-semibold tracking-tight text-balance text-fg sm:text-4xl lg:text-[44px]">
        {title}
      </h2>
      {lead && <p className="mt-4 max-w-2xl text-base leading-relaxed text-muted">{lead}</p>}
    </div>
  );
}

export default async function HomePage() {
  const locale = await getLocale();
  const t = getDictionary(locale);
  // The home page is public; the header only reflects an existing, API-verified session.
  const current = await getServerSession();

  return (
    <SessionProvider initialSession={current.status === "ok" ? current.session : null}>
    <HealthProvider>
      <a
        href="#icerik"
        className="sr-only z-[60] rounded-md bg-fg px-3 py-2 text-bg focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        {t.nav.skipToContent}
      </a>
      <SiteHeader locale={locale} labels={{ nav: t.nav, language: t.language, status: t.status, auth: t.auth }} />

      <main id="icerik">
        {/* ---------------------------------------------------------- hero */}
        <section className="relative isolate flex min-h-dvh items-center overflow-hidden pt-16">
          <div className="grid-backdrop absolute inset-0 -z-10" aria-hidden />
          <OrbitalField className="absolute top-1/2 left-1/2 -z-10 aspect-square w-[150vw] max-w-[920px] -translate-x-1/2 -translate-y-1/2 opacity-70 sm:w-[110vw] lg:left-[72%] lg:w-[62vw] lg:opacity-100" />
          <div className="mx-auto w-full max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
            <p className="section-index animate-rise">
              <span className="text-success">●</span> {t.hero.eyebrow}
            </p>
            <h1 className="mt-6 font-display text-[clamp(2.6rem,9vw,6.5rem)] leading-[0.98] font-semibold tracking-[-0.03em]">
              {t.hero.titleLines.map((line, i) => (
                <span
                  key={line}
                  className={`block animate-rise ${i === 1 ? "text-gradient" : "text-fg"}`}
                  style={{ animationDelay: `${120 + i * 110}ms` }}
                >
                  {line}
                </span>
              ))}
            </h1>
            <p className="mt-8 max-w-xl animate-rise text-base leading-relaxed text-muted [animation-delay:520ms] sm:text-lg">
              {t.hero.lead}
            </p>
            <div className="mt-10 flex animate-rise flex-wrap gap-3 [animation-delay:640ms]">
              <a
                href="#durum"
                className="rounded-full bg-fg px-5 py-3 text-sm font-medium text-bg transition-transform hover:-translate-y-0.5"
              >
                {t.hero.primaryCta}
              </a>
              <a
                href="#yol-haritasi"
                className="rounded-full border border-line-strong px-5 py-3 text-sm font-medium text-fg transition-colors hover:border-fg"
              >
                {t.hero.secondaryCta}
              </a>
            </div>
            <p className="mt-10 max-w-xl animate-rise font-mono text-[11px] leading-relaxed tracking-wide text-muted [animation-delay:760ms]">
              {t.hero.disclaimer}
            </p>
          </div>
        </section>

        {/* ---------------------------------------------------------- S.01 platform */}
        <section id="platform" className="border-t border-line py-24 sm:py-32">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <SectionHeading index={t.platform.index} label={t.platform.label} title={t.platform.title} lead={t.platform.lead} />
            <ol className="mt-14 grid gap-4 md:grid-cols-3">
              {t.platform.layers.map((layer) => (
                <li key={layer.code} className="card-surface p-6 transition-colors hover:border-line-strong sm:p-7">
                  <p className="font-mono text-xs tracking-widest text-primary">{layer.code}</p>
                  <h3 className="mt-6 font-display text-xl font-semibold text-fg">{layer.title}</h3>
                  <p className="mt-3 text-sm leading-relaxed text-muted">{layer.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* ---------------------------------------------------------- S.02 status */}
        <section id="durum" className="border-t border-line py-24 sm:py-32">
          <div className="mx-auto grid max-w-7xl gap-12 px-4 sm:px-6 lg:grid-cols-[1fr_minmax(0,460px)] lg:px-8">
            <div>
              <SectionHeading index={t.status.index} label={t.status.label} title={t.status.title} lead={t.status.lead} />
              <p className="mt-8 max-w-xl border-l border-line-strong pl-4 font-mono text-xs leading-relaxed text-muted">
                {t.status.noTraffic}
              </p>
            </div>
            <StatusPanel labels={t.status} locale={locale} />
          </div>
        </section>

        {/* ---------------------------------------------------------- S.03 roadmap */}
        <section id="yol-haritasi" className="border-t border-line py-24 sm:py-32">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <SectionHeading index={t.roadmap.index} label={t.roadmap.label} title={t.roadmap.title} />
            <ol className="mt-14 divide-y divide-line border-y border-line">
              {t.roadmap.phases.map((phase) => {
                const current = phase.id === "0";
                return (
                  <li key={phase.id} className="grid grid-cols-[3.5rem_1fr] items-baseline gap-4 py-5 sm:grid-cols-[5rem_1fr_auto]">
                    <span className="font-mono text-xs tracking-widest text-muted">F.{phase.id.padStart(2, "0")}</span>
                    <span className={`text-base sm:text-lg ${current ? "text-fg" : "text-muted"}`}>{phase.title}</span>
                    <span
                      className={`col-start-2 font-mono text-[11px] tracking-widest uppercase sm:col-start-auto ${current ? "text-success" : "text-muted"}`}
                    >
                      {current ? t.roadmap.current : t.roadmap.planned}
                    </span>
                  </li>
                );
              })}
            </ol>
          </div>
        </section>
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
    </SessionProvider>
  );
}
