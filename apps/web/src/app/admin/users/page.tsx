import type { Metadata } from "next";

import { UsersView } from "@/components/admin/users-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).admin.users;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function UsersPage() {
  const t = getDictionary(await getLocale());
  return (
    <ProtectedFrame path="/admin/users" role="admin">
      <PageHeading eyebrowIndex={t.admin.users.eyebrow} eyebrow={t.admin.users.eyebrowLabel} title={t.admin.users.title} lead={t.admin.users.lead} />
      <div className="mt-10">
        <UsersView labels={t.admin.users} roleLabels={t.auth.roles} />
      </div>
    </ProtectedFrame>
  );
}
