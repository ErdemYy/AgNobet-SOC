import type { Metadata } from "next";

import { DetectionsView } from "@/components/detections/detections-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).detections;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function DetectionsPage() {
  const locale = await getLocale();
  const t = getDictionary(locale).detections;
  return (
    <ProtectedFrame path="/detections">
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <DetectionsView labels={t} locale={locale} />
      </div>
    </ProtectedFrame>
  );
}
