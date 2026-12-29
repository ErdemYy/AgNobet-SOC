import type { Metadata } from "next";

import { MlView } from "@/components/ml/ml-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { aiNow } from "@/i18n/ai-now";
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
      {/* The Windows page answers its question in the first line, so its title is the question itself. */}
      <PageHeading title={process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1" ? aiNow[locale].title : t.title} {...(process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1" ? {} : { lead: t.lead })} />
      <div className="mt-6">
        <MlView key={initialModel} labels={t} locale={locale} initialModel={initialModel} />
      </div>
    </ProtectedFrame>
  );
}
