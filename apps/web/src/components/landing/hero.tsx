import type { Dictionary } from "@/i18n/dictionaries/tr";

import { ArrowIcon } from "./brand";

type HeroLabels = Dictionary["landing"]["hero"];

/** Decorative orbit traces over the planet. Explicitly not data. Each orbit
 *  is a separate <svg> rotated by a CSS transform (composited, no layout). */
function OrbitTraces() {
  return (
    <div
      className="pointer-events-none absolute top-[6%] right-[-22%] hidden aspect-square w-[78vw] max-w-[1180px] opacity-70 md:block"
      aria-hidden
    >
      <svg viewBox="0 0 1000 1000" className="lp-orbit absolute inset-0 size-full">
        <ellipse cx="500" cy="500" rx="470" ry="150" fill="none" stroke="rgb(228 232 236 / 0.10)" strokeWidth="1" transform="rotate(-18 500 500)" />
        <circle cx="30" cy="500" r="3" fill="var(--color-cyan)" transform="rotate(-18 500 500)" />
      </svg>
      <svg viewBox="0 0 1000 1000" className="lp-orbit lp-orbit-reverse absolute inset-0 size-full">
        <ellipse cx="500" cy="500" rx="380" ry="96" fill="none" stroke="rgb(55 198 223 / 0.22)" strokeWidth="1" strokeDasharray="2 7" transform="rotate(-24 500 500)" />
        <circle cx="880" cy="500" r="2.5" fill="var(--color-fg-strong)" transform="rotate(-24 500 500)" />
      </svg>
      <span className="lp-blink absolute top-[44%] left-[61%] block size-[18px] -translate-1/2 rounded-full border border-cyan/50">
        <span className="absolute top-1/2 left-1/2 block size-1 -translate-1/2 rounded-full bg-fg-strong" />
      </span>
    </div>
  );
}

export function Hero({ t, delay }: { t: HeroLabels; /** seconds; the intro duration when it plays */ delay: number }) {
  const d = (s: number) => `${(delay + s).toFixed(2)}s`;
  return (
    <section className="relative isolate flex min-h-[100svh] flex-col justify-end overflow-hidden" aria-labelledby="hero-title">
      <div className="lp-hero-shade absolute inset-0 -z-10" aria-hidden />
      <OrbitTraces />
      <div className="lp-container relative pt-32 pb-10 sm:pb-14 lg:pb-16">
        <p className="lp-mono lp-rise flex items-center gap-2 text-fg/80" style={{ animationDelay: d(0.05) }}>
          <span className="inline-block size-1.5 rounded-full bg-success" aria-hidden />
          {t.kicker}
        </p>
        <h1 id="hero-title" className="lp-display lp-h1 mt-6 max-w-[15ch] sm:max-w-none">
          {t.titleLines.map((line, i) => (
            <span key={line} className="lp-line block" style={{ animationDelay: d(0.1 + i * 0.12) }}>
              {line}
            </span>
          ))}
        </h1>

        <div className="mt-8 grid gap-10 lg:mt-10 lg:grid-cols-[minmax(0,620px)_1fr] lg:items-end">
          <div className="lp-rise" style={{ animationDelay: d(0.5) }}>
            <p className="lp-lead flex max-w-xl gap-3">
              <span aria-hidden className="mt-[0.15em] font-mono text-cyan">
                +
              </span>
              <span>{t.lead}</span>
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-x-8 gap-y-3">
              <a href="#platform" className="lp-btn lp-btn-primary" data-testid="hero-primary">
                {t.primaryCta}
                <span className="lp-btn-arrow">
                  <ArrowIcon />
                </span>
              </a>
              <a href="#guven" className="lp-link" data-testid="hero-secondary">
                {t.secondaryCta}
                <ArrowIcon className="size-3.5 -rotate-45" />
              </a>
            </div>
          </div>

          <dl className="lp-rise hidden justify-self-end text-right lg:block" style={{ animationDelay: d(0.65) }}>
            {t.annotations.map((a) => (
              <div key={a.k} className="mb-3 last:mb-0">
                <dt className="lp-mono text-[10px] text-muted">{a.k}</dt>
                <dd className="mt-0.5 font-mono text-[13px] text-fg-strong">{a.v}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="mt-12 flex items-center justify-between gap-6 border-t border-line pt-4 text-[11px]">
          <p className="lp-mono text-[10px] text-muted">{t.visualNote}</p>
          <a href="#platform" className="lp-focus lp-mono hidden items-center gap-2 rounded-sm text-[10px] text-muted hover:text-fg max-lg:min-h-11 sm:inline-flex pointer-coarse:min-h-11">
            {t.scroll}
            <span className="lp-blink inline-block h-3 w-px bg-cyan" aria-hidden />
          </a>
        </div>
      </div>
    </section>
  );
}
