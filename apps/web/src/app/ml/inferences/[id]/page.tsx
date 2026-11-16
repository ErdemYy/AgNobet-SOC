import type { Metadata } from "next";

import { InferenceDetailView } from "@/components/ml/inference-detail-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).ml.inferenceDetail;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.pageLead };
}

export default async function InferenceDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const locale = await getLocale();
  const t = getDictionary(locale).ml;
  return (
    <ProtectedFrame path={`/ml/inferences/${encodeURIComponent(id)}`}>
      <PageHeading eyebrowIndex={t.inferenceDetail.eyebrow} eyebrow={t.inferenceDetail.eyebrowLabel} title={t.inferenceDetail.pageTitle} lead={t.inferenceDetail.pageLead} />
      <div className="mt-10">
        <InferenceDetailView id={id} labels={t} />
      </div>
    </ProtectedFrame>
  );
}
