import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { ModelLab } from "@/components/windows-live/model-lab";
import { windowsLiveLabels } from "@/i18n/windows-live";
import { getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: `${windowsLiveLabels[await getLocale()].lab.title} — AğNöbet` };
}

export default async function ModelLabPage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  const { lab } = windowsLiveLabels[locale];
  return <ProtectedFrame path="/model-lab">
    <PageHeading title={lab.title} lead={lab.lead} />
    <ModelLab locale={locale} />
  </ProtectedFrame>;
}
