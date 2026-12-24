import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { getDictionary, getLocale } from "@/i18n/server";

// Fonts are self-hosted (./fonts.css): the build and the Windows SOC never fetch from the network.
import "./fonts.css";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  const dict = getDictionary(await getLocale());
  return {
    title: dict.meta.title,
    description: dict.meta.description,
    applicationName: "AğNöbet",
    robots: { index: false, follow: false },
  };
}

export const viewport: Viewport = {
  themeColor: "#070c14",
  colorScheme: "dark",
  width: "device-width",
  initialScale: 1,
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const locale = await getLocale();
  return (
    <html lang={locale}>
      <body className="min-h-dvh">{children}</body>
    </html>
  );
}
