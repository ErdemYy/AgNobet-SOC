import type { Metadata } from "next";

import { IntelligenceView } from "@/components/intelligence/intelligence-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).intelligence;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function IntelligencePage() {
  const locale = await getLocale();
  const t = getDictionary(locale).intelligence;
  return (
    <ProtectedFrame path="/intelligence">
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <IntelligenceView labels={t} />
      </div>
    </ProtectedFrame>
  );
}
