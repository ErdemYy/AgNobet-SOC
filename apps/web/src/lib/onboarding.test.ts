import { beforeEach, describe, expect, it, vi } from "vitest";

import { afterLogin, clampStep, readProgress, saveProgress, welcomeTarget, welcomeUrl } from "./onboarding";

const A = { id: "account-a" }, B = { id: "account-b" };

describe("onboarding", () => {
  beforeEach(() => window.localStorage.clear());

  it("opens only at an account's first sign-in", () => {
    expect(afterLogin(A, false, "/sensors")).toBe("/sensors");
    expect(readProgress(A.id)).toBeNull();
    expect(afterLogin(A, true, "/command-center")).toBe("/welcome?step=1");
  });

  it("goes on where it stopped after a new sign-in, and is never opened again once left or finished", () => {
    saveProgress(A.id, { status: "open", step: 3 });
    expect(afterLogin(A, false, "/sensors")).toBe("/welcome?step=3&next=%2Fsensors");
    for (const status of ["later", "done"] as const) {
      saveProgress(A.id, { status, step: 2 });
      expect(afterLogin(A, true, "/sensors")).toBe("/sensors");
    }
  });

  it("keeps accounts apart", () => {
    saveProgress(A.id, { status: "done", step: 4 });
    expect(readProgress(B.id)).toBeNull();
    expect(afterLogin(B, true, "/command-center")).toBe("/welcome?step=1");
  });

  it("never leaves the site and never leads back to itself", () => {
    for (const bad of ["//evil.example", "https://evil.example", "/\\\\evil.example", "javascript:alert(1)", "", undefined])
      expect(welcomeTarget(bad)).toBe("/command-center");
    for (const self of ["/welcome", "/welcome?step=2", "/welcome/x", "/welcome#a"]) expect(welcomeTarget(self)).toBe("/command-center");
    expect(welcomeUrl(2, "//evil.example")).toBe("/welcome?step=2");
    expect(afterLogin(A, true, "//evil.example")).toBe("/welcome?step=1");
    expect(afterLogin(B, false, "/welcome?step=2")).toBe("/welcome?step=2");
  });

  it("reads any other step as the first one", () => {
    expect(["1", "4", 2].map(clampStep)).toEqual([1, 4, 2]);
    for (const bad of ["0", "5", "1.5", "x", "", undefined, ["2"], NaN, 9]) expect(clampStep(bad)).toBe(1);
  });

  it("survives damaged or blocked storage", () => {
    window.localStorage.setItem("agnobet.welcome.v1.account-a", "{oops");
    expect(readProgress(A.id)).toBeNull();
    window.localStorage.setItem("agnobet.welcome.v1.account-a", '{"status":"admin","step":1}');
    expect(readProgress(A.id)).toBeNull();
    const blocked = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    expect(() => saveProgress(A.id, { status: "open", step: 1 })).not.toThrow();
    blocked.mockRestore();
  });
});
