import type { Metadata } from "next";

import { IncidentsView } from "@/components/incidents/incidents-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";
import { isUuid } from "@/lib/incidents";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).incidents;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function IncidentsPage({searchParams}: {searchParams: Promise<{signal?: string; status?: string}>}) {
  const locale = await getLocale();
  const t = getDictionary(locale).incidents;
  const params = await searchParams;
  const signal = isUuid(params.signal) ? params.signal : null;
  const status = params.status === "open" ? "open" : "";
  const query = new URLSearchParams();
  if (signal) query.set("signal", signal);
  if (status) query.set("status", status);
  const path = query.size ? `/incidents?${query}` : "/incidents";
  return (
    <ProtectedFrame path={path}>
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <IncidentsView key={path} labels={t} locale={locale} initialSignal={signal} initialStatus={status} />
      </div>
    </ProtectedFrame>
  );
}
