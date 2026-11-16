import type { Metadata } from "next";

import { MlView } from "@/components/ml/ml-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).ml;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function MlPage() {
  const locale = await getLocale();
  const t = getDictionary(locale).ml;
  return (
    <ProtectedFrame path="/ml">
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <MlView labels={t} locale={locale} />
      </div>
    </ProtectedFrame>
  );
}
