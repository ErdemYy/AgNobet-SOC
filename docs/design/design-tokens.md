# Design tokens

## Authenticated SOC workspace (Phase 4B)

`apps/web/src/app/soc.css` overrides tokens only within `.soc-app`:
background `#07090E`, sidebar `#0A0D14`, surfaces `#0E121B` / `#121825`,
muted `#9BA8BD`, blue `#5B78FF`, radius 10 px. Semantic danger/warning/success
tokens are retained; severity always includes a translated text label.

Sidebar: 248 px at ≥1024 px, modal panel below. Topbar: 64 px. Workspace:
max 1680 px, gutters 32 / 20 / 16 px. Headings: Outfit 500, 26–36 px;
body UI 12–13 px, mono labels 9–11 px. Tables become labelled records when
the **content container** is ≤800 px. `soc-overlay` gives portal dialogs the
same dark surfaces. Motion uses a short 180 ms dialog entrance and existing
global reduced-motion suppression; no continuous operational animation.

Shared SOC primitives: `MetricCard`, `Distribution` (native meters),
`CopyValue`, `HelpTip`, `SeverityMarker`, existing `DataTable`/fields/
`Dialog`/`Notice`. See [ADR-010](../adr/ADR-010-soc-design-system.md).

## Original shared and landing tokens

Source of truth: `apps/web/src/app/globals.css` (`@theme` block, Tailwind v4).
Each token becomes a utility, e.g. `bg-surface`, `text-muted`, `border-line`,
`font-display`.

## Colour

| Token | Value | Use | Contrast on `#000` |
|---|---|---|---|
| `--color-bg` | `#000000` | Page background | — |
| `--color-surface` | `#151515` | Main surface / cards | — |
| `--color-surface-2` | `#1b1b1b` | Raised surface, card gradient top | — |
| `--color-fg` | `#e4e8ec` | Primary text | 17.1 : 1 |
| `--color-muted` | `#9a9aa6` | Secondary text | 7.5 : 1 |
| `--color-primary` | `#5b78ff` | Brand, links, focus ring | 5.6 : 1 |
| `--color-cyan` | `#3a9bff` | Accent, gradients | 7.3 : 1 |
| `--color-violet` | `#9b54ff` | Accent, gradients | 5.1 : 1 |
| `--color-success` | `#37e0a6` | Healthy / connected | 12.4 : 1 |
| `--color-danger` | `#ff6b81` | Errors / disconnected | 7.7 : 1 |
| `--color-warning` | `#ffc062` | Degraded (**addition** to the brief, needed for a 3-state health model) | 13.0 : 1 |
| `--color-line` | `rgb(228 232 236 / .09)` | Hairline borders, dividers | — |
| `--color-line-strong` | `rgb(228 232 236 / .2)` | Hover borders, ghost buttons | — |

Contrast ratios are computed with the WCAG 2.x relative-luminance formula and all text tokens
meet AA for normal text on black.

## Typography

| Token | Family | Use |
|---|---|---|
| `--font-sans` | Poppins 300–600 | Body copy, UI |
| `--font-display` | Outfit 400–700 | Headings, wordmark |
| `--font-mono` | JetBrains Mono 400–500 | Section indices, technical labels, status |

Loaded with `next/font/google` (self-hosted at build time, `display: swap`,
`latin` + `latin-ext` for Turkish glyphs ğ ü ş ı ö ç İ).

Scale in use: hero `clamp(2.6rem, 9vw, 6.5rem)` / leading 0.98 / tracking −0.03em;
section titles 30 → 36 → 44 px; body 16–18 px; labels 11 px uppercase, tracking 0.18em.

## Shape, motion, layout

| Token | Value |
|---|---|
| `--radius-card` | 14px |
| `--ease-out-expo` | `cubic-bezier(0.16, 1, 0.3, 1)` |
| `--animate-rise` | 0.9s rise-in, staggered by `animation-delay` |
| Container | `max-w-7xl` (1280px), gutters 16 / 24 / 32 px |
| Section padding | 96px mobile, 128px ≥ 640px |
| Header | fixed, 64px, translucent black + backdrop blur |

All animation is disabled under `prefers-reduced-motion: reduce`.

## Landing design system (Phase 4A, ADR-009)

Public landing page only (`src/app/landing.css`); the application keeps the
tokens above.

| Token / class | Value |
|---|---|
| `--color-ink` | `#080A10` (deep panel surface) |
| `--color-fg-strong` | `#F2F3F8` (display text) |
| `.lp-container` | max 1440 px, gutter `clamp(1.25rem, 4vw, 4rem)` |
| `.lp-section` | block padding `clamp(4.5rem, 8.5vw, 7.5rem)`, hairline top border |
| `.lp-h1` | Outfit 500, `clamp(2.55rem, 7.4vw, 7.4rem)`, line-height 1.02, −0.035 em, uppercase |
| `.lp-h2` | Outfit 500, `clamp(1.85rem, 4.3vw, 4.1rem)`, line-height 1.06 |
| `.lp-lead` | `clamp(1rem, 0.55vw + 0.82rem, 1.18rem)`, line-height 1.65, 74 % fg |
| `.lp-mono` | JetBrains Mono 11 px, 0.14 em, uppercase |
| `.lp-index` / `.lp-chip` | `S.0x` outlined pill / filled mono label chip |
| `.lp-head` | label column beside the first headline line (≥ 1280 px, `text-indent` 14 rem), stacked above below |
| `.lp-btn-primary` | white pill, 44 px min height, black arrow disc (rotates on hover) |
| `.lp-link` | mono uppercase underlined link, 44 px min height |
| Focus | 2 px cyan outline, 3 px offset |
| Section tones | `[data-tone=stage]` transparent · `[data-tone=void]` `#000` · `[data-tone=ink]` `#05070C` + 72 px grid (4 % line, radial mask); `[data-fade]` 12 rem edge blend |
| `.lp-tl` | headline segment (`\|` in copy), block at every width, `text-wrap: balance` |
| `.lp-h-finale` | `clamp(2.5rem, 6.2vw, 6rem)`, line-height 1.02 |
| `.lp-strip-fade` | trailing-edge mask on horizontal chip strips (< 1024 px) |
| Motion | `lp-drift`/`lp-dim` (scroll timeline), `lp-reveal` (view timeline), `lp-line` (mask wipe), `lp-flow`, `lp-blink`, `lp-travel`, `lp-breathe` — all off under reduced motion |

## Component foundations (Phase 0)

* `.card-surface` — gradient surface with hairline border.
* `.section-index` — `S.0x / Label` mono eyebrow.
* `.grid-backdrop` — masked 64px grid.
* `.text-gradient` — fg → cyan → violet text fill.
* `Logo`, `StatusPill`, `StatusPanel`, `LanguageSwitcher`, `SiteHeader`, `OrbitalField`.
