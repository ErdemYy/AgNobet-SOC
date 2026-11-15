import type { Metadata } from "next";

import { IncidentsView } from "@/components/incidents/incidents-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).incidents;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function IncidentsPage() {
  const locale = await getLocale();
  const t = getDictionary(locale).incidents;
  return (
    <ProtectedFrame path="/incidents">
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <IncidentsView labels={t} locale={locale} />
      </div>
    </ProtectedFrame>
  );
}
