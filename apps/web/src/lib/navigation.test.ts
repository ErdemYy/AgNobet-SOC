import { describe, expect, it } from "vitest";

import { buildNavigation, currentModule, currentPlace, fold, homeOf, routableModules, searchModules } from "./navigation";

const ids = (nav: ReturnType<typeof buildNavigation>) => routableModules(nav).map(m => m.testId);

describe("buildNavigation", () => {
  it("has three everyday places on Windows and never one that the build cannot open", () => {
    const daily = (nav: ReturnType<typeof buildNavigation>) => nav.places.filter(p => p.daily).map(p => p.href);
    expect(daily(buildNavigation({ role: "admin", windowsLive: true }))).toEqual(["/live", "/devices", "/threats"]);
    expect(daily(buildNavigation({ role: "analyst", windowsLive: false }))).toEqual(["/command-center", "/detections"]);
    expect([homeOf(true), homeOf(false)]).toEqual(["/live", "/command-center"]);
  });

  it("has the sections in the bar with their pages as tabs, and administration only for the administrator", () => {
    const sections = (role: "admin" | "analyst", windowsLive: boolean) =>
      buildNavigation({ role, windowsLive }).places.filter(p => !p.daily).map(p => [p.barId, p.tabs, ...[p, ...p.views].map(m => m.href)]);
    const windows = [
      ["nav-status", true, "/command-center", "/telemetry", "/orbital", "/overview"],
      ["nav-analysis", true, "/sensors", "/ml", "/model-lab"],
    ];
    expect(sections("analyst", true)).toEqual(windows);
    expect(sections("admin", true)).toEqual([...windows, ["nav-admin", true, "/admin/users", "/admin/audit", "/admin/tablet"]]);
    expect(sections("admin", false)).toEqual([
      ["nav-status", true, "/telemetry", "/orbital", "/overview"], ["nav-analysis", true, "/sensors", "/ml"],
      ["nav-admin", true, "/admin/users", "/admin/audit"],
    ]);
  });

  it("keeps only trials and the introduction in the menu's own groups, for every role", () => {
    for (const role of ["admin", "analyst"] as const) {
      const { groups } = buildNavigation({ role, windowsLive: true });
      expect(groups.map(g => g.id)).toEqual(["trials", "help"]);
      expect(groups.at(-1)?.modules.map(m => m.href)).toEqual(["/welcome"]);
    }
  });

  it("never offers administration routes to an analyst", () => {
    const analyst = ids(buildNavigation({ role: "analyst", windowsLive: true }));
    expect(analyst).not.toContain("nav-users");
    expect(analyst).not.toContain("nav-audit");
    expect(analyst).not.toContain("nav-tablet");
    const admin = ids(buildNavigation({ role: "admin", windowsLive: true }));
    expect(admin).toEqual(expect.arrayContaining(["nav-users", "nav-audit", "nav-tablet"]));
  });

  it("leaves accounts and tablets to the computer, but shows the audit on a tablet", () => {
    const nav = buildNavigation({ role: "admin", windowsLive: true, tablet: true });
    expect(nav.places.map(p => p.id)).toEqual(["monitor", "devices", "threats", "status", "analysis"]);
    expect(nav.places.find(p => p.id === "status")!.views.at(-1)!.href).toBe("/admin/audit");
    expect(ids(nav)).not.toContain("nav-users");
    expect(ids(nav)).not.toContain("nav-tablet");
    expect(ids(buildNavigation({ role: "analyst", windowsLive: true, tablet: true }))).not.toContain("nav-audit");
  });

  it("offers Windows-only routes only in the Windows build", () => {
    const main = ids(buildNavigation({ role: "admin", windowsLive: false }));
    for (const id of ["nav-live", "nav-traffic", "nav-lab", "nav-devices", "nav-threats", "nav-model-lab", "nav-demo", "nav-tablet"]) expect(main).not.toContain(id);
  });

  it("keeps every route of the earlier navigation, and monitoring first", () => {
    const admin = routableModules(buildNavigation({ role: "admin", windowsLive: true })).map(m => m.href);
    expect(admin[0]).toBe("/live");
    expect(admin).toEqual(expect.arrayContaining(["/command-center", "/overview", "/telemetry", "/detections", "/incidents",
      "/ml", "/sensors", "/orbital", "/live", "/model-lab", "/demo", "/admin/users", "/admin/audit", "/admin/tablet", "/welcome"]));
    const server = routableModules(buildNavigation({ role: "admin", windowsLive: false })).map(m => m.href);
    expect(server).toEqual(expect.arrayContaining(["/command-center", "/overview", "/telemetry", "/detections", "/incidents", "/intelligence",
      "/ml", "/sensors", "/orbital", "/admin/users", "/admin/audit", "/welcome"]));
  });

  it("lists only routed modules, each with its own address and test id", () => {
    const all = routableModules(buildNavigation({ role: "admin", windowsLive: true }));
    for (const m of all) expect(m.href).toMatch(/^\//);
    expect(new Set(all.map(m => m.testId)).size).toBe(all.length);
    expect(new Set(all.map(m => m.href)).size).toBe(all.length);
  });
});

describe("currentModule", () => {
  const nav = buildNavigation({ role: "admin", windowsLive: true });
  it("matches exact paths and /-bounded prefixes, the longest first", () => {
    expect(currentModule(nav, "/incidents")?.key).toBe("incidents");
    expect(currentModule(nav, "/incidents/42")?.key).toBe("incidents");
    expect(currentModule(nav, "/incidentsx")).toBeUndefined();
    expect(currentModule(nav, "/admin/users")?.key).toBe("users");
    expect(currentModule(nav, "/live")?.key).toBe("monitor");
    expect(currentModule(nav, "/live/traffic")?.key).toBe("traffic");
  });

  it("knows the place of a view, and that a menu page has none", () => {
    expect(currentPlace(nav, "/live/lab")?.id).toBe("monitor");
    expect(currentPlace(nav, "/incidents/42")?.id).toBe("threats");
    expect(currentPlace(nav, "/sensors")?.id).toBe("analysis");
    expect(currentPlace(nav, "/telemetry")?.id).toBe("status");
    expect(currentPlace(nav, "/admin/audit")?.id).toBe("admin");
    expect(currentPlace(nav, "/welcome")).toBeNull();
  });
});

describe("module search", () => {
  it("folds case and Turkish diacritics", () => {
    expect(fold("İSTİHBARAT")).toBe("istihbarat");
    expect(fold("Işık Ağ")).toBe("isik ag");
    const items = [{ label: "Tehdit İstihbaratı" }, { label: "Sensörler" }, { label: "Olay Yönetimi" }];
    expect(searchModules(items, "istihbarati").map(i => i.label)).toEqual(["Tehdit İstihbaratı"]);
    expect(searchModules(items, "sensor").map(i => i.label)).toEqual(["Sensörler"]);
    expect(searchModules(items, "  ")).toHaveLength(3);
  });
});
