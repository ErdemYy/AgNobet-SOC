import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { tabletLabels } from "@/i18n/tablet";
import { parseTabletStatus } from "@/lib/tablet";
import { headerOf, json, renderWithSession, stubFetch } from "@/test-utils";

import { TabletView } from "./tablet-view";

const device = vi.hoisted(() => ({ tablet: false }));
vi.mock("@/lib/tablet-device", () => ({ useTabletDevice: () => device.tablet }));
vi.mock("next/navigation", () => ({ usePathname: () => "/admin/tablet" }));

const T = tabletLabels.tr;
const NOW = 1_798_300_000;
const none = { state: "none", tablets: [], code: null };
const one = { id: "a1b2c3d4", pairedAt: NOW, lastSeen: NOW, online: true };
const waiting = { ...none, state: "open", code: { digits: null, expiresInSeconds: 590 } };
const withCode = { ...none, state: "open", code: { digits: "2384996123456783", expiresInSeconds: 600 } };

function ui(initial: object, routes: Parameters<typeof stubFetch>[0] = {}) {
  const server = { status: initial };
  const f = stubFetch({ "GET /api/v1/admin/tablet": () => json(200, server.status), ...routes });
  renderWithSession(<TabletView locale="tr" />, "admin", f as unknown as typeof fetch);
  return { f, server };
}
const state = () => screen.getByTestId("tablet-link").dataset.state;

describe("TabletView", () => {
  beforeEach(() => vi.stubEnv("NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE", "1"));
  afterEach(() => { vi.unstubAllEnvs(); vi.useRealTimers(); device.tablet = false; });

  it("starts with one button; there is nothing to switch on", async () => {
    ui(none);
    expect(await screen.findByTestId("tablet-state")).toHaveTextContent("Tablet eklenmedi");
    expect(screen.getAllByRole("button").map(b => b.textContent)).toEqual(["Tablet ekle"]);
  });

  it("shows the sixteen digits in groups of four with the time left, by a CSRF-protected request", async () => {
    const { f } = ui(none, { "POST /api/v1/admin/tablet/add": () => json(200, withCode) });
    fireEvent.click(await screen.findByTestId("tablet-add"));
    const code = await screen.findByTestId("tablet-code");
    expect([...code.children].map(c => c.textContent)).toEqual(["2384", "9961", "2345", "6783"]);
    expect(screen.getByTestId("tablet-code-left")).toHaveTextContent("Kalan süre 10:00");
    expect(headerOf(f.mock.calls.find(([, i]) => i?.method === "POST")![1], "X-CSRF-Token")).toBe("csrf-admin");
  });

  it("says by itself that the tablet was added", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { server } = ui(none, { "POST /api/v1/admin/tablet/add": () => { server.status = waiting; return json(200, withCode); } });
    fireEvent.click(await screen.findByTestId("tablet-add"));
    await screen.findByTestId("tablet-code");
    await act(() => vi.advanceTimersByTimeAsync(3100));
    expect(screen.getByTestId("tablet-code")).toBeInTheDocument();                     // still waiting: the code stays
    server.status = { state: "open", tablets: [one], code: null };
    await act(() => vi.advanceTimersByTimeAsync(3100));
    expect(await screen.findByTestId("tablet-done")).toHaveTextContent(T.added);
    expect(screen.queryByTestId("tablet-code")).toBeNull();
    expect(screen.getByTestId("tablet-list")).toHaveTextContent("Tablet 1Şu anda bağlı");
  });

  it("does not claim a tablet when the code only ran out", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { server } = ui(none, { "POST /api/v1/admin/tablet/add": () => { server.status = waiting; return json(200, withCode); } });
    fireEvent.click(await screen.findByTestId("tablet-add"));
    await screen.findByTestId("tablet-code");
    server.status = none;
    await act(() => vi.advanceTimersByTimeAsync(3100));
    expect(screen.queryByTestId("tablet-code")).toBeNull();
    expect(screen.queryByTestId("tablet-done")).toBeNull();
  });

  it.each([
    ["tailscale_off", "Tailscale'i açın"], ["tailscale_missing", "Tailscale'i bu bilgisayara kurun"], ["port_in_use", "kapatıp yeniden açın"],
    ["tablet_link_unavailable", "Yeniden deneyin"], ["something_new", "Yeniden deneyin"],
  ])("explains %s in plain words when a tablet cannot be added", async (error, words) => {
    ui(none, { "POST /api/v1/admin/tablet/add": () => json(409, { error }) });
    fireEvent.click(await screen.findByTestId("tablet-add"));
    expect(await screen.findByTestId("tablet-problem")).toHaveTextContent(words);
    expect(screen.getByTestId("tablet-problem")).not.toHaveTextContent(error);
  });

  it("says what to do while Tailscale is off, and lists the tablet with its last connection", async () => {
    ui({ state: "tailscale_off", tablets: [{ ...one, online: false }], code: null });
    expect(await screen.findByText(T.help.tailscale_off)).toBeInTheDocument();
    expect(state()).toBe("tailscale_off");
    expect(screen.getByTestId("tablet-list")).toHaveTextContent(/Son bağlantı: .*20/);
  });

  it("removes tablets with one button", async () => {
    const { server } = ui({ state: "open", tablets: [one, { ...one, id: "b" }], code: null }, { "POST /api/v1/admin/tablet/remove": () => { server.status = none; return json(200, none); } });
    fireEvent.click(await screen.findByRole("button", { name: T.removeAll }));
    await waitFor(() => expect(screen.getByTestId("tablet-done")).toHaveTextContent(T.removed));
    expect(screen.queryByTestId("tablet-list")).toBeNull();
  });

  it("offers nothing on the tablet itself", async () => {
    device.tablet = true;
    ui(none);
    expect(await screen.findByTestId("tablet-on-pc")).toHaveTextContent("yalnız bilgisayarda");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("is a Windows page only", () => {
    vi.stubEnv("NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE", "0");
    ui(none);
    expect(screen.getByTestId("tablet-windows-only")).toBeInTheDocument();
  });
});

describe("parseTabletStatus", () => {
  it("accepts what the server sends", () => {
    expect(parseTabletStatus(withCode)).toEqual(withCode);
    expect(parseTabletStatus({ state: "open", tablets: [one], code: null })).toEqual({ state: "open", tablets: [one], code: null });
  });
  it.each([null, {}, { ...none, state: "running" }, { ...none, tablets: null }, { ...none, tablets: [{ id: "x" }] }, { state: "none", tablets: [] },
    { ...none, code: { digits: "1234", expiresInSeconds: 5 } }, { ...none, code: { digits: 5, expiresInSeconds: 5 } }, { ...none, code: { digits: null } }])(
    "refuses anything else: %j", v => expect(parseTabletStatus(v)).toBeNull());
});
