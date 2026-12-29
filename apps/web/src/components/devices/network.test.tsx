import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { networkLabels } from "@/i18n/device-network";
import { parseMemory, refreshMemory } from "@/lib/device-memory";
import { memoryOf, MEMORY_OFF, network, news, record } from "@/lib/device-memory.fixtures";
import { parseInventory, refreshInventory } from "@/lib/inventory";
import { deviceRow, environmentOf, inventoryOf, linkOf, NO_INVENTORY } from "@/lib/inventory.fixtures";
import { SNAPSHOT_IDLE } from "@/lib/live-feed.fixtures";
import * as tabletDevice from "@/lib/tablet-device";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { DevicesView } from "./devices-view";

const MEMORY = "/api/v1/network/devices";
const open = (inventory: unknown, memory: unknown = MEMORY_OFF, { role = "admin", locale = "tr" }: { role?: "admin" | "analyst"; locale?: "tr" | "en" } = {}, extra: Parameters<typeof stubFetch>[0] = {}) => {
  const f = stubFetch({ "GET /api/v1/network/inventory": () => json(200, inventory), "GET /api/v1/live/snapshot": () => json(200, SNAPSHOT_IDLE), [`GET ${MEMORY}`]: () => json(200, memory), ...extra });
  renderWithSession(<DevicesView locale={locale} />, role, f);
  return f;
};
const posts = (f: ReturnType<typeof stubFetch>) => f.mock.calls.filter(([, i]) => i?.method === "POST").map(([u, i]) => [String(u), JSON.parse(String(i?.body))]);
const kind = (over: object) => ({ classification: { kind: null, confidence: null, basis: [], conflict: false, guess: null, ...over } });
const HOME = network("a", { name: "Ev Wi-Fi", place: "home", current: true });
beforeEach(() => { refreshInventory(); refreshMemory(); });
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe("the network", () => {
  it("is shown with the person's name, and what is new is counted over the listed devices", async () => {
    const rows = ["a", "b", "c", "d"].map(c => deviceRow(`dev-${c.repeat(8)}`));
    open(inventoryOf(rows, { environment: environmentOf() }), memoryOf([record("a", { current: "dev-aaaaaaaa", name: "Telefon" }), record("b", { current: "dev-bbbbbbbb", review: "new" }), record("c", { current: "dev-cccccccc" }),
      record("x", { name: "Eski tablet", present: false }), record("y", { review: "new", present: false })], { networks: [HOME] }));
    expect(await screen.findByTestId("network-title")).toHaveTextContent("Ev Wi-Fi");
    expect(screen.getByTestId("network-facts")).toHaveTextContent("Wi-Fi ile bağlı · Ev");
    // Devices that are only remembered are not counted as if they were here.
    expect(screen.getByTestId("network-tally")).toHaveTextContent("1 yeni cihaz1 daha önce tanımladığınız cihaz");
  });

  it("while it is learned or nothing is remembered no number of new devices is claimed", async () => {
    open(inventoryOf([deviceRow("dev-aaaa1111")], { environment: environmentOf() }), memoryOf([], { network: { known: true, learning: true }, networks: [network("a", { current: true })] }));
    expect(await screen.findByTestId("network-tally-off")).toHaveTextContent("Bu ağ öğreniliyor");
    expect(screen.queryByTestId("network-tally")).toBeNull();
    expect(screen.getByTestId("network-title")).toHaveTextContent("Adsız Wi-Fi ağı");
  });

  it.each([
    [linkOf({ medium: "ethernet" }), "Adsız kablolu ağ", null], [linkOf({ medium: "mobile" }), "Mobil bağlantı", null],
    [linkOf({ hotspot: "iphone" }), "Adsız Wi-Fi ağı", "Bu bir tahmindir"],
  ])("names the kind of connection %#", async (link, title, guess) => {
    open(inventoryOf([], { environment: environmentOf({ links: [link] }) }));
    expect(await screen.findByTestId("network-title")).toHaveTextContent(title);
    if (guess) expect(screen.getByTestId("network-hotspot")).toHaveTextContent(guess); else expect(screen.queryByTestId("network-hotspot")).toBeNull();
  });

  it("tells about a VPN, and that none seen is not none", async () => {
    open(inventoryOf([], { environment: environmentOf({ vpn: { seen: true, carries: "all" } }) }));
    expect(await screen.findByTestId("network-vpn")).toHaveTextContent("VPN’in arkasını göstermez");
    refreshInventory();
    document.body.innerHTML = "";
    open(inventoryOf([], { environment: environmentOf() }));
    expect(await screen.findByTestId("network-more")).toHaveTextContent("tanınmayan bir VPN buradan anlaşılamaz");
    expect(screen.queryByTestId("network-vpn")).toBeNull();
  });

  it("after a move the old name and numbers are not put on the new network", async () => {
    const sources = { traffic: { state: "ok", reason: null }, windows_neighbors: { state: "blocked", reason: "network_changed" }, router_client_list: { state: "off", reason: null } };
    open(inventoryOf([], { sources, environment: environmentOf() }), memoryOf([], { networks: [HOME], network: null, counts: null }));
    expect(await screen.findByTestId("network-left")).toHaveTextContent("Ağ değişti");
    expect(screen.getByTestId("network-title")).not.toHaveTextContent("Ev Wi-Fi");
    expect(screen.queryByTestId("network-tally")).toBeNull();
    expect(screen.getByTestId("source-windows_neighbors")).toHaveTextContent("Başka bir ağa geçildi.");
  });

  it("an access point that keeps devices apart is not called an empty network", async () => {
    open(inventoryOf([deviceRow("dev-gate0001", "observed_recently", { roles: ["gateway"] })], { onlyGateway: true, environment: environmentOf() }));
    expect(await screen.findByTestId("network-only-gateway")).toHaveTextContent("ağda kimse yok demek değildir");
  });

  it("without monitoring the connection is still named; an unreadable one is not called offline", async () => {
    open({ ...NO_INVENTORY, environment: environmentOf({ links: [linkOf({ watched: false })] }) });
    expect(await screen.findByTestId("network-title")).toHaveTextContent("Adsız Wi-Fi ağı");
    document.body.innerHTML = ""; refreshInventory();
    open({ ...NO_INVENTORY, environment: environmentOf({ state: "unavailable", links: null, vpn: null, readAt: null }) });
    expect(await screen.findByTestId("network-title")).toHaveTextContent("Ağ bilgisi okunamadı");
  });

  it("the person names it", async () => {
    const f = open(inventoryOf([], { environment: environmentOf() }), memoryOf([], { networks: [network("a", { current: true })] }), {}, { [`POST ${MEMORY}/network`]: () => json(200, { id: "net-a" }) });
    fireEvent.click(await screen.findByTestId("network-edit"));
    fireEvent.change(screen.getByTestId("network-name"), { target: { value: "Ev Wi-Fi" } });
    fireEvent.change(screen.getByTestId("network-place"), { target: { value: "home" } });
    fireEvent.click(screen.getByTestId("network-save"));
    await waitFor(() => expect(posts(f)).toEqual([[`${MEMORY}/network`, { id: "net-a", name: "Ev Wi-Fi", place: "home" }]]));
    await waitFor(() => expect(screen.queryByTestId("network-editor")).toBeNull());
  });
});

