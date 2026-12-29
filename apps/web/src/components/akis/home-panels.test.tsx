import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SNAPSHOT_IDLE } from "@/lib/live-feed.fixtures";
import type { LiveSnapshot } from "@/lib/live-network";
import { renderWithSession, stubFetch } from "@/test-utils";

import { HomePanels } from "./home-panels";

vi.mock("next/navigation", () => ({ usePathname: () => "/live" }));

const idle = SNAPSHOT_IDLE as unknown as LiveSnapshot;
const flow = (over: object) => ({ protocol: "TCP", sourcePort: 51000, destinationPort: 443, packets: 4, bytes: 1500, durationSeconds: 1, lastSeen: "2026-12-29T10:00:00Z", source: "IPv4 local · aaaaaaaa", destination: "IPv4 peer · bbbbbbbb", ...over });
const running = { ...idle, mode: "real_live", session: { ...idle.session, state: "running", captureSource: "live", packets: 40, bytes: 9000 },
  connections: { active: 2, evicted: 0, restricted: false, items: [flow({}), flow({ destination: "IPv4 peer · cccccccc", destinationPort: 5000 })] },
  devices: { ...idle.devices, items: [{ tag: "IPv4 local · aaaaaaaa", role: "local", addressClass: "private" }, { tag: "IPv4 peer · bbbbbbbb", role: "peer", addressClass: "public" }] } } as unknown as LiveSnapshot;
const show = (snap: LiveSnapshot, on: boolean, admin = true, f = stubFetch({})) => { renderWithSession(<HomePanels snap={snap} locale="tr" running={on} stale={false} admin={admin} />, admin ? "admin" : "analyst", f); return f; };

describe("the short answers below the button", () => {
  it("while nothing is monitored: no chart, no device number, no claim of safety", async () => {
    show(idle, false);
    expect(screen.queryByTestId("home-chart")).toBeNull();
    expect(screen.queryByTestId("home-devices")).toBeNull();
    expect(screen.getByTestId("monitor-last")).toHaveTextContent("İzleme başlayınca");
    expect(screen.getByTestId("home-panels")).not.toHaveTextContent(/güvendesiniz/i);
  });

  it("names a connection by its service and tells its place only when the address table knows it", () => {
    show(running, true);
    const rows = within(screen.getByTestId("home-moves")).getAllByRole("listitem");
    expect(rows[0]).toHaveTextContent("Güvenli webinternet · TCP");
    expect(rows[1]).toHaveTextContent("Kapı 5000TCP");
  });

  it("an analyst sees shares of protocols, and is asked for no score of a model", async () => {
    const f = show({ ...running, connections: { ...running.connections, items: [], restricted: true }, protocols: [{ protocol: "TCP", packets: 30, share: 0.75 }] }, true, false);
    expect(screen.getByTestId("home-moves")).toHaveTextContent("TCP%75");
    expect(screen.getByTestId("home-ai")).toHaveTextContent("yalnız bilgisayardaki yönetici");
    await waitFor(() => expect(f.mock.calls.length).toBeGreaterThan(0));
    expect(f.mock.calls.some(([u]) => String(u).includes("/ml/lesson"))).toBe(false);
  });
});
