"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useState } from "react";

import type { Locale } from "@/i18n/config";

import { StatusPill, type StatusLabels } from "../health/status-pill";
import { Logo } from "./logo";
import { LanguageSwitcher } from "./language-switcher";

export interface HeaderLabels {
  nav: { label: string; platform: string; status: string; roadmap: string; telemetry: string; openMenu: string; closeMenu: string };
  language: { label: string } & Record<Locale, string>;
  status: StatusLabels;
}

export function SiteHeader({ labels, locale }: { labels: HeaderLabels; locale: Locale }) {
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const pathname = usePathname();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const links = [
    { href: "/#platform", label: labels.nav.platform },
    { href: "/#durum", label: labels.nav.status },
    { href: "/#yol-haritasi", label: labels.nav.roadmap },
    { href: "/telemetry", label: labels.nav.telemetry },
  ];

  return (
    <header className="fixed inset-x-0 top-0 z-50 border-b border-line bg-bg/70 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Link href="/" className="shrink-0" aria-label="AğNöbet">
          <Logo />
        </Link>

        <nav aria-label={labels.nav.label} className="hidden md:block">
          <ul className="flex items-center gap-8 text-sm text-muted">
            {links.map((l) => (
              <li key={l.href}>
                <Link href={l.href} aria-current={l.href === pathname ? "page" : undefined} className="transition-colors hover:text-fg aria-[current=page]:text-fg">
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <div className="flex items-center gap-2 sm:gap-3">
          <StatusPill labels={labels.status} />
          <div className="hidden sm:block">
            <LanguageSwitcher current={locale} labels={labels.language} />
          </div>
          <button
            type="button"
            className="inline-flex size-9 items-center justify-center rounded-md border border-line text-fg md:hidden"
            aria-expanded={open}
            aria-controls={menuId}
            aria-label={open ? labels.nav.closeMenu : labels.nav.openMenu}
            onClick={() => setOpen((v) => !v)}
          >
            <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden>
              {open ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 8h16M4 16h16" />}
            </svg>
          </button>
        </div>
      </div>

      <div id={menuId} hidden={!open} className="border-t border-line bg-bg md:hidden">
        <nav aria-label={labels.nav.label} className="px-4 py-4">
          <ul className="flex flex-col gap-1">
            {links.map((l) => (
              <li key={l.href}>
                <Link
                  href={l.href}
                  onClick={() => setOpen(false)}
                  className="block rounded-md px-2 py-3 text-base text-fg hover:bg-surface"
                >
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
          <div className="mt-4 border-t border-line pt-4 sm:hidden">
            <LanguageSwitcher current={locale} labels={labels.language} />
          </div>
        </nav>
      </div>
    </header>
  );
}
