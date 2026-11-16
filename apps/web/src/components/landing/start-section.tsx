"use client";

import Link from "next/link";

import type { Dictionary } from "@/i18n/dictionaries/tr";

import { HealthProvider } from "../health/health-provider";
import { StatusPanel } from "../health/status-panel";
import { StatusPill } from "../health/status-pill";
import { ArrowIcon } from "./brand";
import { SectionHead } from "./section-head";

export function StartSection({
  t,
  status,
  locale,
  cta,
}: {
  t: Dictionary["landing"]["start"];
  status: Dictionary["status"];
  locale: string;
  cta: { href: string; label: string };
}) {
  return (
    <section id="baslangic" data-tone="void" className="lp-section" aria-labelledby="start-title">
      <div className="lp-container">
        <SectionHead id="start-title" index={t.index} label={t.label} title={t.title} lead={t.lead} />
        <div className="mt-16 grid gap-14 lg:mt-24 lg:grid-cols-[1.5fr_1fr] lg:gap-20">
          <ol className="lp-reveal border-t border-line" data-testid="start-paths">
            {t.paths.map((p, i) => (
              <li key={p.k} className="grid gap-4 border-b border-line py-8 sm:grid-cols-[3rem_1fr]">
                <span className="lp-mono text-[10px] text-muted">{String(i + 1).padStart(2, "0")}</span>
                <div>
                  <h3 className="font-display text-2xl text-fg-strong">{p.k}</h3>
                  <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">{p.v}</p>
                  {p.files.length > 0 ? (
                    <pre className="mt-5 overflow-x-auto rounded-md border border-line bg-black/60 px-4 py-3 font-mono text-[12px] leading-6 text-fg/85">
                      {p.files.map((f) => (
                        <span key={f} className="block">
                          <span className="text-cyan">$</span> {f}
                        </span>
                      ))}
                    </pre>
                  ) : (
                    <Link href={cta.href} className="lp-btn lp-btn-primary mt-5" data-testid="start-dashboard">
                      {cta.label}
                      <span className="lp-btn-arrow">
                        <ArrowIcon />
                      </span>
                    </Link>
                  )}
                </div>
              </li>
            ))}
          </ol>
          <div className="lp-reveal" id="durum">
            <HealthProvider>
              <div className="flex items-center justify-between gap-4">
                <p className="lp-mono text-[10px] text-muted">{t.liveStatus}</p>
                <StatusPill labels={status} />
              </div>
              <div className="mt-5">
                <StatusPanel labels={status} locale={locale} />
              </div>
            </HealthProvider>
          </div>
        </div>
      </div>
    </section>
  );
}
