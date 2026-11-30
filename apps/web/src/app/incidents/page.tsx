import type { Metadata } from "next";

import { IncidentsView } from "@/components/incidents/incidents-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";
import { incidentPath, readIncidentFilters } from "@/lib/incidents";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).incidents;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function IncidentsPage({searchParams}: {searchParams: Promise<Record<string, string | string[] | undefined>>}) {
  const locale = await getLocale();
  const t = getDictionary(locale).incidents;
  const filters = readIncidentFilters(await searchParams);
  const path = incidentPath(filters);
  return (
    <ProtectedFrame path={path}>
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <IncidentsView key={path} labels={t} locale={locale} initialFilters={filters} />
      </div>
    </ProtectedFrame>
  );
}
