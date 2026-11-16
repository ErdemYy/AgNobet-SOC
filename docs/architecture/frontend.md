# Frontend architecture

The Next.js App Router application keeps server-side session verification in
`ProtectedFrame` (`components/shell/page-frame.tsx`), which composes
`PageFrame → SessionProvider → HealthProvider`, `SiteHeader` and the protected
`AuthGate`. Client code talks only to same-origin API rewrites; it never
connects to PostgreSQL or Redis. API authorization remains authoritative.

`SiteHeader` selects the original anonymous shell or `AppNavigation` for an
authenticated session. `AppNavigation` owns one responsive sidebar, active
module indication, mobile modal behavior and the compact topbar. The existing
session provider continues to own CSRF, expiry and logout. Layout tokens live
in `app/soc.css`, scoped to `.soc-app`; `app/landing.css` remains independent.

`/overview` reads telemetry summary, detection summary, incident summary,
sensor inventory, intelligence summary and ML health using the existing
typed clients and parsers. `useResource` aborts obsolete requests and keeps
each module's loading/error state independent. Recent incident changes come
from the sensor-scoped incident summary, not from ADMIN-only audit access.

Domain components remain under `telemetry`, `detections`, `incidents`,
`intelligence`, `ml`, `sensors` and `admin`. Shared controls remain under `ui`.
`MetricCard`, `Distribution`, `CopyValue`, `HelpTip` and `SeverityMarker` are
the new SOC primitives. Existing domain-specific evidence/timeline and ML
evaluation components are preserved. `useModalEnvironment` complements the
existing modal focus traps with body scroll locking and background inertness.

Responsive tables use semantic roles and labelled record cards; the SOC
workspace additionally responds to its container width (≤800 px). The sidebar
breakpoint is 1024 px. Screenshots and the six-width TR/EN navigation matrix
are exercised by `e2e/soc.spec.ts`. Domain API and workflow regression specs
remain in the existing files.

Graphify captures component imports and client calls, but cannot infer CSS
container queries, portal token inheritance, browser focus/inert behavior,
Next rewrite routing, runtime RBAC or the six-endpoint snapshot semantics.
See [ADR-010](../adr/ADR-010-soc-design-system.md) and the
[Phase 4B report](../reports/phase-4b-dashboard.md).
