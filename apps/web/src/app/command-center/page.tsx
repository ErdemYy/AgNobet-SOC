import { CommandCenterView } from "@/components/command-center/command-center-view";
import { ProtectedFrame } from "@/components/shell/page-frame";
import { commandLabels } from "@/i18n/command-center";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata() {
  const t = commandLabels[await getLocale()].cc;
  return { title: `${t.title} · AğNöbet`, description: t.lead };
}

export default async function CommandCenterPage() {
  const locale = await getLocale();
  const history = getDictionary(locale).incidents.history as Record<string, string>;
  return <ProtectedFrame path="/command-center"><CommandCenterView locale={locale} incidentHistory={history} /></ProtectedFrame>;
}
