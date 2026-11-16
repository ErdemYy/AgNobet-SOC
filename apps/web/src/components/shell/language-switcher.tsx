"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";

import { setLocale } from "@/i18n/actions";
import { LOCALES, type Locale } from "@/i18n/config";

export function LanguageSwitcher({
  current,
  labels,
}: {
  current: Locale;
  labels: { label: string } & Record<Locale, string>;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  return (
    <div role="group" aria-label={labels.label} className="inline-flex rounded-full border border-line p-0.5 font-mono text-[11px]">
      {LOCALES.map((loc) => {
        const active = loc === current;
        return (
          <button
            key={loc}
            type="button"
            lang={loc}
            aria-pressed={active}
            aria-label={`${labels[loc]} (${loc.toUpperCase()})`}
            disabled={pending}
            onClick={() => {
              if (active) return;
              startTransition(async () => {
                await setLocale(loc);
                router.refresh();
              });
            }}
            className={`rounded-full px-2.5 py-1 uppercase tracking-wider transition-colors ${
              active ? "bg-fg text-bg" : "text-muted hover:text-fg"
            }`}
          >
            {loc}
          </button>
        );
      })}
    </div>
  );
}
