# ADR-011 — Evidence-driven orbital visualization

Date: 2026-11-16. Baseline: `7a04d6a`. Status: feasibility decision recorded
before implementation; final technical and user visual acceptance are separate.

## Feasibility audit and decision

Read-only audit: development `agnobet`: 24 observations / 7 IPs; isolated
`agnobet_demo4b_final_test`: 2,191 observations / 142 IPs. All observations
are `lab_simulation`; zero global IPs and zero geographic attribute keys.
NetworkEvent/NetworkObservation have IPs, ports, protocols, UTC event time,
sensor/run identity and source evidence pointers, but no verified coordinates.
Feodo provider country metadata is a provider assertion about an indicator,
not an observation endpoint geolocation. Sensor hostnames/network scopes do
not establish physical locations. No GeoIP database, licence or enrichment
pipeline is installed. No external IP lookup or location permission is needed.

**Primary mode: abstract 3D network topology.** Positions are deterministic
layout coordinates, never latitude/longitude. Host identity is scoped to
capture/run + origin + IP; repeated addresses across captures are not merged.
Edges aggregate directed observations by endpoints/protocol/ports. Counts are
engine observations, not unique sessions, attacks or calibrated risk.

**Globe mode: illustrative abstract planet only.** No geographic endpoints,
pins or attack arcs. Unknown geography remains unknown, including private,
reserved and synthetic addresses. Even future public-IP GeoIP would be
approximate and could not prove an attacker's physical location.

**Incident mode:** observation membership is backed by persisted
IncidentSignal → DetectionSignal.event_ids, never IP coincidence. Intelligence
uses IntelMatch.observation_id. ML inference never creates map risk/edges.

## Rendering decision

Compare Three.js 0.187.0 with React Three Fiber 9.8.2. Registry peer ranges
permit React 19.3.1 for R3F 9.8.2 (`>=19 <19.4`), so both are viable.
Use pinned Three.js directly, with OrbitControls, inside a dynamically imported
client boundary. This bounded, demand-rendered scene does not need a second
React reconciler. Dispose geometry/materials/renderer/controls, observers,
listeners and frame handles on every replacement/unmount. No remote textures,
fonts, workers, WASM, eval or CSP changes. Native geometry is original.

References: [Three renderer lifecycle](https://threejs.org/docs/pages/WebGLRenderer),
[R3F compatibility](https://r3f.docs.pmnd.rs/getting-started/installation),
[Darkmoon visual discipline](https://www.dark-moon.org/). No reference assets
are copied. Existing SOC surfaces, blue lighting and typography are retained.

## Data and security boundaries

Existing telemetry lists omit sensor IDs and require unbounded per-record
fan-out to attach signal/incident/intelligence context. Add one read-only
versioned `/api/v1/visualization/observations` endpoint: authenticated existing
ADMIN/ANALYST roles, local-access policy, observation scope, whole-object
signal/incident sensor scope, explicit bounded pagination and UTC range
validation. No global counts. Return only the selected page and context tied
to its exact evidence IDs. Context caps must be disclosed, not read as zero.
Hidden incidents and hidden sensors have the same not-found behavior as absent
ones. No changes to engines, detectors, ML gates, migrations or response actions.

## Limits and degradation

Bound input pages, host/edge counts, DPR and GPU objects. Render on demand;
camera interaction is user-driven, not simulated live activity. Pause hidden
views. Reduced motion removes damping/automatic motion. Phone layout defaults
to the same bounded scene at DPR 1, with a complete semantic list alternative.
Unavailable/lost WebGL exposes static SVG plus HTML evidence controls; retry
recreates the renderer after context restoration. All analytical operations
remain possible without WebGL. Measure browser timings rather than claiming
hardware-independent FPS. User visual review is required before acceptance.

## Visual polish — 2026-11-17

Preserve the original scene and evidence graph. Use a physical planetary
material with original mathematical surface grain, hemisphere/key/rim lighting,
filmic tone mapping and a Fresnel atmosphere. These are abstract visual
features, never geographic data. Three.js may allocate an internal material
lookup texture; no remote textures or additional packages are used.

Desktop prioritizes a larger scene with a bounded 290–320 px evidence panel.
Default line luminance is restrained. Selection emphasizes only persisted
adjacent edges, while a user toggle increases the visibility of all loaded
edges. No edge or evidence is removed by this visual disclosure. Labels
prioritize selection, hover, selected edge endpoints and observation count;
screen-space collision and planet occlusion checks cap visible labels at
three on phones and six on larger scenes. Complete semantic lists and a
native host/edge picker remain available.

Camera position/target survive scene reconstruction and mode changes.
Per-mode applied filters, page cursor and selection are remembered for
topology/incident exploration; the illustrative globe retains current
evidence context without plotting it. Controls use a primary home/zoom group,
an expandable rotate/pan group, accessible focus/hover explanations and a
mobile evidence focus shortcut. Reduced motion disables reveal transitions,
damping and smooth evidence scrolling. Disposal and evidence contracts remain
unchanged. See the final [visual QA](../reports/phase-4c-visual-qa.md).
