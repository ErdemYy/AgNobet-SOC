import type { Metadata } from "next";

import { ProtectedFrame } from "@/components/shell/page-frame";
import { WelcomeView } from "@/components/welcome/welcome-view";
import { getDictionary, getLocale } from "@/i18n/server";
import { welcomeLabels } from "@/i18n/welcome";
import { clampStep, welcomeUrl } from "@/lib/onboarding";

export async function generateMetadata(): Promise<Metadata> {
  return { title: `${welcomeLabels[await getLocale()].title} — AğNöbet` };
}

export default async function WelcomePage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams, locale = await getLocale();
  const step = clampStep(params.step), next = typeof params.next === "string" ? params.next : undefined;
  return <ProtectedFrame path={welcomeUrl(step, next)}>
    <WelcomeView locale={locale} language={getDictionary(locale).language} step={step} next={next}
      windows={process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1"} />
  </ProtectedFrame>;
}
