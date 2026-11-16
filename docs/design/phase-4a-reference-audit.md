# Phase 4A — Reference audit: dark-moon.org

## Method and limits

* **Date:** 2026-11-16.
* **Method:** live inspection in a real browser — installed Google Chrome
  driven by Playwright (headless), desktop 1440×900 and mobile 375×812
  (mobile user agent, touch). Captured: loader frames at 150 / 500 / 1000 /
  1800 / 2800 / 4000 ms, the settled hero, one frame per viewport height while
  scrolling (24 desktop, 16 mobile), navigation hover, the mobile menu at
  120 / 350 / 900 ms after opening. Computed styles were read from the DOM
  (fonts, sizes, letter-spacing, header position/background, canvases, video,
  section ids and heights, count of `prefers-reduced-motion` rules).
* **What this does and does not show.** Frame captures show *states* of the
  motion, not its easing curves; scroll-scrubbed animation was sampled at
  ~900 ms intervals. WebGL content was observed as rendered frames only; no
  shader or source code was inspected. The earlier 2026-11-14 study
  ([design-reference.md](design-reference.md)) was static (HTML/CSS only).
* **Assets.** The screenshots were kept in a local scratch directory and are
  **not** committed: they contain the reference's proprietary logo, artwork
  and copy. Nothing from the reference — images, models, text, code — is used
  in AğNöbet.

## Measured facts

| Item | Observation |
|---|---|
| Document height | 22 447 px desktop, 13 700 px mobile |
| Background | `#000` body; content over a fixed full-viewport canvas |
| Canvases | desktop: fixed full-screen canvas (`pointer-events-none fixed inset-0`), a 1188×764 canvas, a full-screen VR canvas; mobile: fixed canvas + VR canvas. No `<video>` |
| Header | `position: fixed`, transparent over the hero (103 px tall), 80 px after scroll with a solid black bar; on mobile it slides up out of view while scrolling down |
| Section headings | desktop 48 px, weight 500, letter-spacing −0.48 px, line-height 1.0; mobile 25–31 px, uppercase variants |
| Mobile DOM | a **separate** mobile section set (`m-platform`, `m-agents`, …) — mobile is designed, not compressed |
| Reduced motion | 50 `prefers-reduced-motion` rules in the stylesheets |
| Fonts | a geometric sans for titles/UI, Poppins in places, a monospace for labels |

## Section-by-section

| Section | Reference behaviour (observed) | AğNöbet adaptation | Implementation | Original assets | Limits |
|---|---|---|---|---|---|
| Loader | Black screen, centred logo lock-up, thin bottom progress line; still visible at 1.8 s, gone by ~2.8 s | Same pacing idea, shorter: ~1 s + 0.55 s fade, no percentage | Server-rendered, CSS-only; `pointer-events: none`, `aria-hidden`; cookie skips it for the session | AğNöbet orbit mark + wordmark | Timing chosen, not copied; no network-progress claim |
| Hero | Photographic planet, lower right, thin electric-blue atmospheric rim, sparse stars; huge uppercase headline bottom-left, `+` sub-line, mono links bottom-right | "Network planet": dark sphere with node lights and a faint graticule, blue/violet limb; same bottom-left editorial composition; mono technical annotations (engines, detectors, status) | Procedurally rendered WebP (no WebGL); CSS orbit traces; mask-wipe line reveal | `scripts/render_landing_assets.py` output (seeded, original) | No 3D camera; decorative only, labelled "Görsel temsil" |
| Scroll story | Pinned scroll-scrubbed 3D: planet rotates, a 3D headset flies in, then product UI floats in space over the planet | Planet stays as a fixed page-wide stage whose framing drifts and dims under content, returns for the finale | CSS scroll-driven animation (`animation-timeline: scroll(root)`) on one composited layer | same planet | No 3D models; Firefox without scroll timelines gets a static stage + section shades |
| Header / nav | Logo, 4 primary links, white pill CTA with arrow, icon, hamburger; mega-menu entrance | Logo, 5 in-page links, language switch, white pill CTA (`Giriş Yap` / `Panele Git` by real session) | Client island; transparent → solid via scroll timeline; active section by IntersectionObserver | — | No mega-menu (no sub-pages exist) |
| Mobile menu | Full-screen black overlay, 30 px items with chevrons, divider, primary CTA, muted secondary, language toggle; body scroll locked; focus on "Close menu" | Same structure with AğNöbet items; focus trap; Escape; focus returns to toggle | `role="dialog"` + `aria-modal`, rendered outside the header | — | — |
| Section labels | `S.01` outlined pill + mono chip; headline's first line indented beside them, later lines wrap back to full width | Same editorial device (S.01–S.10) | `.lp-head`: absolute label column + `text-indent` (≥ 1280 px), stacked above below | — | — |
| Feature panels | Four step panels with pixel-art icons, right-aligned `01 · TITLE` mono labels, product mock content | Evidence chain (4 steps) with real field names; detector explorer instead of identical cards | Grid with 1 px gaps; tablist island | Original 5×5 dot-matrix glyphs | Mock content replaced by real schema names |
| Orbital map | Constellation of integration nodes around a centre logo over the planet | Not reproduced (Phase 4C will build a real-data orbital map) | — | — | Out of scope by design |
| Video cards | Carousel of video cards with play icons | Real screenshots of AğNöbet modules in a browser frame | Tabbed preview, `next/image` | Screenshots of our own app (laboratory data) | — |
| FAQ | Rows with pixel glyph, question, mono category tag, chevron, hairline separators | Same row anatomy, truthful answers | Native `<details>`; height transition where `interpolate-size` exists | Original glyphs | — |
| Final CTA | Planet returns full-bleed; large headline bottom-left | Same idea: "TEHDİTLERİ GÖRÜNÜR KILIN." over the planet | Stage dim lifts at the end of the scroll timeline | — | — |
| Footer | Multi-column links, legal line | Product anchors, documentation paths, technologies, honest status line | Server component | — | No legal entities or certifications claimed |

## What was deliberately not adopted

Pricing, managed-service offers, customer logos, testimonials, client-space
login, GitHub stars, VR mode and 3D product models — AğNöbet has no such
offerings or assets, and inventing them would be false product claims.
