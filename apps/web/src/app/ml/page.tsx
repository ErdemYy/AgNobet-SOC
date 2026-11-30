import type { Metadata } from "next";

import { MlView } from "@/components/ml/ml-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";
import { isModelId } from "@/lib/ml";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).ml;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function MlPage({ searchParams }: { searchParams: Promise<{ model?: string }> }) {
  const locale = await getLocale();
  const t = getDictionary(locale).ml;
  const { model } = await searchParams;
  const initialModel = typeof model === "string" && isModelId(model) ? model : "";
  return (
    <ProtectedFrame path={initialModel ? `/ml?model=${encodeURIComponent(initialModel)}` : "/ml"}>
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <MlView key={initialModel} labels={t} locale={locale} initialModel={initialModel} />
      </div>
    </ProtectedFrame>
  );
}
