import Link from "next/link";

import type { Dictionary } from "@/i18n/dictionaries/tr";

import { ArrowIcon, BrandMark, Glyph, type GlyphName, Wordmark } from "./brand";
import { SectionHead } from "./section-head";

type L = Dictionary["landing"];

/* ------------------------------------------------------------------ S.01 */

export function PlatformSection({ t }: { t: L["platform"] }) {
  return (
    <section id="platform" className="lp-section" aria-labelledby="platform-title">
      <div className="lp-container">
        <SectionHead id="platform-title" index={t.index} label={t.label} title={t.title} lead={t.lead} />

        <div className="lp-reveal relative mt-16 lg:mt-24" data-testid="architecture">
          {/* rail (desktop: horizontal, mobile: vertical) with a travelling pulse */}
          <div aria-hidden className="absolute top-0 bottom-0 left-[7px] w-px bg-line-strong lg:top-[7px] lg:right-0 lg:bottom-auto lg:left-0 lg:h-px lg:w-auto">
            <span className="lp-travel absolute inset-x-0 top-[-3px] hidden lg:block">
              <span className="block size-[7px] rounded-full bg-cyan shadow-[0_0_14px_var(--color-cyan)]" />
            </span>
          </div>
          <ol className="grid gap-10 lg:grid-cols-6 lg:gap-6">
            {t.layers.map((layer, i) => (
              <li key={layer.code} className="relative pl-9 lg:pt-12 lg:pl-0">
                <span
                  aria-hidden
                  className={`absolute top-1.5 left-0 size-[15px] rounded-full border lg:top-0 ${
                    i === t.layers.length - 1 ? "border-success bg-success/20" : "border-line-strong bg-black"
                  }`}
                />
                <p className="lp-mono text-[10px] text-cyan">{layer.code}</p>
                <h3 className="mt-3 font-display text-xl font-medium text-fg-strong lg:text-[22px]">{layer.name}</h3>
                <p className="mt-2 font-mono text-[12px] leading-relaxed text-fg/80">{layer.role}</p>
                <p className="mt-3 text-sm leading-relaxed text-muted">{layer.detail}</p>
              </li>
            ))}
          </ol>
        </div>
        <p className="lp-reveal mt-16 max-w-2xl border-l border-line-strong pl-4 font-mono text-xs leading-relaxed text-muted">{t.footnote}</p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ S.03 */

export function EvidenceSection({ t }: { t: L["evidence"] }) {
  return (
    <section id="kanit" className="lp-section" aria-labelledby="evidence-title">
      <div className="lp-container">
        <SectionHead id="evidence-title" index={t.index} label={t.label} title={t.title} lead={t.lead} />
        <ol className="mt-16 grid gap-px overflow-hidden rounded-md border border-line bg-line md:grid-cols-2 lg:mt-24 xl:grid-cols-4" data-testid="evidence-chain">
          {t.steps.map((s, i) => (
            <li key={s.code} className="lp-reveal relative flex flex-col bg-ink/95 p-6 sm:p-8">
              <div className="flex items-center justify-between">
                <span className="lp-mono text-[10px] text-muted">
                  {s.code} · {s.term}
                </span>
                {i < t.steps.length - 1 && (
                  <ArrowIcon className="size-4 rotate-90 text-cyan md:rotate-0" />
                )}
              </div>
              <h3 className="mt-10 font-display text-2xl font-medium text-fg-strong">{s.title}</h3>
              <p className="mt-3 text-sm leading-relaxed text-muted">{s.body}</p>
              <pre className="mt-auto pt-8 font-mono text-[12px] leading-6 text-fg/85">
                {s.fields.map((f) => (
                  <span key={f} className="block">
                    <span className="text-cyan">›</span> {f}
                  </span>
                ))}
              </pre>
            </li>
          ))}
        </ol>
        <div className="lp-reveal mt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="lp-mono text-[10px] text-muted">{t.schemaNote}</p>
          <p className="inline-flex items-center gap-2 font-mono text-xs text-warning">
            <span className="inline-block size-1.5 rounded-full bg-warning" aria-hidden />
            {t.noAction}
          </p>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ S.04 */

export function IntelSection({ t }: { t: L["intel"] }) {
  return (
    <section id="istihbarat" className="lp-section" aria-labelledby="intel-title">
      <div className="lp-container">
        <SectionHead id="intel-title" index={t.index} label={t.label} title={t.title} lead={t.lead} />
        <div className="mt-16 grid gap-12 lg:mt-24 lg:grid-cols-[1.1fr_1fr] lg:gap-20">
          <ul className="lp-reveal border-t border-line" data-testid="intel-sources">
            {t.sources.map((s, i) => {
              const active = i < 2;
              return (
                <li key={s.name} className="grid gap-2 border-b border-line py-6 sm:grid-cols-[1fr_auto] sm:items-baseline sm:gap-6">
                  <div>
                    <p className="font-display text-2xl text-fg-strong">{s.name}</p>
                    <p className="mt-1 text-sm text-muted">{s.kind}</p>
                  </div>
                  <p className={`inline-flex items-center gap-2 font-mono text-[11px] tracking-wide ${active ? "text-success" : "text-muted"}`}>
                    <span className={`inline-block size-1.5 rounded-full ${active ? "bg-success" : "border border-muted"}`} aria-hidden />
                    {s.state}
                  </p>
                </li>
              );
            })}
          </ul>
          <dl className="lp-reveal grid gap-x-10 gap-y-10 sm:grid-cols-2">
            {t.capabilities.map((c) => (
              <div key={c.k} className="border-t border-line pt-5">
                <dt className="lp-mono flex items-center gap-2 text-[10px] text-cyan">
                  <Glyph name="node" className="size-3.5" />
                  {c.k}
                </dt>
                <dd className="mt-3 text-[15px] leading-relaxed text-fg/85">{c.v}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ S.05 */

/** Verified global mean |SHAP| (top 5) from data/ml/models/flow-bro-2026.11.1/report.json. */
const SHAP_TOP = [
  { f: "resp_ip_bytes_per_s", v: 1.541 },
  { f: "service", v: 0.796 },
  { f: "mean_resp_pkt_bytes", v: 0.591 },
  { f: "resp_pkts", v: 0.501 },
  { f: "dst_port_class", v: 0.469 },
] as const;

export function MlSection({ t }: { t: L["ml"] }) {
  const max = SHAP_TOP[0].v;
  return (
    <section id="ml" className="lp-section" aria-labelledby="ml-title">
      <div className="lp-container">
        <SectionHead id="ml-title" index={t.index} label={t.label} title={t.title} lead={t.lead} />
        <p className="lp-reveal mt-8 inline-flex items-center gap-2 rounded-full border border-warning/40 px-3 py-1.5 font-mono text-[11px] tracking-wide text-warning" data-testid="ml-status">
          <span className="inline-block size-1.5 rounded-full bg-warning" aria-hidden />
          {t.status}
        </p>

        <div className="mt-16 grid gap-14 lg:mt-20 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] lg:gap-20">
          <div className="lp-reveal">
            <figure className="border-t border-line pt-6">
              <p className="font-display text-[clamp(4rem,10vw,8.5rem)] leading-none font-medium tracking-tight text-fg-strong">{t.metric.value}</p>
              <figcaption>
                <p className="lp-mono mt-3 text-cyan">{t.metric.name}</p>
                <p className="mt-4 max-w-md text-sm leading-relaxed text-muted">{t.metric.context}</p>
              </figcaption>
            </figure>
            <figure className="mt-14 border-t border-line pt-6" data-testid="shap-bars">
              <figcaption className="lp-mono text-[10px] text-fg/80">{t.shap.title}</figcaption>
              <ul className="mt-5 space-y-3">
                {SHAP_TOP.map((s) => (
                  <li key={s.f} className="grid grid-cols-[minmax(0,11rem)_1fr_3rem] items-center gap-3 font-mono text-[11px]">
                    <span className="truncate text-fg/80">{s.f}</span>
                    <span className="h-1.5 rounded-full bg-line">
                      <span className="block h-full rounded-full bg-gradient-to-r from-primary to-cyan" style={{ width: `${(s.v / max) * 100}%` }} />
                    </span>
                    <span className="text-right text-muted">{s.v.toFixed(2)}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-4 font-mono text-[10px] text-muted">{t.shap.caption}</p>
            </figure>
          </div>
          <dl className="lp-reveal border-t border-line">
            {t.items.map((it, i) => (
              <div key={it.k} className="grid gap-2 border-b border-line py-6 sm:grid-cols-[15rem_1fr] sm:gap-4">
                <dt className="flex items-baseline gap-5 font-display text-lg text-fg-strong">
                  <span className="lp-mono w-7 shrink-0 text-[10px] text-muted">{String(i + 1).padStart(2, "0")}</span>
                  {it.k}
                </dt>
                <dd className="text-sm leading-relaxed text-muted">{it.v}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ S.07 */

export function TrustSection({ t }: { t: L["trust"] }) {
  return (
    <section id="guven" className="lp-section" aria-labelledby="trust-title">
      <div className="lp-container">
        <SectionHead id="trust-title" index={t.index} label={t.label} title={t.title} lead={t.lead} />
        <div className="mt-16 grid gap-14 lg:mt-24 lg:grid-cols-[1.6fr_1fr] lg:gap-20">
          <div className="lp-reveal">
            <p className="lp-mono flex items-center gap-2 text-[10px] text-success">
              <Glyph name="check" className="size-3.5" />
              {t.implementedLabel}
            </p>
            <dl className="mt-5 grid border-t border-line sm:grid-cols-2 sm:gap-x-10" data-testid="trust-implemented">
              {t.implemented.map((it) => (
                <div key={it.k} className="border-b border-line py-5">
                  <dt className="font-display text-lg text-fg-strong">{it.k}</dt>
                  <dd className="mt-1.5 text-sm leading-relaxed text-muted">{it.v}</dd>
                </div>
              ))}
            </dl>
          </div>
          <div className="lp-reveal">
            <p className="lp-mono flex items-center gap-2 text-[10px] text-muted">
              <Glyph name="plus" className="size-3.5 rotate-45" />
              {t.plannedLabel}
            </p>
            <ul className="mt-5 border-t border-dashed border-line-strong" data-testid="trust-planned">
              {t.planned.map((p) => (
                <li key={p} className="border-b border-dashed border-line-strong py-4 text-[15px] text-muted">
                  {p}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ S.09 */

const FAQ_GLYPHS: GlyphName[] = ["node", "scan", "pulse", "shield", "dice", "check"];

export function FaqSection({ t }: { t: L["faq"] }) {
  return (
    <section id="sss" className="lp-section" aria-labelledby="faq-title">
      <div className="lp-container">
        <SectionHead id="faq-title" index={t.index} label={t.label} title={t.title} />
        <div className="lp-reveal mt-14 border-t border-line lg:mt-20" data-testid="faq">
          {t.items.map((it, i) => (
            <details key={it.q} className="lp-faq group border-b border-line">
              <summary className="lp-focus flex min-h-[72px] items-center gap-5 rounded-sm py-5">
                <Glyph name={FAQ_GLYPHS[i % FAQ_GLYPHS.length] ?? "node"} className="size-4 shrink-0 text-muted group-open:text-cyan" />
                <span className="flex-1">
                  <span className="block font-display text-lg text-fg-strong sm:text-xl">{it.q}</span>
                  <span className="lp-mono mt-1 block text-[10px] text-muted">{it.tag}</span>
                </span>
                <svg viewBox="0 0 16 16" className="lp-faq-chevron size-4 shrink-0 text-fg/70" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden>
                  <path d="M4 6l4 4 4-4" />
                </svg>
              </summary>
              <p className="max-w-3xl pb-7 pl-9 text-[15px] leading-relaxed text-muted">{it.a}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ S.10 */

export function FinaleSection({ t, primary, docsLabel }: { t: L["finale"]; primary: { href: string; label: string }; docsLabel: string }) {
  return (
    <section id="son" className="relative flex min-h-[86svh] items-end overflow-hidden border-t border-line" aria-labelledby="finale-title">
      <div className="lp-hero-shade absolute inset-0 -z-10" aria-hidden />
      <div className="lp-container pt-40 pb-20 lg:pb-28">
        <div className="lp-reveal flex flex-col gap-10 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <span className="lp-index">{t.index}</span>
            <h2 id="finale-title" className="lp-display lp-h1 mt-6 max-w-[14ch]">
              {t.title}
            </h2>
            <p className="lp-lead mt-6 max-w-xl">{t.lead}</p>
          </div>
          <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
            <Link href={primary.href} className="lp-btn lp-btn-primary" data-testid="finale-primary">
              {primary.label}
              <span className="lp-btn-arrow">
                <ArrowIcon />
              </span>
            </Link>
            <a href="#baslangic" className="lp-link">
              {docsLabel}
              <ArrowIcon className="size-3.5 -rotate-45" />
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ footer */

export function LandingFooter({ t, nav, version }: { t: L["footer"]; nav: L["nav"]; version: string }) {
  const product = [
    { href: "#platform", label: nav.platform },
    { href: "#tespit", label: nav.technologies },
    { href: "#kanit", label: nav.howItWorks },
    { href: "#guven", label: nav.security },
  ];
  return (
    <footer className="relative border-t border-line bg-black" data-testid="landing-footer">
      <div className="lp-reveal lp-container grid gap-12 py-16 md:grid-cols-[1.4fr_1fr_1fr_1fr] lg:py-20">
        <div>
          <div className="flex items-center gap-3">
            <BrandMark className="size-9" gradientId="agn-ftr" />
            <Wordmark className="text-2xl" />
          </div>
          <p className="mt-4 max-w-xs text-sm text-muted">{t.tagline}</p>
        </div>
        <nav aria-label={t.product}>
          <p className="lp-mono text-[10px] text-muted">{t.product}</p>
          <ul className="mt-4 space-y-1">
            {product.map((l) => (
              <li key={l.href}>
                <a href={l.href} className="lp-focus inline-flex min-h-9 items-center rounded-sm text-sm text-fg/85 hover:text-fg-strong">
                  {l.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <div>
          <p className="lp-mono text-[10px] text-muted">{t.docs}</p>
          <ul className="mt-4 space-y-2.5 font-mono text-[12px] text-fg/75">
            {t.docList.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </div>
        <div>
          <p className="lp-mono text-[10px] text-muted">{t.technologies}</p>
          <ul className="mt-4 space-y-2.5 text-sm text-fg/75">
            {t.techList.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </div>
      </div>
      <div className="border-t border-line">
        <div className="lp-container flex flex-col gap-4 py-6 font-mono text-[11px] text-muted md:flex-row md:items-center md:justify-between">
          <p>{t.status}</p>
          <div className="flex items-center gap-6">
            <span>
              © {new Date().getFullYear()} {t.rights} · {t.build} {version}
            </span>
            <a href="#icerik" className="lp-focus inline-flex min-h-9 items-center gap-1.5 rounded-sm hover:text-fg">
              {t.top}
              <ArrowIcon className="size-3 -rotate-90" />
            </a>
          </div>
        </div>
      </div>
    </footer>
  );
}
