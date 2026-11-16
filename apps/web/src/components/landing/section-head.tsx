import type { ReactNode } from "react";

export type HeadVariant = "indent" | "split" | "center" | "stack";

/**
 * Headline with phrase-level line breaks: "|" in the copy ends a line at
 * every width; a segment that must wrap is balanced on its own. Only the
 * first line receives the editorial indent.
 */
export function Title({ text }: { text: string }) {
  const parts = text.split("|").map((p) => p.trim());
  return (
    <>
      {parts.map((p, i) => (
        <span key={p} className="lp-tl">
          {i > 0 && " "}
          {p}
        </span>
      ))}
    </>
  );
}

/**
 * Editorial section head. Variants vary the rhythm across S.01–S.10:
 * * `indent` — `S.0x` + chip beside an indented first line (>= 1280 px);
 * * `split`  — headline left, lead right, aligned to the headline's base;
 * * `center` — centred label, headline and lead;
 * * `stack`  — label above a full-width headline, lead offset below.
 */
export function SectionHead({
  index,
  label,
  title,
  lead,
  id,
  variant = "indent",
  children,
}: {
  index: string;
  label: string;
  title: string;
  lead?: string;
  id: string;
  variant?: HeadVariant;
  children?: ReactNode;
}) {
  const labels = (extra = "") => (
    <div className={`lp-head-label flex flex-wrap items-center gap-2 ${extra}`}>
      <span className="lp-index">{index}</span>
      <span className="lp-chip">{label}</span>
    </div>
  );

  if (variant === "split") {
    return (
      <div className="lp-reveal grid gap-8 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:items-end lg:gap-16">
        <div>
          {labels()}
          <h2 id={id} className="lp-display lp-h2 mt-6">
            <Title text={title} />
          </h2>
        </div>
        {lead && <p className="lp-lead max-w-xl border-l border-line-strong pl-5 lg:mb-2">{lead}</p>}
        {children}
      </div>
    );
  }

  if (variant === "center") {
    return (
      <div className="lp-reveal mx-auto flex max-w-4xl flex-col items-center text-center">
        {labels("justify-center")}
        <h2 id={id} className="lp-display lp-h2 mt-6">
          <Title text={title} />
        </h2>
        {lead && <p className="lp-lead mt-7 max-w-2xl text-balance">{lead}</p>}
        {children}
      </div>
    );
  }

  if (variant === "stack") {
    return (
      <div className="lp-reveal">
        {labels()}
        <h2 id={id} className="lp-display lp-h2 mt-6">
          <Title text={title} />
        </h2>
        {lead && <p className="lp-lead mt-8 max-w-2xl lg:ml-[33%]">{lead}</p>}
        {children}
      </div>
    );
  }

  return (
    <div className="lp-reveal">
      <div className="lp-head">
        {labels("xl:flex-col xl:items-start xl:gap-1.5")}
        <h2 id={id} className="lp-display lp-h2">
          <Title text={title} />
        </h2>
      </div>
      {lead && <p className="lp-lead mt-8 max-w-2xl lg:mt-10">{lead}</p>}
      {children}
    </div>
  );
}
