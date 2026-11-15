import type { Metadata } from "next";

import { IndicatorDetailView } from "@/components/intelligence/indicator-detail-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).intelligence.detail;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.pageLead };
}

export default async function IndicatorDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const locale = await getLocale();
  const t = getDictionary(locale).intelligence;
  return (
    <ProtectedFrame path={`/intelligence/indicators/${encodeURIComponent(id)}`}>
      <PageHeading eyebrowIndex={t.detail.eyebrow} eyebrow={t.detail.eyebrowLabel} title={t.detail.pageTitle} lead={t.detail.pageLead} />
      <div className="mt-10">
        <IndicatorDetailView id={id} labels={t} locale={locale} />
      </div>
    </ProtectedFrame>
  );
}
