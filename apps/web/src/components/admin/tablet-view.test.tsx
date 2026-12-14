import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { tabletLabels } from "@/i18n/tablet";
import { parseTabletStatus } from "@/lib/tablet";
import { headerOf, json, renderWithSession, stubFetch } from "@/test-utils";

import { TabletView } from "./tablet-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/admin/tablet" }));

const T = tabletLabels.tr;
const off = { running: false, port: 47643, pairedDevices: 0, address: null, certificate: null, stoppedReason: null, pairing: null };
const on = { ...off, running: true, address: "192.168.1.20:47643", certificate: "A1B2-C3D4-E5F6-0718" };

function ui(routes: Parameters<typeof stubFetch>[0], initial: object = off) {
  const f = stubFetch({ "GET /api/v1/admin/tablet": () => json(200, initial), ...routes });
  renderWithSession(<TabletView labels={T} />, "admin", f as unknown as typeof fetch);
  return f;
}

describe("TabletView", () => {
  beforeEach(() => vi.stubEnv("NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE", "1"));
  afterEach(() => vi.unstubAllEnvs());

  it("starts off and turns the bridge on with a CSRF-protected request", async () => {
    const f = ui({ "POST /api/v1/admin/tablet/start": () => json(200, on) });
    expect(await screen.findByTestId("tablet-state")).toHaveTextContent(T.stopped);
    expect(screen.getByTestId("tablet-pair")).toBeDisabled();
    fireEvent.click(screen.getByTestId("tablet-start"));
    expect(await screen.findByTestId("tablet-address")).toHaveTextContent("192.168.1.20:47643");
    expect(screen.getByTestId("tablet-certificate")).toHaveTextContent("A1B2-C3D4-E5F6-0718");
    const post = f.mock.calls.find(([, i]) => i?.method === "POST")!;
    expect(headerOf(post[1], "X-CSRF-Token")).toBe("csrf-admin");
  });

  it("explains why the bridge refused to open on a Public network", async () => {
    ui({ "POST /api/v1/admin/tablet/start": () => json(409, { error: "network_not_private" }) });
    fireEvent.click(await screen.findByTestId("tablet-start"));
    expect(await screen.findByTestId("tablet-problem")).toHaveTextContent("Ortak ağda açılmaz");
  });

  it("shows a one-time pairing code with its countdown", async () => {
    ui({ "POST /api/v1/admin/tablet/pair": () => json(200, { ...on, pairing: { code: "12345678", expiresInSeconds: 300 } }) }, on);
    fireEvent.click(await screen.findByTestId("tablet-pair"));
    expect(await screen.findByTestId("tablet-code")).toHaveTextContent("12345678");
    expect(screen.getByTestId("tablet-code-left")).toHaveTextContent("sn kaldı");
  });

  it("names the reason after the bridge stopped itself", async () => {
    ui({}, { ...off, stoppedReason: "network_changed" });
    expect(await screen.findByTestId("tablet-reason")).toHaveTextContent("Ağ değiştiği için");
  });

  it("unpairs every tablet", async () => {
    ui({ "POST /api/v1/admin/tablet/revoke": () => json(200, { ...on, pairedDevices: 0 }) }, { ...on, pairedDevices: 2 });
    expect(await screen.findByTestId("tablet-devices")).toHaveTextContent("2");
    fireEvent.click(screen.getByTestId("tablet-revoke"));
    await waitFor(() => expect(screen.getByTestId("tablet-notice")).toHaveTextContent(T.revoked));
    expect(screen.getByTestId("tablet-devices")).toHaveTextContent("0");
  });

  it("is not offered outside the Windows build", () => {
    vi.stubEnv("NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE", "");
    ui({});
    expect(screen.getByTestId("tablet-windows-only")).toBeInTheDocument();
  });
});

describe("parseTabletStatus", () => {
  it("rejects a running bridge without a well-formed certificate code or a bad pairing code", () => {
    expect(parseTabletStatus(on)).not.toBeNull();
    expect(parseTabletStatus({ ...on, certificate: "abc" })).toBeNull();
    expect(parseTabletStatus({ ...on, address: null })).toBeNull();
    expect(parseTabletStatus({ ...on, pairing: { code: "12ab", expiresInSeconds: 3 } })).toBeNull();
    expect(parseTabletStatus({ ...off, running: "yes" })).toBeNull();
  });
});