describe("networks on record and the history", () => {
  const data = memoryOf([record("a", { name: "Salon TV", network: "net-a" } as object)], { networks: [HOME, network("b", { devices: 3, medium: "ethernet" })],
    events: [news("1", { count: 2, private: 1, devices: ["rec-a", "rec-gone"] }), news("2", { network: "net-b", kind: "network_first", seenAt: "2026-12-24T10:00:00Z", told: false })] });

  it("shows what was told, where, and whether it was looked at", async () => {
    open(NO_INVENTORY, data);
    const [first, second] = await screen.findAllByTestId("event-row");
    expect(first).toHaveTextContent("2 yeni cihaz görüldü");
    expect(first).toHaveTextContent("Ev Wi-Fi");
    expect(first).toHaveTextContent("bakılmadı · 1 tanesi gizli adres kullanıyor");
    expect(first).toHaveTextContent("Salon TV, silinmiş kayıt");
    expect(second).toHaveTextContent("Bu ağ ilk kez görüldü");
    expect(second).toHaveTextContent("Adsız kablolu ağ");
  });

  it("forgets one network after asking, and never from a tablet", async () => {
    const f = open(NO_INVENTORY, data, {}, { [`POST ${MEMORY}/forget`]: () => json(200, { forgotten: 3 }) });
    fireEvent.click((await screen.findAllByTestId("network-forget"))[1]!);
    expect(posts(f)).toEqual([]);
    expect(screen.getByTestId("network-confirm")).toHaveTextContent("3 cihaz kaydı");
    fireEvent.click(screen.getByTestId("network-confirm-yes"));
    await waitFor(() => expect(posts(f)).toEqual([[`${MEMORY}/forget`, { network: "net-b" }]]));
  });

  it("a tablet may rename and not forget", async () => {
    vi.spyOn(tabletDevice, "useTabletDevice").mockReturnValue(true as never);
    open(NO_INVENTORY, data);
    expect(await screen.findAllByTestId("network-row-edit")).toHaveLength(2);
    expect(screen.queryByTestId("network-forget")).toBeNull();
  });
});

