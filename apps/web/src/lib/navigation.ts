/**
 * Information architecture of the Akış interface: three places that answer the everyday questions (is it on, what is on
 * my network, is something wrong), three sections beside them (records, analysis, administration) and one small menu
 * with the rest. The pages of a section are tabs under the bar. Where the bar has no room for the sections (tablets and
 * phones) the menu lists them. Every route of the earlier navigation is still here, at most two choices away. A place with nothing routable for the role or build is left out, so the navigation
 * never offers something that does not exist.
 *
 * Role gating and the Windows build flag decide which routes exist; the API stays the enforcement point.
 */
import type { Role } from "./auth";

export type ModuleKey =
  | "monitor" | "traffic" | "safeTest" | "devices" | "alerts" | "commandCenter" | "overviewV1" | "telemetry" | "orbital"
  | "sensors" | "threatCenter" | "threatIntel" | "incidents" | "mlCenter" | "modelLab" | "cyberLab" | "users" | "audit"
  | "tablet" | "welcome";

export type IconName =
  | "grid" | "topology" | "pulse" | "list" | "shield" | "case" | "orbit" | "spark" | "search" | "globe" | "cpu"
  | "flask" | "flow" | "bolt" | "history" | "lab" | "chart" | "doc" | "sensor" | "heart" | "users" | "audit"
  | "tablet" | "gear" | "alert" | "clipboard" | "monitor" | "cloud" | "router" | "server" | "broadcast";

export interface NavModule {
  key: ModuleKey;
  href: string;
  /** Stable test id. Existing ids (nav-telemetry, nav-users, …) are kept for the E2E suite. */
  testId: string;
  icon: IconName;
}

export type PlaceId = "monitor" | "devices" | "threats" | "status" | "analysis" | "admin";
export interface NavPlace extends NavModule {
  id: PlaceId;
  /** Test id of its link in the bar; a section's own id, because its first page is also listed in the menu. */
  barId: string;
  /** An everyday place: in the bar at every width. The others are in the bar only on wide windows. */
  daily: boolean;
  /** The other views of the same place. `tabs`: shown as a row under its heading. */
  views: NavModule[];
  tabs: boolean;
}

export const GROUPS = ["trials", "help"] as const;
export type GroupId = (typeof GROUPS)[number];
export interface NavGroup { id: GroupId; modules: NavModule[] }

export interface Navigation { places: NavPlace[]; groups: NavGroup[] }
/** `tablet`: the page is shown on a paired tablet. */
export interface NavContext { role: Role; windowsLive: boolean; tablet?: boolean }

const M = {
  monitor: { key: "monitor", href: "/live", testId: "nav-live", icon: "pulse" },
  traffic: { key: "traffic", href: "/live/traffic", testId: "nav-traffic", icon: "chart" },
  safeTest: { key: "safeTest", href: "/live/lab", testId: "nav-lab", icon: "flask" },
  devices: { key: "devices", href: "/devices", testId: "nav-devices", icon: "topology" },
  alerts: { key: "alerts", href: "/threats", testId: "nav-threats", icon: "shield" },
  commandCenter: { key: "commandCenter", href: "/command-center", testId: "nav-command-center", icon: "grid" },
  overviewV1: { key: "overviewV1", href: "/overview", testId: "nav-overview", icon: "history" },
  telemetry: { key: "telemetry", href: "/telemetry", testId: "nav-telemetry", icon: "list" },
  orbital: { key: "orbital", href: "/orbital", testId: "nav-orbital", icon: "orbit" },
  sensors: { key: "sensors", href: "/sensors", testId: "nav-sensors", icon: "sensor" },
  threatCenter: { key: "threatCenter", href: "/detections", testId: "nav-detections", icon: "alert" },
  threatIntel: { key: "threatIntel", href: "/intelligence", testId: "nav-intelligence", icon: "globe" },
  incidents: { key: "incidents", href: "/incidents", testId: "nav-incidents", icon: "clipboard" },
  mlCenter: { key: "mlCenter", href: "/ml", testId: "nav-ml", icon: "cpu" },
  modelLab: { key: "modelLab", href: "/model-lab", testId: "nav-model-lab", icon: "spark" },
  cyberLab: { key: "cyberLab", href: "/demo", testId: "nav-demo", icon: "doc" },
  users: { key: "users", href: "/admin/users", testId: "nav-users", icon: "users" },
  audit: { key: "audit", href: "/admin/audit", testId: "nav-audit", icon: "audit" },
  tablet: { key: "tablet", href: "/admin/tablet", testId: "nav-tablet", icon: "tablet" },
  welcome: { key: "welcome", href: "/welcome", testId: "nav-welcome", icon: "gear" },
} as const satisfies Record<ModuleKey, NavModule>;

