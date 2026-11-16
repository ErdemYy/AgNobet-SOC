# Phase 4A — Visual QA report

* Date: 2026-11-16 · Build: Next.js production build (`next build` + `next start`)
  served against the isolated `agnobet_test` database
* Browser: installed Google Chrome (Playwright, headless), viewports 375×812
  (mobile, touch), 768×1024 (touch), 1024×768, 1440×900, 1920×1080, plus a
  1440×900 `prefers-reduced-motion: reduce` context
* Reference: [phase-4a-reference-audit.md](../design/phase-4a-reference-audit.md)
* **Visual acceptance is the user's decision; this report does not accept the design.**

## Screenshots (committed, ours only)

`docs/reports/phase-4a-screens/` — WebP, 22 files, ~600 KiB:

| Viewport | Files |
|---|---|
| 1440 | `1440-preloader`, `1440-hero`, `1440-s01-platform`, `1440-s02-detection`, `1440-s03-evidence`, `1440-s04-intel`, `1440-s05-ml`, `1440-s06-preview`, `1440-s07-trust`, `1440-s08-start`, `1440-s10-finale`, `1440-footer`, `1440-reduced-motion-hero` |
| 1920 | `1920-hero` |
| 1024 | `1024-hero`, `1024-s02-detection` |
| 768 | `768-hero`, `768-menu` |
| 375 | `375-hero`, `375-menu`, `375-detector-panel`, `375-ml` |

Full-page captures from the e2e run land in `apps/web/test-results/screens/`
(git-ignored). Reference screenshots were taken but are **not** committed
(third-party copyrighted material).

## Measured checks (final build)

| Check | 375 | 768 | 1024 | 1440 | 1920 |
|---|---|---|---|---|---|
| Horizontal overflow (px) | 0 | 0 | 0 | 0 | 0 |
| Console / page errors | 0 | 0 | 0 | 0 | 0 |
| h1 font size | 40.8 px | 56.8 px | 75.8 px | 106.6 px | 118.4 px |
| Preloader gone after load | yes | yes | yes | yes | yes |
| Mobile menu: focus → "Menüyü kapat", scroll locked, Escape returns focus | yes | yes | — | — | — |

Reduced motion: stage animation `none`, every `.lp-reveal` animation `none`
and opacity 1, no mask on headline lines, preloader hidden immediately.

## Section-by-section comparison with the reference (design principles)

| Section | Reference principle | AğNöbet result | Assessment |
|---|---|---|---|
| Loader | Centred lock-up + thin line, ~2.5 s | Lock-up + line, ~1.5 s, CSS-only, once per session | Comparable restraint, shorter by design |
| Hero | Planet rim lower right, huge uppercase headline lower left, mono side links | Same composition with original network planet; annotations are real facts (engine versions, detector count, build status) | Strongest section; planet is calmer (no photographic craters) |
| Header | Transparent → solid, pill CTA | Same behaviour (scroll timeline), session-aware CTA, active-section underline | Comparable |
| Section heads | `S.0x` pill + chip beside an indented headline | Same device (≥ 1280 px), stacked below | Comparable |
| Content panels | Mixed: product mock-ups, step panels, constellation | Architecture rail, detector explorer, evidence chain, ledger lists, metric + SHAP bars | Less 3D spectacle, more information density |
| Scroll story | Pinned 3D sequence (headset, floating UI) | Stage drift + dim, section entrances | **Weaker** — no 3D set piece (deliberate: no WebGL in 4A) |
| FAQ | Glyph · question · mono tag · chevron rows | Same anatomy, native `<details>` | Comparable |
| Finale | Planet returns behind a large headline | Same | Comparable |
| Mobile | Separately designed mobile layout | Same components re-composed (stacked heads, scrollable chip tabs, full-screen menu) | Good; not a separate DOM |

## Issues found during QA and fixed

