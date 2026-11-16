/**
 * Fixed, page-wide planet backdrop (decorative). The artwork is original and
 * procedurally rendered (scripts/render_landing_assets.py). Framing and the
 * dimming between sections are CSS scroll-driven animations (landing.css);
 * nothing here runs JavaScript or WebGL.
 */
export function PlanetStage() {
  return (
    <div className="lp-stage" aria-hidden data-testid="planet-stage">
      <picture>
        <source media="(max-width: 767px)" srcSet="/landing/hero-planet-mobile-540.webp 540w, /landing/hero-planet-mobile-1080.webp 1080w" sizes="108vw" />
        <source srcSet="/landing/hero-planet-1200.webp 1200w, /landing/hero-planet-1800.webp 1800w, /landing/hero-planet-2400.webp 2400w" sizes="108vw" />
        <img
          src="/landing/hero-planet-2400.webp"
          alt=""
          width={2400}
          height={1350}
          fetchPriority="high"
          decoding="async"
          className="lp-stage-img"
        />
      </picture>
      <div className="lp-stage-atmo" />
      <div className="lp-stage-dim" />
    </div>
  );
}
