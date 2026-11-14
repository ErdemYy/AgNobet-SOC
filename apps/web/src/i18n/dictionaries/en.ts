import type { Dictionary } from "./tr";

export const en: Dictionary = {
  meta: {
    title: "AğNöbet — Network Detection & Response",
    description:
      "AğNöbet is an NDR platform being built to monitor network traffic, surface threats and support analyst-approved response.",
  },
  nav: {
    label: "Main navigation",
    platform: "Platform",
    status: "System status",
    roadmap: "Roadmap",
    openMenu: "Open menu",
    closeMenu: "Close menu",
    skipToContent: "Skip to content",
  },
  language: {
    label: "Language",
    tr: "Türkçe",
    en: "English",
  },
  hero: {
    eyebrow: "Network Detection & Response · Phase 0",
    titleLines: ["Watch your network.", "Discover threats.", "Stay secure."],
    lead: "AğNöbet is an NDR platform being built to bring Suricata and Zeek observations, behavioural detection and threat intelligence together in a single analyst workflow.",
    primaryCta: "View system status",
    secondaryCta: "Roadmap",
    disclaimer:
      "In development: this build does not process network traffic or produce detections yet.",
  },
  platform: {
    index: "S.01",
    label: "Architecture",
    title: "Observation, signal and incident — three layers that never blur.",
    lead: "The data model separates raw observations, derived detection signals and incidents under analyst review from day one.",
    layers: [
      {
        code: "L1",
        title: "Observation",
        body: "Raw network events seen by sensors. No judgement; source and time are recorded explicitly.",
      },
      {
        code: "L2",
        title: "Signal",
        body: "A rule, behavioural, intelligence or ML-based hypothesis. Never a confirmed attack on its own.",
      },
      {
        code: "L3",
        title: "Incident",
        body: "A case built from correlated signals. Only an analyst can set a final verdict.",
      },
    ],
  },
  status: {
    index: "S.02",
    label: "System status",
    title: "Live connection status",
    lead: "This panel queries the API readiness endpoint directly from your browser. Every value shown comes from a real response.",
    indicatorLabel: "Backend connection",
    states: {
      checking: "Checking",
      connected: "Connected",
      degraded: "Degraded",
      disconnected: "Disconnected",
    },
    stateHints: {
      checking: "Trying to reach the API…",
      connected: "The API and all dependencies are ready.",
      degraded: "The API responds but at least one dependency is not ready.",
      disconnected: "The API is unreachable. Make sure the server is running.",
    },
    components: {
      api: "API",
      database: "PostgreSQL",
      redis: "Redis",
    },
    componentStates: {
      up: "Ready",
      degraded: "Degraded",
      down: "Unreachable",
      unknown: "Unknown",
    },
    lastChecked: "Last checked",
    never: "—",
    retry: "Retry",
    noTraffic: "No traffic stream: Phase 0 shows neither real nor simulated event feeds.",
  },
  roadmap: {
    index: "S.03",
    label: "Roadmap",
    title: "Phased delivery",
    current: "Now",
    planned: "Planned",
    phases: [
      { id: "0", title: "Foundation architecture, developer environment and health checks" },
      { id: "1", title: "Sensor registration and Suricata/Zeek ingestion" },
      { id: "2", title: "Redis Streams event pipeline and normalisation" },
      { id: "3", title: "Behavioural detection and threat-intelligence enrichment" },
      { id: "4", title: "Incident correlation, MITRE ATT&CK mapping and SOC dashboard" },
      { id: "5", title: "ML signals, analyst-approved response and 3D threat map" },
    ],
  },
  footer: {
    tagline: "Watch your network. Discover threats. Stay secure.",
    build: "Build",
    notice: "Local development build · Not ready for production use.",
  },
};
