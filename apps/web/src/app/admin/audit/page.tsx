import type { Metadata } from "next";

import { AuditView } from "@/components/admin/audit-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).admin.audit;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function AuditPage() {
  const t = getDictionary(await getLocale()).admin.audit;
  return (
    <ProtectedFrame path="/admin/audit" role="admin">
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <AuditView labels={t} />
      </div>
    </ProtectedFrame>
  );
}
