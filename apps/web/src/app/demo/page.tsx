import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { DemoStudio } from "@/components/demo/demo-studio";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { demoStudioLabels } from "@/i18n/demo-studio";
import { getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = demoStudioLabels[await getLocale()];
  return { title: `${t.title} — AğNöbet`, description: t.lead };
}

export default async function DemoPage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  const t = demoStudioLabels[locale];
  return <ProtectedFrame path="/demo">
    <PageHeading title={t.title} lead={t.lead} />
    <DemoStudio locale={locale} />
  </ProtectedFrame>;
}
