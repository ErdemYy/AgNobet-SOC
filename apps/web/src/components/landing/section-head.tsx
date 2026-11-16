import type { CSSProperties, ReactNode } from "react";

/**
 * Editorial section head: an S.0x index and a label chip stacked beside the
 * first headline line on large screens (the headline wraps back under them),
 * stacked above it on small screens.
 */
export function SectionHead({
  index,
  label,
  title,
  lead,
  id,
  indent,
  children,
}: {
  index: string;
  label: string;
  title: string;
  lead?: string;
  id: string;
  indent?: string;
  children?: ReactNode;
}) {
  return (
    <div className="lp-reveal">
      <div className="lp-head" style={indent ? ({ "--lp-indent": indent } as CSSProperties) : undefined}>
        <div className="lp-head-label flex flex-wrap items-center gap-2 xl:flex-col xl:items-start xl:gap-1.5">
          <span className="lp-index">{index}</span>
          <span className="lp-chip">{label}</span>
        </div>
        <h2 id={id} className="lp-display lp-h2 max-w-[22ch]">
          {title}
        </h2>
      </div>
      {lead && <p className="lp-lead mt-8 max-w-2xl lg:mt-10">{lead}</p>}
      {children}
    </div>
  );
}
