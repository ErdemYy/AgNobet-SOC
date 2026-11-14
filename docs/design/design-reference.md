# Design reference study — dark-moon.org

## How the reference was inspected (and its limits)

* **Date:** 2026-11-14.
* **Method:** the live page HTML (`https://www.dark-moon.org/`, ~420 KB) and its
  eight linked production stylesheets (~550 KB) were fetched over HTTPS and
  analysed statically (structure, CSS custom properties, font families, colour
  frequency, keyframe names, media queries). A text summary of the rendered
  page was also obtained.
* **Not done:** the page was **not** rendered in an interactive browser in this
  phase, so scroll-driven animation timing, WebGL behaviour, hover micro-states
  and real mobile layout were *inferred from CSS*, not observed. A visual
  browser review is required at the start of the landing-page phase.
* No assets, copy, logos or code were copied. AğNöbet uses original branding,
  text, SVG artwork and independently written CSS.

## Findings

### Structure and rhythm

* Next.js application; long single-page marketing layout.
* Sections are **numbered `S.01` … `S.08`** (Platform, Agents, Remediation,
  Trust, Pricing, FAQ, Get started, Next steps). The numbering is a strong
  technical-editorial device → adopted as AğNöbet section indices (`S.01 /
  Mimari`).
* Header: wordmark left; primary menu (4 items, mega-menu entry animation
  `dmMegaIn`); secondary links; language toggle (en/fr); two CTAs right.
* Footer: multi-column link groups + legal line.

### Hero

* Large headline, short technical sub-line with concrete numbers, dual CTA
  (primary solid, secondary ghost), followed by a 3D orbital attack-surface
  visual (WebGL / WebXR-capable per site copy).
* Ambient effects suggested by keyframes: `aurora-a/b/c`, `grid-flow`,
  `dm-filmgrain`, `glow-pulse`, `beam`, `metal-rim-shimmer`, `edHalo`.

### Typography

* Families referenced in CSS: Google Sans (UI/body), Google Sans Code + a mono
  stack for technical labels, Poppins in places, and a dedicated editorial
  title variable (`--ed-title`).
* Pattern: large display headings, small uppercase monospace labels with wide
  tracking, comfortable body copy.

### Colour

* Near-black backgrounds (`#03050b`, `#05070f`, `#080a11`, `#0b0c0e`), very
  light cool foregrounds (`#dceaf4`, `#dfe6ef`, `#e4e8ec`), blue accents
  (`#87bfff`, `#9fcbff`, `#0a2472`, `#3b26cc`), a soft red for errors
  (`#ff6b70`). Overall: cool, low-saturation surfaces with luminous blue/violet
  accents.

### Components and motion

* Cards with thin low-contrast borders, subtle gradients, animated border
  trails (`dmBorderTrail`), marquee strips, rise-in reveals (`dm-rise`),
  accordion FAQ.
* Breakpoints observed: 359/360, 479/480, 700, 768, 900, 1000, 1023/1024, 1920.

## What AğNöbet adopts (independently implemented)

| Idea | AğNöbet implementation (Phase 0) |
|---|---|
| Numbered sections | `S.01 / S.02 / S.03` section indices in JetBrains Mono |
| Black canvas, thin borders | `--color-bg #000`, `--color-line` 9% white |
| Display + mono pairing | Outfit (display), Poppins (body), JetBrains Mono (labels) |
| Orbital hero visual | Original SVG orbit field (decorative, `aria-hidden`); 3D map later with R3F |
| Rise-in reveals | `animate-rise` keyframe, staggered; disabled under `prefers-reduced-motion` |
| Grid ambience | Masked CSS grid backdrop |

## Deferred to the landing-page phase

Full-screen cinematic hero with WebGL planet, GSAP scroll choreography, mega
menu, marquee, border-trail cards, pricing/FAQ patterns, film grain, and an
interactive visual review against the reference at 375/768/1440/1920.
