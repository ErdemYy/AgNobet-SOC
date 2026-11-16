# ADR-010 — Authenticated SOC workspace and shared design system

* Date: 2026-11-16
* Status: implemented; technical verification recorded in the Phase 4B report;
  **visual acceptance pending user review**.
* Baseline: accepted Phase 4A polish, `f16b00a`.

## Context

The authenticated header squeezed eight modules, health, language, identity,
role and logout into a 1280 px row. Chrome at 1600 px reproduced two-line
"Makine Öğrenmesi" (40 px text box) and "Çıkış yap" (54 px button).
The existing investigation flows, authorization and domain-specific components
are effective and remain in place.

The visual reference is https://www.dark-moon.org/ (opened in real Chrome).
Editorial hierarchy, near-black surfaces, precise rules and restrained blue
inform the application; no reference assets, text or code are imported. An
operational workspace needs substantially denser layouts than the public site.

## Decisions

| Area | Decision |
|---|---|
| Navigation | 248 px fixed sidebar at ≥1024 px; compact 64 px topbar. One navigation DOM, nine ADMIN modules including Overview; seven for ANALYST. Current module follows path prefixes, including detail routes. |
| Mobile | Below 1024 px the same sidebar becomes a modal panel, with keyboard trap, Escape, focus restoration, background inertness and scroll locking. The sidebar itself scrolls on short screens. No parallel navigation copies. |
| Identity | Bounded display name with full title, visible role, a full-width non-wrapping logout button. Existing CSRF-protected server logout and hard navigation are retained. |
| Scope | `soc.css` is scoped to `.soc-app`. The accepted public landing and anonymous/login shell retain their existing design. Portal dialogs carry `.soc-overlay` tokens. |
| Density | 1680 px maximum workspace content, 32 px desktop gutters / 20 px tablet / 16 px phone, 26–36 px page headings, 10 px technical eyebrows. Dark blue-black surfaces and hairline borders. |
| Tables | Existing accessible ARIA table/card patterns retained. Container queries switch to labelled records when actual content width is ≤800 px, accounting for the sidebar rather than relying only on viewport width. |
| Shared components | Existing `Button`, `Chip`, fields, `DataTable`, `Notice`, `Dialog`, skeleton and timeline foundations retained. New `MetricCard`, `Distribution`, `CopyValue`, `HelpTip`, `SeverityMarker`, `useResource`, `useModalEnvironment` consolidate additions. ML and intelligence overview cards share `MetricCard`; signal and incident severity share one mapping. |
| Modals | Existing focus traps and portals retained. Shared environment hook makes the workspace inert and locks body scroll. Signal explanation gets a wide dialog; confirmations stay compact. |
| Information priority | Telemetry counts precede processing details; source/run details and incident recent history use native disclosures. No data fields or analyst actions removed. |
| Overview | New protected `/overview` composes six existing read-only endpoints with existing validators. Parallel independent loads, abort on unmount, explicit manual refresh, partial failures shown as unavailable (never fabricated zero). No new backend endpoint or migration. |
| Charts | Native semantic meters for open-incident severity, record provenance and application protocols. Labels and exact counts accompany every bar. No chart dependency or animation loop. |
| Semantics | Offline PCAP and synthetic lab origins remain explicit. A sensor inventory row is not a live connection; a signal is not a confirmed attack; an incident risk score is heuristic. ML operational state comes from the API and is currently disabled. CISA KEV remains a vulnerability catalog. |
| Internationalization | Shared TR/EN dictionary shape, translated navigation and overview, existing domain dictionaries preserved; counts format with the selected locale, timestamps show UTC. |
| Security | `/overview` joins protected proxy prefixes and uses `ProtectedFrame`/`AuthGate`. Existing API authorization, sensor scope, session cookies, nonce CSP, CSRF, audit and Argon2id untouched. No secrets in browser storage or bundles. |

## Consequences and limits

No backend API, database model, detector, engine, ML gate or Graphify
configuration changes. Existing domain controls continue to call the same
authorized APIs. Status is fetched on entry or explicit refresh; there is no
fictional live feed, streaming, SLA or response action. The existing login
destination `/telemetry` is preserved; Overview is a first-class navigation item.

Native meters support assistive technology and avoid a chart runtime; they are
not a time-series analysis tool. A failed overview section does not suppress
the other sections. Cross-endpoint snapshots are not transactionally atomic.

Visual acceptance is separate from test success. Phase 4C and the 3D map are
explicitly outside this decision.