| # | Issue | Fix |
|---|---|---|
| 1 | Turkish uppercase diacritics (Ö/Ü dots, Ğ breve, İ dot) collided between headline lines at line-height 0.92/0.98 | line-height 1.02 (h1) / 1.06 (h2) |
| 2 | `S.0x` pill centred above the chip — Tailwind `items-center` (utilities layer) overrode the component rule | alignment moved to responsive utilities |
| 3 | Mobile menu overlay invisible: the header's `backdrop-filter` (scroll-timeline animation) became the containing block of the `position: fixed` dialog, clipping it to 72 px | dialog rendered as a sibling of `<header>`; e2e asserts ≥ 800 px height |
| 4 | Planet band visible above the footer: the footer itself was the reveal target (translateY 32 px) | reveal applied to footer content only |
| 5 | Active nav stayed on "Nasıl Çalışır" through S.04–S.06 | active = the target section containing the reading band, else none |
| 6 | "Henüz yok" items struck through (read as "cancelled") | plain muted text |
| 7 | At 1024 px the label chip overlapped the second headline line | beside-the-headline layout only ≥ 1280 px |
| 8 | Section rhythm too sparse (~336 px padding) | `clamp(4.5rem, 8.5vw, 7.5rem)` |
| 9 | Uneven manual headline indents | one 14 rem editorial indent; EN label shortened |
| 10 | `/favicon.ico` 404 (pre-existing) | original `app/icon.svg` |
| 11 | Lighthouse a11y: `role="tabpanel"` on `<figure>`, stray `<span>` in a `<dl>`, language buttons' names not containing visible text (shared component) | tabpanel wrapper, number inside `<dt>`, names "Türkçe (TR)" / "English (EN)" |
| 12 | Hero lines faded from opacity 0 → late LCP | mask-wipe reveal (observed LCP 0.17–0.19 s) |
| 13 | Idle main thread ~14–23 % busy (721 layouts / 5 s): `left` animation, rotating SVG `<g>`, SVG blink, blend mode | compositor-only transforms on HTML-level elements → 60–105 ms / 5 s, 0–1 layouts |

## Remaining visual deficiencies (honest list)

* No 3D set piece: the reference's pinned WebGL sequence (rotating planet,
  flying product model) has no equivalent; the stage only drifts and dims.
* The planet surface is calm and soft at 1920 px; it lacks the reference's
  photographic micro-detail.
* Firefox (no scroll timelines yet) shows a static stage and no section
  entrances — correct but less cinematic.
* The preview screenshots show an `E2E Admin` display name in the app header
  (random e2e account used for capture).
* Pre-existing, outside 4A scope: at 1440 px the **authenticated** app header
  wraps "Makine Öğrenmesi", "Denetim kaydı" and "Çıkış yap" onto two lines
  (visible in the preview screenshots).
* Mobile is a re-composition of the desktop components, not a separately
  authored mobile DOM like the reference.

## Browser limitations of this QA

Headless Chrome only (no Safari/Firefox engines installed); motion judged from
frame captures, not from video; no physical device testing; colour
perception from 8-bit screenshots.

---

## Visual polish pass (2026-11-16, after user review of `3a634c9`)

Scope: refinement only — hero, planet horizon, typography, navigation, colour
identity, localisation and interactions were kept. Screens: **before** =
`docs/reports/phase-4a-screens/*.webp` (commit `3a634c9`); **after** =
`docs/reports/phase-4a-screens/polish/*.webp` (TR at 375/768/1024/1440/1920,
EN at 375/1440, preloader frames at 250/600/950 ms).

### Before → after

