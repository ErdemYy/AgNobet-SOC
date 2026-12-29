import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { DevicesView } from "@/components/devices/devices-view";
import { SessionBar } from "@/components/live-network/session-bar";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { akisLabels } from "@/i18n/akis";
import { getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: `${akisLabels[await getLocale()].devices.title} — AğNöbet` };
}

export default async function DevicesPage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  const t = akisLabels[locale].devices;
  return <ProtectedFrame path="/devices"><PageHeading title={t.title} lead={t.lead} /><DevicesView locale={locale} /><SessionBar locale={locale} /></ProtectedFrame>;
}
