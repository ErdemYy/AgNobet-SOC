# Frontend architecture

Phase 5A: mevcut Sensors inventory/detail ekranları genişletildi. Ayrı trust
state, köken dağılımı, ölçülmeyen heartbeat, remote-disabled açıklaması;
ADMIN için gerçek hazırlama/onay/iptal, sağlık ve bounded retention dry-run.
Mevcut shell, landing, Orbital, TR/EN ve ADMIN/ANALYST sınırları korunur.
API doğrulayıcıları sahte online/enable/delete-success durumlarını reddeder.
Yeni ekranlar [görsel QA](../reports/phase-5a-visual-qa.md) içinde kaydedilir.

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

`/orbital` uses the same protected frame and session client. `OrbitalView`
loads bounded pages from `/api/v1/visualization/observations`, validates the
contract and builds a deterministic graph scoped by capture/run and origin.
`OrbitalScene` dynamically loads pinned Three.js in a client-only boundary.
It renders on demand, caps DPR and scene size, pauses hidden views and
disposes renderer resources on replacement or unmount. A static SVG and
semantic host/edge lists retain evidence access without WebGL. Context is
joined by persisted evidence IDs; geography is explicitly unavailable.
The same graph feeds a native selection picker and the static fallback.
Selection only changes emphasis; label collision/occlusion checks never alter
evidence membership. `OrbitalView` remembers applied per-mode scope/cursor and
selection, while `OrbitalScene` retains camera position/target across rebuilds.
Camera controls progressively reveal rotate/pan actions; phone users can move
focus directly from selection to evidence. All motion respects reduced motion.
See [ADR-011](../adr/ADR-011-orbital-visualization.md) and
[Phase 4C report](../reports/phase-4c-orbital.md).