| # | Request | Before (`3a634c9`) | After | After screens |
|---|---|---|---|---|
| 1 | Less repetition S.01–S.10 | Every intermediate section over the same dimmed planet, same indented head | **Section tones**: `stage` (planet visible: hero, S.01, S.06, finale) · `void` (black negative space: S.02, S.04, S.05, S.08, S.09) · `ink` (blueprint grid: S.03, S.07); soft edge fades into planet-visible neighbours; S.05 has a restrained violet/cyan light field. **Head variants**: indent (S.01, S.08, S.09), stack (S.02, S.05), split headline/lead (S.03, S.04, S.07), centred (S.06, finale) | `tr-1440-02-tespit-0`, `tr-1440-03-kanit-0`, `tr-1440-04-istihbarat-0`, `tr-1440-05-ml-0`, `tr-1440-07-guven-0` |
| 2 | S.01 readability | Six equal columns on one rail; small type, no grouping | Real topology in **four stages** (Motorlar → Hat → Analiz → Karar; parallel engines and parallel analytics shown as such). Desktop: 4 columns, connectors with a pulse, card rows aligned; tablet: 2 × 2; mobile: rail grouped by stage. Node names 22–24 px | `tr-1440-01-platform-1`, `tr-1024-01-platform-1`, `tr-768-01-platform-1`, `tr-375-01-platform-1`, `en-375-01-platform-0` |
| 3 | Long Turkish headings | S.04 "BAĞLAM," alone beside the label; S.10 at hero size, 975 px wide | Phrase-level line breaks at every width (`\|` in the copy), each segment balanced; S.04 → "BAĞLAM, / KAYNAĞIYLA GELİR." in a split head; S.10 centred, `clamp(2.5rem, 6.2vw, 6rem)` (89 px at 1440 vs 107 px). Rendered lines verified programmatically for TR (375/768) and EN (375/1440): no single-word lines, no overflow | `tr-1440-04-istihbarat-0`, `tr-375-04-istihbarat-0`, `tr-1440-10-son-0`, `tr-375-10-son-0`, `en-1440-04-istihbarat-0` |
| 4 | Preloader | Static mark fading in, plain line | Orbit ring **draws itself** (stroke), sentinel and satellite appear, wordmark wipes in, divider grows, line fills with a soft gradient. **Same timing** (fade at 1 s, gone ≈ 1.55 s), no percentage, `pointer-events: none`, skipped under reduced motion | `tr-1440-pre-250`, `tr-1440-pre-600`, `tr-1440-pre-950` |
| 5 | Dashboard previews | Admin e2e identity ("E2E Ad…") visible; TR only; text tabs | **Re-captured** at 1600 × 1000 as a dedicated analyst account renamed "Laboratuvar Analisti" / "Lab Analyst" (isolated `agnobet_test`, created and removed by `scripts/e2e_accounts.py`; the capture aborted on any `e2e`/`E2E` text). Separate TR and EN sets; framed with a horizon glow; thumbnail tabs (≥ 768 px), chips on phones; caption plus source line "sentetik laboratuvar PCAP kaydı · yalıtılmış yerel test veritabanı · analist rolü" | `tr-1440-06-onizleme-0`, `tr-1440-06-onizleme-1`, `tr-375-06-onizleme-0` |
| 6 | Mobile detection panel | Long stacked key/values and wrapped pills | Numbered chips with an edge fade (overflow is visible as "more"); facts grid (window · ATT&CK · source); thresholds as rows; description after the facts; decorative sketch only ≥ 640 px. Nothing removed | `tr-375-02-tespit-0`, `tr-375-02-tespit-1` |
| 7 | Header/scroll/fallbacks | — | See checks below | — |
| 8 | Navigation | — | No functional defect found (see below); no new claims | — |

### Checks (final build)

| Check | Result |
|---|---|
| Horizontal overflow, TR 375/768/1024/1440/1920 and EN 375/768/1440 | 0 px everywhere (a 53–75 px overflow introduced by the new preview glow during this pass was found and fixed with `overflow-x: clip` on sections) |
| Anchor landing under the fixed header (real menu/nav clicks, 375/768/1440, all five targets) | section label 80 px (mobile/tablet) / 122 px (desktop) below the header — no overlap. An earlier apparent overlap was an artefact of my capture script (full-page screenshot resize), not a product defect |
| Reduced motion | e2e: stage and reveal animations `none`, all reveals at opacity 1, preloader hidden; mask removed from headline lines |
| Firefox | Playwright Firefox 159: renders the full design (it now supports scroll timelines) — 0 overflow, 0 errors, reveals complete, mobile dialog full height (812 px) |
| No-scroll-timeline fallback | **Not exercised**: no available engine lacks scroll timelines (Chrome ignores `--disable-blink-features` for them). Safe by construction: reveals exist only inside `@supports`, so content is visible by default; the fallback only adds section shades and a solid header |
| Lighthouse (production, 2 runs each) | mobile 91 / 100 / 100 / 63, desktop 99 / 100 / 100 / 63; CLS 0; TBT 70–80 ms mobile. A colour-contrast drop to 97 (selected mobile chip number #5B78FF on #F2F3F8, 3.39 : 1) was found and fixed |
| Idle main thread (5 s, 1440) | 45–56 ms, 0–1 layouts (was 60–105 ms) |
| CSP | unchanged; the QA script's own `<style>` injection was blocked by the production CSP, as intended |

### Remaining (after polish)

* The authenticated **application** header still wraps "Makine Öğrenmesi",
  "Çıkış yap" at 1600 px; it is visible inside the preview screenshots. It
  predates Phase 4A and is outside the landing scope (fixing it means
  re-laying out the app shell).
* No 3D set piece (by design until Phase 4C).
* The fallback path for browsers without scroll timelines is verified by
  code review only.
* Visual acceptance remains the user's decision.
