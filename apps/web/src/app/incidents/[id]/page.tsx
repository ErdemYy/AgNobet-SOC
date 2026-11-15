import type { Metadata } from "next";

import { IncidentDetailView } from "@/components/incidents/incident-detail-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).incidents.detail;
  return { title: `${t.metaTitle} — AğNöbet`, description: getDictionary(await getLocale()).incidents.metaDescription };
}

export default async function IncidentDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const locale = await getLocale();
  const t = getDictionary(locale).incidents;
  return (
    <ProtectedFrame path={`/incidents/${encodeURIComponent(id)}`}>
      <PageHeading eyebrowIndex={t.detail.eyebrow} eyebrow={t.detail.eyebrowLabel} title={t.detail.pageTitle} lead={t.detail.pageLead} />
      <div className="mt-10">
        <IncidentDetailView id={id} labels={t} locale={locale} />
      </div>
    </ProtectedFrame>
  );
}
