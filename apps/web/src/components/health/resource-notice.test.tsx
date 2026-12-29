import { act, render, renderHook, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { resourceText } from "@/i18n/resources";
import { parseReadyBody } from "@/lib/health";
import { setMotion, useMotion } from "@/lib/motion";
import { calmer, setResourceState } from "@/lib/resource-state";

import { HealthProvider } from "./health-provider";
import { ResourceNotice } from "./resource-notice";

const READY = { status: "ready", checks: { database: { status: "up" }, redis: { status: "not_used" } } };
const answer = (resources?: unknown) => vi.fn(async () => new Response(JSON.stringify({ ...READY, ...(resources ? { resources } : {}) }), { status: 200 }));

async function page(resources?: unknown) {
  vi.stubGlobal("fetch", answer(resources));
  render(<HealthProvider><ResourceNotice locale="tr" /></HealthProvider>);
  await act(async () => { await new Promise(r => setTimeout(r, 0)); });
}

afterEach(() => { act(() => setResourceState(undefined)); window.localStorage.clear(); vi.unstubAllGlobals(); });

describe("the resource step (MASTER-18)", () => {
  it.each([undefined, { state: "normal", reason: null }])("says nothing while there is room %#", async resources => {
    await page(resources);
    expect(screen.queryByTestId("resource-notice")).toBeNull();
    expect(calmer(2_000)).toBe(2_000);
  });

  it.each([["saving", "memory"], ["critical", "allocation"], ["critical", "a_new_code"]] as const)("tells %s (%s) in plain words", async (state, reason) => {
    await page({ state, reason });
    const note = screen.getByTestId("resource-notice");
    expect(note).toHaveAttribute("data-state", state);
    expect(note).toHaveTextContent(resourceText.tr[state]);
    expect(note).toHaveTextContent(resourceText.tr.reasons[reason] ?? resourceText.tr.other);
    expect(note).not.toHaveTextContent(reason);
    expect(calmer(2_000)).toBe(6_000);
  });

  it("refuses an answer with an unknown step", () => {
    expect(parseReadyBody({ ...READY, resources: { state: "fine", reason: null } })).toBeNull();
    expect(parseReadyBody({ ...READY, resources: { state: "saving", reason: "<b>" } })).toBeNull();
  });

  it("rests decoration while memory is short, unless the user wants it, and brings it back", () => {
    const { result } = renderHook(() => useMotion());
    expect(result.current).toBe(true);
    act(() => setResourceState({ state: "saving", reason: "memory" }));
    expect(result.current).toBe(false);
    act(() => setMotion(true));
    expect(result.current).toBe(true);
    act(() => { window.localStorage.clear(); setResourceState(undefined); });
    expect(result.current).toBe(true);
  });
});
