import { cookies } from "next/headers";

import { DetectorExplorer } from "@/components/landing/detector-explorer";
import { Hero } from "@/components/landing/hero";
import { LandingHeader } from "@/components/landing/landing-header";
import { PlanetStage } from "@/components/landing/planet-stage";
import { INTRO_COOKIE, Preloader } from "@/components/landing/preloader";
import { PreviewTabs } from "@/components/landing/preview-tabs";
import { SectionHead } from "@/components/landing/section-head";
import {
  EvidenceSection,
  FaqSection,
  FinaleSection,
  IntelSection,
  LandingFooter,
  MlSection,
  PlatformSection,
  TrustSection,
} from "@/components/landing/sections";
import { StartSection } from "@/components/landing/start-section";
import { getDictionary, getLocale } from "@/i18n/server";
import { publicEnv } from "@/lib/env";
import { DEFAULT_AFTER_LOGIN } from "@/lib/safe-redirect";
import { getServerSession } from "@/lib/server-session";

/** Seconds the hero waits for the intro (preloader: 1 s + 0.55 s fade). */
const INTRO_SECONDS = 1.1;

export default async function HomePage() {
  const locale = await getLocale();
  const t = getDictionary(locale);
  const L = t.landing;
  // Public page: only *whether* a verified session exists is used (CTA target);
  // no user data is rendered here.
  const signedIn = (await getServerSession()).status === "ok";
  const showIntro = !(await cookies()).has(INTRO_COOKIE);
  const cta = signedIn ? { href: DEFAULT_AFTER_LOGIN, label: L.nav.dashboard } : { href: "/login", label: L.nav.signIn };

  return (
    <>
      <Preloader show={showIntro} />
      <a
        href="#icerik"
        className="sr-only z-[60] rounded-md bg-fg px-3 py-2 text-bg focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        {t.nav.skipToContent}
      </a>
      <PlanetStage />
      <LandingHeader labels={L.nav} language={t.language} locale={locale} signedIn={signedIn} />

      <main id="icerik" className="relative">
        <Hero t={L.hero} delay={showIntro ? INTRO_SECONDS : 0} />
        <PlatformSection t={L.platform} />

        <section id="tespit" data-tone="void" data-fade="top" className="lp-section" aria-labelledby="detection-title">
          <div className="lp-container">
            <SectionHead
              id="detection-title"
              index={L.detection.index}
              label={L.detection.label}
              title={L.detection.title}
              lead={L.detection.lead}
              variant="stack"
            />
            <DetectorExplorer t={L.detection} />
          </div>
        </section>

        <EvidenceSection t={L.evidence} />
        <IntelSection t={L.intel} />
        <MlSection t={L.ml} />

        <section id="onizleme" data-tone="stage" className="lp-section" aria-labelledby="preview-title">
          <div className="lp-container">
            <SectionHead
              id="preview-title"
              index={L.preview.index}
              label={L.preview.label}
              title={L.preview.title}
              lead={L.preview.lead}
              variant="center"
            />
            <PreviewTabs t={L.preview} locale={locale} />
          </div>
        </section>

        <TrustSection t={L.trust} />
        <StartSection t={L.start} status={t.status} locale={locale} cta={cta} />
        <FaqSection t={L.faq} />
        <FinaleSection t={L.finale} primary={cta} docsLabel={L.nav.docs} />
      </main>

      <LandingFooter t={L.footer} nav={L.nav} version={publicEnv.version} />
    </>
  );
}