/** Where a visitor lands after signing in, and where the logo leads. */
export const homeOf = (windowsLive: boolean) => (windowsLive ? M.monitor.href : M.commandCenter.href);

export function buildNavigation({ role, windowsLive, tablet = false }: NavContext): Navigation {
  const admin = role === "admin";
  const daily = (id: PlaceId, first: NavModule, views: NavModule[], tabs: boolean): NavPlace =>
    ({ id, ...first, barId: first.testId, daily: true, views, tabs });
  const section = (id: PlaceId, first: NavModule, ...views: NavModule[]): NavPlace =>
    ({ id, ...first, barId: `nav-${id}`, daily: false, views, tabs: true });
  // The Windows edition has no indicator database: its page says so and is reached from the summary of records, not from here.
  const places: NavPlace[] = windowsLive ? [
    daily("monitor", M.monitor, [M.traffic, M.safeTest], false),
    daily("devices", M.devices, [], false),
    daily("threats", M.alerts, [M.incidents, M.threatCenter], true),
    // Accounts and tablets are managed on the PC; on a tablet the audit stands with the other records.
    section("status", M.commandCenter, M.telemetry, M.orbital, M.overviewV1, ...(admin && tablet ? [M.audit] : [])),
    section("analysis", M.sensors, M.mlCenter, M.modelLab),
    ...(admin && !tablet ? [section("admin", M.users, M.audit, M.tablet)] : []),
  ] : [
    // Without the Windows sensor there is no live session: the overall status is the place to start.
    daily("monitor", { ...M.commandCenter, icon: "pulse" }, [], false),
    daily("threats", { ...M.threatCenter, icon: "shield" }, [M.incidents, M.threatIntel], true),
    section("status", M.telemetry, M.orbital, M.overviewV1),
    section("analysis", M.sensors, M.mlCenter),
    ...(admin ? [section("admin", M.users, M.audit)] : []),
  ];
  const drafts: [GroupId, (NavModule | false)[]][] = [
    ["trials", [windowsLive && M.safeTest, windowsLive && M.cyberLab]],
    ["help", [M.welcome]],
  ];
  const groups = drafts.map(([id, modules]) => ({ id, modules: modules.filter((m): m is NavModule => m !== false) }))
    .filter(g => g.modules.length > 0);
  return { places, groups };
}

/** Every routable module once, in navigation order. */
export function routableModules({ places, groups }: Navigation): NavModule[] {
  const all = [...places.flatMap(p => [p, ...p.views]), ...groups.flatMap(g => g.modules)];
  return all.filter((m, i) => all.findIndex(x => x.href === m.href) === i);
}

/** The module that owns a pathname: exact match or a `/`-bounded prefix; the longest prefix wins. */
export function currentModule(nav: Navigation, pathname: string): NavModule | undefined {
  let best: NavModule | undefined;
  for (const m of routableModules(nav)) {
    if ((pathname === m.href || pathname.startsWith(`${m.href}/`)) && (!best || m.href.length > best.href.length)) best = m;
  }
  return best;
}

/** The place a pathname belongs to; null: it is reached through the menu. */
export function currentPlace(nav: Navigation, pathname: string): NavPlace | null {
  const current = currentModule(nav, pathname);
  return nav.places.find(p => p.key === current?.key || p.views.some(v => v.key === current?.key)) ?? null;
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
