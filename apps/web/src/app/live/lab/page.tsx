import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { AttackLab } from "@/components/live-network/attack-lab";
import { SessionBar } from "@/components/live-network/session-bar";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { akisLabels } from "@/i18n/akis";
import { getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: `${akisLabels[await getLocale()].test.title} — AğNöbet` };
}

export default async function LabPage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  const t = akisLabels[locale].test;
  return <ProtectedFrame path="/live/lab"><PageHeading title={t.title} lead={t.lead} /><AttackLab locale={locale} /><SessionBar locale={locale} /></ProtectedFrame>;
}
