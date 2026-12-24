/**
 * AğNöbet 2.0 information architecture (V2-01B): nine top-level sections, each either a single route or a group of
 * existing routes. Sections with nothing routable for the current role/build are removed, so the navigation never
 * offers a capability that is not implemented (no "coming soon" entries, no phase badges).
 *
 * Role gating and the Windows build flag decide which routes exist; the API stays the enforcement point.
 */
import type { Role } from "./auth";

export const SECTIONS = ["command", "monitoring", "threats", "incidents", "ai", "automation", "lab", "reports", "settings"] as const;
export type SectionId = (typeof SECTIONS)[number];

export type ModuleKey =
  | "commandCenter" | "overviewV1" | "liveTraffic" | "telemetry" | "orbital" | "sensors"
  | "threatCenter" | "threatIntel" | "incidents" | "mlCenter" | "modelLab" | "cyberLab"
  | "users" | "audit" | "tablet" | "welcome";

export type IconName =
  | "grid" | "topology" | "pulse" | "list" | "shield" | "case" | "orbit" | "spark" | "search" | "globe" | "cpu"
  | "flask" | "flow" | "bolt" | "history" | "lab" | "chart" | "doc" | "sensor" | "heart" | "users" | "audit"
  | "tablet" | "gear" | "alert" | "clipboard" | "monitor" | "cloud" | "router" | "server" | "broadcast";

export interface NavModule {
  key: ModuleKey;
  href: string;
  /** Stable test id. Existing ids (nav-telemetry, nav-users, …) are kept for the E2E suite. */
  testId: string;
}

export interface NavSection {
  id: SectionId;
  icon: IconName;
  /** Where the section's own link goes: its first module. */
  href: string;
  /** Test id of the section link (single-module sections reuse the module's id). */
  testId: string;
  /** The section's routes. A section with more than one is a group: its routes are listed under it. */
  modules: NavModule[];
  grouped: boolean;
}

export interface NavContext { role: Role; windowsLive: boolean }

type Draft = { id: SectionId; icon: IconName; modules: (NavModule | false)[] };

/**
 * Sections for a role and build. Automation and Reports have no implementation yet: they are listed so the order is
 * fixed in one place, but carry no routes and therefore never render.
 */
export function buildNavigation({ role, windowsLive }: NavContext): NavSection[] {
  const admin = role === "admin";
  const drafts: Draft[] = [
    { id: "command", icon: "grid", modules: [{ key: "commandCenter", href: "/command-center", testId: "nav-command-center" }] },
    { id: "monitoring", icon: "topology", modules: [
      windowsLive && { key: "liveTraffic", href: "/live", testId: "nav-live" },
      { key: "telemetry", href: "/telemetry", testId: "nav-telemetry" },
      { key: "orbital", href: "/orbital", testId: "nav-orbital" },
      { key: "sensors", href: "/sensors", testId: "nav-sensors" },
      { key: "overviewV1", href: "/overview", testId: "nav-overview" },
    ] },
    { id: "threats", icon: "alert", modules: [
      { key: "threatCenter", href: "/detections", testId: "nav-detections" },
      { key: "threatIntel", href: "/intelligence", testId: "nav-intelligence" },
    ] },
    { id: "incidents", icon: "clipboard", modules: [{ key: "incidents", href: "/incidents", testId: "nav-incidents" }] },
    { id: "ai", icon: "cpu", modules: [
      { key: "mlCenter", href: "/ml", testId: "nav-ml" },
      windowsLive && { key: "modelLab", href: "/model-lab", testId: "nav-model-lab" },
    ] },
    { id: "automation", icon: "bolt", modules: [] },
    { id: "lab", icon: "flask", modules: [windowsLive && { key: "cyberLab", href: "/demo", testId: "nav-demo" }] },
    { id: "reports", icon: "doc", modules: [] },
    { id: "settings", icon: "gear", modules: [
      admin && { key: "users", href: "/admin/users", testId: "nav-users" },
      admin && { key: "audit", href: "/admin/audit", testId: "nav-audit" },
      admin && windowsLive && { key: "tablet", href: "/admin/tablet", testId: "nav-tablet" },
      { key: "welcome", href: "/welcome", testId: "nav-welcome" },
    ] },
  ];
  const out: NavSection[] = [];
  for (const d of drafts) {
    const modules = d.modules.filter((m): m is NavModule => m !== false);
    if (!modules.length) continue;
    // The AI section is always a group: it holds the ML model centre, not an AI analyst, and says so by its entries.
    const grouped = modules.length > 1 || d.id === "ai";
    out.push({ id: d.id, icon: d.icon, href: modules[0]!.href, testId: grouped ? `nav-section-${d.id}` : modules[0]!.testId, modules, grouped });
  }
  return out;
}

/** Every routable module, in navigation order. */
export function routableModules(sections: NavSection[]): (NavModule & { section: SectionId })[] {
  return sections.flatMap(s => s.modules.map(m => ({ ...m, section: s.id })));
}

/** The module that owns a pathname: exact match or a `/`-bounded prefix; the longest prefix wins. */
export function currentModule(sections: NavSection[], pathname: string): (NavModule & { section: SectionId }) | undefined {
  let best: (NavModule & { section: SectionId }) | undefined;
  for (const m of routableModules(sections)) {
    if ((pathname === m.href || pathname.startsWith(`${m.href}/`)) && (!best || m.href.length > best.href.length)) best = m;
  }
  return best;
}

/** Case- and diacritic-insensitive module search (Turkish dotted/dotless i folded). */
export function fold(text: string): string {
  return text.toLocaleLowerCase("tr").replaceAll("ı", "i").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
}

export function searchModules<T extends { label: string }>(items: T[], query: string): T[] {
  const q = fold(query.trim());
  if (!q) return items;
  return items.filter(i => fold(i.label).includes(q));
}
