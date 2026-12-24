import { describe, expect, it } from "vitest";

import { buildNavigation, currentModule, fold, routableModules, searchModules } from "./navigation";

const ids = (groups: ReturnType<typeof buildNavigation>) => routableModules(groups).map(m => m.testId);

describe("buildNavigation", () => {
  it("shows only the built sections, in the approved order", () => {
    expect(buildNavigation({ role: "admin", windowsLive: true }).map(g => g.id))
      .toEqual(["command", "monitoring", "threats", "incidents", "ai", "lab", "settings"]);
    // Automation and reports have no implementation yet, so they are not offered at all.
    expect(buildNavigation({ role: "analyst", windowsLive: false }).map(g => g.id))
      .toEqual(["command", "monitoring", "threats", "incidents", "ai", "settings"]);
  });

  it("offers every role the introduction again, and an analyst nothing else under settings", () => {
    const settings = (role: "admin" | "analyst") => routableModules(buildNavigation({ role, windowsLive: true }).filter(g => g.id === "settings")).map(m => m.href);
    expect(settings("analyst")).toEqual(["/welcome"]);
    expect(settings("admin")).toContain("/welcome");
  });

  it("never offers administration routes to an analyst", () => {
    const analyst = ids(buildNavigation({ role: "analyst", windowsLive: true }));
    expect(analyst).not.toContain("nav-users");
    expect(analyst).not.toContain("nav-audit");
    expect(analyst).not.toContain("nav-tablet");
    const admin = ids(buildNavigation({ role: "admin", windowsLive: true }));
    expect(admin).toEqual(expect.arrayContaining(["nav-users", "nav-audit", "nav-tablet"]));
  });

  it("offers Windows-only routes only in the Windows build", () => {
    const main = ids(buildNavigation({ role: "admin", windowsLive: false }));
    expect(main).not.toContain("nav-live");
    expect(main).not.toContain("nav-model-lab");
    expect(main).not.toContain("nav-demo");
    expect(main).not.toContain("nav-tablet");
  });

  it("keeps every existing route reachable and the Command Center first", () => {
    const admin = routableModules(buildNavigation({ role: "admin", windowsLive: true })).map(m => m.href);
    expect(admin[0]).toBe("/command-center");
    expect(admin).toEqual(expect.arrayContaining(["/overview", "/telemetry", "/detections", "/incidents", "/intelligence",
      "/ml", "/sensors", "/orbital", "/live", "/model-lab", "/demo", "/admin/users", "/admin/audit", "/admin/tablet"]));
  });

  it("groups sections with sub-modules and links single-module sections directly", () => {
    const nav = buildNavigation({ role: "admin", windowsLive: true });
    const by = Object.fromEntries(nav.map(s => [s.id, s]));
    expect(by.command).toMatchObject({ grouped: false, testId: "nav-command-center", href: "/command-center" });
    expect(by.incidents).toMatchObject({ grouped: false, testId: "nav-incidents" });
    expect(by.monitoring).toMatchObject({ grouped: true, testId: "nav-section-monitoring" });
    // The AI section stays a group even with one module, so its label never replaces the module's own name.
    expect(buildNavigation({ role: "analyst", windowsLive: false }).find(s => s.id === "ai")).toMatchObject({ grouped: true });
  });

  it("has no phase badges or unrouted entries", () => {
    for (const m of buildNavigation({ role: "admin", windowsLive: true }).flatMap(g => g.modules)) {
      expect(m.href).toMatch(/^\//);
      expect(Object.keys(m).sort()).toEqual(["href", "key", "testId"]);
    }
  });

  it("uses unique test ids", () => {
    const nav = buildNavigation({ role: "admin", windowsLive: true });
    const all = [...nav.flatMap(g => g.modules).map(m => m.testId), ...nav.filter(s => s.grouped).map(s => s.testId)];
    expect(new Set(all).size).toBe(all.length);
  });
});

describe("currentModule", () => {
  const groups = buildNavigation({ role: "admin", windowsLive: true });
  it("matches exact paths and /-bounded prefixes", () => {
    expect(currentModule(groups, "/incidents")?.key).toBe("incidents");
    expect(currentModule(groups, "/incidents/42")?.key).toBe("incidents");
    expect(currentModule(groups, "/incidentsx")).toBeUndefined();
    expect(currentModule(groups, "/admin/users")?.key).toBe("users");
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