describe("the kind of a device", () => {
  const detail = async (row: object, rec: Parameters<typeof record>[1] | null = null, locale: "tr" | "en" = "tr") => {
    open(inventoryOf([deviceRow("dev-aaaa1111", "observed_recently", row)]), rec ? memoryOf([record("a", { current: "dev-aaaa1111", ...rec })]) : MEMORY_OFF, { locale });
    fireEvent.click(await screen.findByTestId("map-device"));
    return screen.getByTestId("detail-kind");
  };
  it("comes with its ground and how sure it is", async () => {
    expect(await detail(kind({ kind: "printer", confidence: "strong", basis: ["windows_printer"] }))).toHaveTextContent("YazıcıGüçlü kanıt: bu Windows’ta yazıcı olarak kurulu");
  });
  it("a maker alone is a guess beside 'not known'", async () => {
    const at = await detail({ ...kind({ guess: "smart_home" }), maker: "Invented Plugs Ltd." });
    expect(at).toHaveTextContent("BilinmeyenTahmin: Akıllı ev cihazı olabilir");
    expect(screen.getByTestId("detail-maker")).toHaveTextContent("tek başına göstermez");
  });
  it("the person's word stays above later evidence", async () => {
    expect(await detail(kind({ kind: "printer", confidence: "strong", basis: ["windows_printer"] }), { kind: "other", kindBasis: "person" })).toHaveTextContent("DiğerKesin: siz yazdınız");
  });
  it("sources that disagree now outweigh what was found before", async () => {
    expect(await detail(kind({ conflict: true, basis: ["service", "client_list"] }), { kind: "printer", kindBasis: "service", kindConfidence: "probable" }, "en")).toHaveTextContent("Not knownThe sources name different kinds");
  });
  it("a probable kind says so in the list as well", async () => {
    open(inventoryOf([deviceRow("dev-aaaa1111", "observed_recently", kind({ kind: "computer", confidence: "probable", basis: ["service"] }))]));
    fireEvent.click(await screen.findByTestId("devices-as-list"));
    expect(within(screen.getByTestId("device-list")).getByTestId("device-row")).toHaveTextContent("Bilgisayar (olası)");
  });
});

describe("contracts of MASTER-12B", () => {
  it("refuse a connection, network, notice or kind out of contract", () => {
    for (const bad of [environmentOf({ links: [linkOf({ medium: "carrier pigeon" })] }), environmentOf({ links: null }), environmentOf({ vpn: { carries: "some" } }), environmentOf({ changes: [{ at: "x", what: "y" }] })])
      expect(parseInventory(inventoryOf([], { environment: bad }))).toBeNull();
    for (const bad of [{ kind: "printer" }, { kind: "printer", confidence: "guess", basis: ["maker"] }, { kind: "printer", confidence: "probable", basis: [] }])
      expect(parseInventory(inventoryOf([deviceRow("dev-a", "observed_recently", kind(bad))]))).toBeNull();
    for (const bad of [{ networks: [network("a", { place: "moon" })] }, { events: [news("a", { kind: "attack" })] }, { events: null }]) expect(parseMemory(memoryOf([], bad))).toBeNull();
    expect(parseInventory(inventoryOf([]))!.environment).toBeNull();
  });
  it("fit the answers of the product's own server code", () => {
    const file = (name: string): object => JSON.parse(readFileSync(resolve(process.cwd(), "../../docs/evidence/master-12", name), "utf8")) as object;
    expect(parseInventory(inventoryOf([], { environment: file("network-demo.json") }))!.environment).toMatchObject({ state: "ok", vpn: { carries: "all" }, links: [{ medium: "wifi", watched: true }] });
    expect(parseMemory(file("devices-demo.json"))!.networks[0]).toMatchObject({ name: "Demo network", place: "home", current: true });
  });
  it("both languages have every text", () => {
    const keys = (o: object): string[] => Object.entries(o).flatMap(([k, v]) => (typeof v === "object" ? keys(v as object).map(x => `${k}.${x}`) : [k]));
    expect(keys(networkLabels.en)).toEqual(keys(networkLabels.tr));
  });
});
