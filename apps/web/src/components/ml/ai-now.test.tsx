import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { DEVIATION } from "@/i18n/ai-now";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { AiNow, DeviationTrial, liveState } from "./ai-now";

vi.mock("next/navigation", () => ({ usePathname: () => "/ml" }));

type Source = Parameters<typeof liveState>[0];
const source = (over: object | null, status = "ready") => ({ data: over && { supported: true, state: "off", ...over }, status }) as unknown as Source;
const layer = (reason: string | null) => ({ scoreAvailable: false, layers: [{ id: "model", state: "closed", reason }] });

describe("what artificial intelligence does today", () => {
  it("claims a reason only when the server's diagnosis gives it", () => {
    expect(liveState(source({ diagnosis: layer("no_approved_candidate") }))).toBe("noModel");
    expect(liveState(source({ diagnosis: layer("shadow_off") }))).toBe("off");
    expect(liveState(source({ diagnosis: { ...layer(null), scoreAvailable: true } }))).toBe("trial");
    expect(liveState(source({ diagnosis: null }))).toBe("old");
    expect(liveState(source(null, "absent"))).toBe("old");
    expect(liveState(source(null, "failed"))).toBe("unreadable");
    expect(liveState(source(null, "loading"))).toBe("loading");
  });

  it("says that live analysis is off, beside the rules that do run, without a code on the page", () => {
    renderWithSession(<AiNow source={{ ...source({ diagnosis: layer("no_approved_candidate") }) } as never} locale="tr" />, "admin", stubFetch({ "GET /api/v1/live/snapshot": () => json(404, {}) }));
    expect(screen.getByTestId("ai-live")).toHaveTextContent("Onaylı canlı model yok");
    expect(screen.getByTestId("ai-now")).toHaveTextContent("Bütün uyarıları açık kurallar üretir");
    expect(screen.getByTestId("ai-now").textContent).not.toMatch(/[a-z]+_[a-z]+|null|undefined/);
  });

  it("shows exactly the recorded numbers of the experiment, as research", () => {
    const file = (name: string) => JSON.parse(readFileSync(resolve(process.cwd(), "../../docs/evidence/master-07", name), "utf8"));
    const { decision: d } = file("deviation-results.json");
    expect(DEVIATION).toMatchObject({ computers: d.devicesEvaluated, isolation: { median: d.K2_isolation_forest.medianShare, worst: d.K2_isolation_forest.worstShare },
      robust: { median: d.K2_robust.medianShare, worst: d.K2_robust.worstShare } });
    expect([d.isolation_forest, d.robust]).toEqual(["REJECTED_LOAD", "USABLE_REFERENCE"]);
    renderWithSession(<DeviationTrial locale="tr" />, "analyst", stubFetch({}));
    const card = screen.getByTestId("deviation-trial");
    expect(card).toHaveTextContent("226");
    expect(card).toHaveTextContent("13");
    expect(card).toHaveTextContent("başarı oranı değildir");
    expect(card.textContent).not.toMatch(/doğruluk oranı|başarılı/i);
  });
});
