import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { refreshMemory } from "@/lib/device-memory";
import * as tabletDevice from "@/lib/tablet-device";
import { MEMORY_OFF, memoryOf, record } from "@/lib/device-memory.fixtures";
import { refreshInventory } from "@/lib/inventory";
import { deviceRow, inventoryOf, NO_INVENTORY, section } from "@/lib/inventory.fixtures";
import { SNAPSHOT_IDLE } from "@/lib/live-feed.fixtures";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { DevicesView } from "./devices-view";

const routes = (answer: () => unknown, extra: Parameters<typeof stubFetch>[0] = {}) => stubFetch({
  "GET /api/v1/network/inventory": () => json(200, answer()), "GET /api/v1/live/snapshot": () => json(200, SNAPSHOT_IDLE), ...extra });
const posts = (f: ReturnType<typeof stubFetch>) => f.mock.calls.filter(([, i]) => i?.method === "POST").map(([u, i]) => [String(u), JSON.parse(String(i?.body))]);
const show = (answer: unknown, role: "admin" | "analyst" = "admin", locale: "tr" | "en" = "tr") => {
  const f = routes(() => answer);
  return { f, ...renderWithSession(<DevicesView locale={locale} />, role, f) };
};
beforeEach(() => { refreshInventory(); refreshMemory(); });
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

const MEMORY = "/api/v1/network/devices";
const withMemory = (rows: object[], memory: unknown, extra: Parameters<typeof stubFetch>[0] = {}, locale: "tr" | "en" = "tr", over: object = {}) => {
  const f = routes(() => inventoryOf(rows, over), { [`GET ${MEMORY}`]: () => json(200, memory), ...extra });
  return { f, ...renderWithSession(<DevicesView locale={locale} />, "admin", f) };
};
const BY_CACHE = { identity: { randomized: false, ambiguity: null, conflict: null }, evidence: [{ source: "windows_neighbors", state: "observed_recently", detail: "x", observedAt: null, readAt: "2026-12-24T10:00:00Z", validUntil: null }] };

describe("devices", () => {
  it("without a session there is no list and no number, and nothing is switched on", async () => {
    const { f } = show(NO_INVENTORY);
    expect(await screen.findByTestId("devices-idle")).toHaveTextContent("Liste, izleme başlayınca oluşur.");
    expect(screen.queryByTestId("devices-seen")).toBeNull();
    expect(screen.queryByTestId("device-map")).toBeNull();
    expect(posts(f)).toEqual([]);
  });

  it("an unreadable list is not an empty network", async () => {
    renderWithSession(<DevicesView locale="tr" />, "admin", stubFetch({ "GET /api/v1/network/inventory": () => json(503, { error: "unavailable" }), "GET /api/v1/live/snapshot": () => json(200, SNAPSHOT_IDLE) }));
    expect(await screen.findByTestId("devices-failed")).toHaveTextContent("cihaz olmadığı anlamına gelmez");
    expect(document.body.textContent).not.toMatch(/0 cihaz/);
  });

  it("says how many it saw and that the total is not known", async () => {
    show(inventoryOf([deviceRow("dev-aaaa1111"), deviceRow("dev-bbbb2222", "cache_only", { traffic: null })]));
    expect(await screen.findByTestId("devices-seen")).toHaveTextContent("2 cihaz gözlemlendi");
    expect(screen.getByTestId("devices-total")).toHaveAttribute("data-known", "false");
    expect(screen.getByTestId("devices-total")).toHaveTextContent("toplam cihaz sayısı bilinmiyor");
  });

  it("gives the total only when a current complete list says it, zero included", async () => {
    const answer = (total: number) => inventoryOf([], { connectedClients: { total, asOf: "2026-12-24T10:00:00Z" },
      sources: { ...inventoryOf([]).sources, router_client_list: { state: "ok", reason: null, readAt: "2026-12-24T10:00:00Z", complete: true, listed: total } } });
    const first = show(answer(0), "admin", "en");
    expect(await screen.findByTestId("devices-total")).toHaveAttribute("data-known", "true");
    expect(screen.getByTestId("devices-total")).toHaveTextContent("0");
    first.unmount();
  });

  it("keeps internet addresses apart from devices", async () => {
    const answer = inventoryOf([deviceRow("dev-aaaa1111")]);
    show({ ...answer, sections: { ...answer.sections, internetEndpoints: section([deviceRow("dev-net1"), deviceRow("dev-net2")]) } });
    expect(await screen.findByTestId("devices-seen")).toHaveTextContent("1 cihaz gözlemlendi");
    fireEvent.click(screen.getByTestId("devices-view-internet"));
    expect(screen.getByTestId("devices")).toHaveTextContent("Bunlar cihaz değil, internet adresleridir.");
    expect(screen.getAllByTestId("device-row")).toHaveLength(2);
    expect(screen.queryByTestId("device-map")).toBeNull();
  });

  it("the map and the list hold the same devices, and both follow the search", async () => {
    show(inventoryOf(Array.from({ length: 10 }, (_, i) => deviceRow(`dev-${String(i).padStart(4, "0")}`))));
    expect(await screen.findAllByTestId("map-device")).toHaveLength(10);
    expect(screen.queryByTestId("map-crowded")).toBeNull();
    fireEvent.click(screen.getByTestId("devices-as-list"));
    expect(screen.getAllByTestId("device-row")).toHaveLength(10);
    fireEvent.change(screen.getByTestId("devices-search"), { target: { value: "0007" } });
    expect(screen.getAllByTestId("device-row")).toHaveLength(1);
    fireEvent.change(screen.getByTestId("devices-search"), { target: { value: "yok" } });
    expect(screen.getByTestId("devices-empty")).toBeInTheDocument();
  });

  it.each([50, 256])("%i devices: groups first; every group opens and closes, and every device can be reached", async n => {
    const kinds = [{ kind: "phone", confidence: "strong", basis: ["service"], conflict: false, guess: null }, null];
    show(inventoryOf([deviceRow("dev-gate", "observed_recently", { roles: ["gateway"] }), ...Array.from({ length: n - 1 }, (_, i) => deviceRow(`dev-${String(i).padStart(4, "0")}`, "observed_recently", { classification: kinds[i % 2] }))]));
    const groups = await screen.findAllByTestId("map-group");
    expect(groups).toHaveLength(2);
    expect(screen.getAllByTestId("map-device")).toHaveLength(1);   // the gateway stays in sight
    expect(groups.reduce((sum, g) => sum + Number(g.querySelector(".nm-icon")!.textContent), 0)).toBe(n - 1);
    fireEvent.click(groups[0]!);
    fireEvent.click(screen.getByTestId("map-chip-unknown"));
    expect(screen.queryByTestId("map-group")).toBeNull();
    expect(screen.getAllByTestId("map-device")).toHaveLength(n);
    fireEvent.click(screen.getByTestId("map-chip-phone"));
    expect(screen.getAllByTestId("map-group")).toHaveLength(1);
    fireEvent.click(screen.getByTestId("map-centre"));
    expect(screen.getAllByTestId("map-group")).toHaveLength(2);
    fireEvent.click(screen.getByTestId("devices-as-list"));
    expect(screen.getAllByTestId("device-row")).toHaveLength(n);
  });

  it("a search lights up what it found, opens its group and leaves the rest dim", async () => {
    show(inventoryOf(Array.from({ length: 40 }, (_, i) => deviceRow(`dev-${String(i).padStart(4, "0")}`, "observed_recently", { classification: i % 2 ? { kind: "tv", confidence: "strong", basis: ["service"], conflict: false, guess: null } : null }))));
    await screen.findAllByTestId("map-group");
    fireEvent.change(screen.getByTestId("devices-search"), { target: { value: "0007" } });
    expect(screen.getAllByTestId("map-group")).toHaveLength(1);
    expect(screen.getAllByTestId("map-device").filter(m => !m.dataset.dim)).toHaveLength(1);
  });

  it("shows the internet apart from the devices, and lets one address be opened", async () => {
    const answer = inventoryOf([deviceRow("dev-aaaa1111")]);
    show({ ...answer, sections: { ...answer.sections, internetEndpoints: section([deviceRow("ep-net1"), deviceRow("ep-net2")]) } });
    fireEvent.click(await screen.findByTestId("map-internet"));
    expect(screen.getAllByTestId("map-device")).toHaveLength(1);
    fireEvent.click(screen.getAllByTestId("map-endpoint")[0]!);
    expect(screen.getByTestId("map-panel")).toHaveTextContent("Adres NET1");
  });

  it("sorts and groups the list; a direction that was not measured is not shown", async () => {
    show(inventoryOf([deviceRow("dev-aaaa1111", "observed_recently", { traffic: { packets: 3, bytes: 100, sentBytes: 40 } }), deviceRow("dev-bbbb2222", "observed_recently", { traffic: { packets: 9, bytes: 9000 } })]));
    fireEvent.click(await screen.findByTestId("devices-as-list"));
    expect(screen.getAllByTestId("device-row")[0]).toHaveTextContent("AAAA");
    fireEvent.change(screen.getByTestId("devices-sort"), { target: { value: "traffic" } });
    expect(screen.getAllByTestId("device-row")[0]).toHaveTextContent("BBBB");
    fireEvent.click(screen.getAllByTestId("device-row")[0]!.querySelector("button")!);
    expect(screen.queryByTestId("detail-in")).toBeNull();
    fireEvent.click(screen.getAllByTestId("device-row")[1]!.querySelector("button")!);
    expect(screen.getByTestId("detail-in")).toHaveTextContent("40");
    expect(screen.getByTestId("detail-out")).toHaveTextContent("60");
  });

  it("draws a line only where traffic was seen, and says that the topology is not known", async () => {
    show(inventoryOf([deviceRow("dev-aaaa1111"), deviceRow("dev-bbbb2222", "cache_only", { traffic: null })]));
    await screen.findAllByTestId("map-device");
    expect(screen.getAllByTestId("map-line")).toHaveLength(1);
    expect(screen.getByTestId("map-topology")).toHaveTextContent("nasıl bağlandığı bilinmiyor");
  });

  it("a line glows only after a reading in which its traffic grew", async () => {
    let bytes = 3400, at = "2026-12-24T10:00:00Z";
    const rows = () => [deviceRow("dev-aaaa1111", "observed_recently", { traffic: { packets: 12, bytes } }), deviceRow("dev-bbbb2222")];
    renderWithSession(<DevicesView locale="tr" />, "admin", routes(() => inventoryOf(rows(), { observedAt: at })));
    await waitFor(() => expect(screen.getAllByTestId("map-line")).toHaveLength(2));
    expect(screen.getAllByTestId("map-line").filter(l => l.dataset.live)).toHaveLength(0);
    bytes = 9900; at = "2026-12-24T10:00:10Z";
    act(refreshInventory);
    await waitFor(() => expect(screen.getAllByTestId("map-line").filter(l => l.dataset.live)).toHaveLength(1));
    at = "2026-12-24T10:00:20Z";
    act(refreshInventory);
    await waitFor(() => expect(screen.getAllByTestId("map-line").filter(l => l.dataset.live)).toHaveLength(0));
  });

  it("zooms with buttons and keys, stays in its frame and comes back to the centre", async () => {
    show(inventoryOf([deviceRow("dev-aaaa1111"), deviceRow("dev-bbbb2222"), deviceRow("dev-cccc3333")]));
    const marks = await screen.findAllByTestId("map-device"), layer = screen.getByTestId("map-layer");
    expect(marks.filter(m => m.tabIndex === 0)).toHaveLength(1);   // one stop for the Tab key, arrows go on from there
    marks[0]!.focus();
    fireEvent.keyDown(marks[0]!, { key: "ArrowRight" });
    expect(document.activeElement).toBe(marks[1]);
    fireEvent.keyDown(marks[1]!, { key: "ArrowLeft" });
    fireEvent.keyDown(marks[0]!, { key: "End" });
    expect(document.activeElement).toBe(marks[2]);
    fireEvent.keyDown(marks[2]!, { key: "+" });
    expect(Number(layer.dataset.zoom)).toBeGreaterThan(1);
    for (let i = 0; i < 9; i += 1) fireEvent.click(screen.getByTestId("map-zoom-in"));
    expect(Number(layer.dataset.zoom)).toBeGreaterThan(1.8);
    expect(screen.getByTestId("map-zoom-in")).toBeDisabled();
    fireEvent.click(screen.getByTestId("map-centre"));
    expect(layer.dataset.zoom).toBe("1.00");
    expect(screen.getByTestId("map-centre")).toBeDisabled();
  });

  it("a full table is this list's limit, not the size of the network", async () => {
    const answer = inventoryOf([deviceRow("dev-aaaa1111")]);
    show({ ...answer, sections: { ...answer.sections, networkDevices: section([deviceRow("dev-aaaa1111")], 44) } });
    expect(await screen.findByTestId("devices-limit")).toHaveTextContent("44");
  });

  it("opens one device: two addresses, a source each, no invented traffic; a new session clears it", async () => {
    const two = deviceRow("dev-aaaa1111", "cache_only", { traffic: null, addresses: [{ tag: "IPv4 local · a1", version: 4, scope: "private" }, { tag: "IPv6 local · a2", version: 6, scope: "link_local" }] });
    let answer: unknown = inventoryOf([two]);
    renderWithSession(<DevicesView locale="tr" />, "admin", routes(() => answer));
    fireEvent.click(await screen.findByTestId("map-device"));
    const detail = screen.getByTestId("device-detail");
    expect(detail).toHaveTextContent("IPv4 local · a1");
    expect(detail).toHaveTextContent("IPv6 local · a2");
    expect(detail).not.toHaveTextContent(/\b0 B\b|null|undefined|NaN/);
    answer = inventoryOf([deviceRow("dev-cccc3333")], { session: { id: "s-2", source: "live" } });
    refreshInventory();
    await waitFor(() => expect(screen.queryByTestId("device-detail")).toBeNull());
  });

  it("gives an analyst the counts and no switch", async () => {
    const answer = inventoryOf([]);
    const hidden = (n: number) => ({ listed: n, shown: 0, left: 0, items: null, byState: { observed_recently: n } });
    show({ ...answer, restricted: true, sections: { networkDevices: hidden(3), localEndpoints: hidden(0), internetEndpoints: hidden(9), otherNetworks: hidden(0) } }, "analyst");
    expect(await screen.findByTestId("devices-restricted")).toBeInTheDocument();
    expect(screen.getByTestId("devices-seen")).toHaveTextContent("3 cihaz gözlemlendi");
    expect(screen.queryByTestId("device-source-switch")).toBeNull();
    expect(screen.queryByTestId("device-row")).toBeNull();
  });

  it("optional sources are off, and open only with a choice and every statement ticked", async () => {
    const f = routes(() => inventoryOf([]), { "POST /api/v1/network/inventory/switch": () => json(200, {}) });
    renderWithSession(<DevicesView locale="tr" />, "admin", f);
    const list = await screen.findByTestId("device-sources");
    await waitFor(() => expect(within(list).getByTestId("source-windows_neighbors")).toHaveAttribute("data-state", "off"));
    const enable = screen.getByTestId("sources-enable");
    fireEvent.click(screen.getByTestId("want-windows_neighbors"));
    for (const a of ["ownOrPermittedNetwork", "householdInformed"]) fireEvent.click(screen.getByTestId(`source-ack-${a}`));
    expect(enable).toBeDisabled();
    fireEvent.click(screen.getByTestId("source-ack-readOnlyNoScan"));
    expect(posts(f)).toEqual([]);
    fireEvent.click(enable);
    await waitFor(() => expect(posts(f)).toEqual([["/api/v1/network/inventory/switch", { enabled: true, sources: ["windows_neighbors"],
      acknowledgements: { ownOrPermittedNetwork: true, householdInformed: true, readOnlyNoScan: true } }]]));
  });

  it("gives five numbers apart and never a zero for what is not known", async () => {
    const counts = { unit: "hardware_address", confirmed: 0, present: 2, unclear: 1, listed: 3 };
    withMemory([deviceRow("dev-aaaa1111"), deviceRow("dev-bbbb2222"), deviceRow("dev-cccc3333", "cache_only")], MEMORY_OFF, {}, "tr", { counts });
    await waitFor(() => expect(screen.getByTestId("count-before")).toHaveTextContent("Cihaz hafızası kapalı"));
    expect(screen.getByTestId("count-present")).toHaveTextContent("2");
    expect(screen.getByTestId("count-unclear")).toHaveTextContent("1");
    for (const id of ["confirmed", "before", "fresh"]) {
      expect(screen.getByTestId(`count-${id}`)).toHaveAttribute("data-known", "false");
      expect(screen.getByTestId(`count-${id}`)).toHaveTextContent("Bilinmiyor");
      expect(screen.getByTestId(`count-${id}`)).not.toHaveTextContent("0");
    }
    expect(screen.getByTestId("own-computer")).toHaveTextContent("IPv4 local · self");
    expect(screen.getByTestId("devices-as-of")).toHaveTextContent(/\d\d:\d\d:\d\d/);
  });

  it.each([["tr", "daha önce görülmeyen bir cihaz"], ["en", "not seen before"]] as const)("tells about a new device once, without calling it an attack (%s)", async (locale, words) => {
    let review: "new" | "reviewed" = "new";
    const f = routes(() => inventoryOf([deviceRow("dev-aaaa1111", "observed_recently", BY_CACHE)]), {
      [`GET ${MEMORY}`]: () => json(200, memoryOf([record("a", { review, current: "dev-aaaa1111" })])),
      [`POST ${MEMORY}/review`]: () => { review = "reviewed"; return json(200, {}); } });
    renderWithSession(<DevicesView locale={locale} />, "admin", f);
    const notice = await screen.findByTestId("new-device");
    expect(notice).toHaveTextContent(words);
    expect(notice).toHaveTextContent(locale === "tr" ? "saldırı olduğunu göstermez" : "does not make it an attack");
    fireEvent.click(screen.getByTestId("new-device-look"));
    expect(screen.getByTestId("detail-fresh")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("new-device-seen"));
    await waitFor(() => expect(screen.queryByTestId("new-device")).toBeNull());
    expect(posts(f)).toEqual([[`${MEMORY}/review`, { ids: ["rec-a"] }]]);
    act(refreshMemory);
    await waitFor(() => expect(f.mock.calls.filter(([u]) => String(u) === MEMORY).length).toBeGreaterThan(2));
    expect(screen.queryByTestId("new-device")).toBeNull();
  });

  it("names a device, says who said its kind, and sends only what was changed", async () => {
    const { f } = withMemory([deviceRow("dev-aaaa1111", "observed_recently", BY_CACHE)], memoryOf([record("a", { current: "dev-aaaa1111", name: "Salon", kind: "tv", kindBasis: "person", known: true })]),
      { [`POST ${MEMORY}/describe`]: () => json(200, {}) });
    await waitFor(() => expect(screen.getByTestId("map-device")).toHaveTextContent("Salon"));
    fireEvent.click(screen.getByTestId("map-device"));
    expect(screen.getByTestId("detail-kind")).toHaveTextContent("Akıllı televizyonKesin: siz yazdınız");
    expect(screen.getByTestId("detail-reliability")).toHaveTextContent("sabit donanım adresi");
    expect(screen.getByTestId("edit-save")).toBeDisabled();
    fireEvent.change(screen.getByTestId("edit-note"), { target: { value: "Duvarda" } });
    fireEvent.click(screen.getByTestId("edit-save"));
    await screen.findByTestId("edit-saved");
    expect(posts(f)).toEqual([[`${MEMORY}/describe`, { id: "rec-a", note: "Duvarda" }]]);
  });

  it("without evidence the kind stays unknown; the gateway is a router by its role", async () => {
    withMemory([deviceRow("dev-aaaa1111"), deviceRow("dev-gate", "observed_recently", { roles: ["gateway"] })], MEMORY_OFF);
    const [gate, other] = await screen.findAllByTestId("map-device");
    fireEvent.click(other!);
    expect(screen.getByTestId("detail-kind")).toHaveTextContent("BilinmeyenYeterli kanıt yok");
    expect(screen.getByTestId("detail-first")).toHaveTextContent("Cihaz hafızası kapalı");
    fireEvent.click(gate!);
    expect(screen.getByTestId("detail-kind")).toHaveTextContent("Ağ geçidi");
  });

  it("a known device keeps its alerts, and its open connections are listed", async () => {
    const tag = "IPv4 local · 1111", event = { id: "ev-1", source: "live", detector: "x", severity: "high", status: "open", attackType: null, rule: null, mitre: [], firstSeen: null, lastSeen: "2026-12-24T10:00:00Z", occurrences: 1, incidentId: null, destinationPort: null, sourceEndpoint: tag };
    const flow = { protocol: "TCP", sourcePort: 50111, destinationPort: 443, packets: 3, bytes: 900, durationSeconds: 2, lastSeen: "2026-12-24T10:00:00Z", source: "IPv4 local · self", destination: tag };
    withMemory([deviceRow("dev-aaaa1111", "observed_recently", BY_CACHE)], memoryOf([record("a", { current: "dev-aaaa1111", known: true })]),
      { "GET /api/v1/live/snapshot": () => json(200, { ...SNAPSHOT_IDLE, events: { ...SNAPSHOT_IDLE.events, items: [event] }, connections: { ...SNAPSHOT_IDLE.connections, items: [flow] } }) });
    fireEvent.click(await screen.findByTestId("map-device"));
    await waitFor(() => expect(within(screen.getByTestId("device-detail")).getByRole("link", { name: "Uyarıyı aç" })).toHaveAttribute("href", "/threats?alert=ev-1"));
    expect(screen.getByTestId("device-detail")).toHaveTextContent("uyarıları susturulmaz");
    expect(screen.getByTestId("detail-connections")).toHaveTextContent("TCP · Kapı 443");
    expect(screen.getByTestId("to-review")).toHaveTextContent("uyarısı olan 1 cihaz");
    fireEvent.click(screen.getByTestId("show-check"));
    expect(screen.getByTestId("devices-filter")).toHaveValue("check");
    expect(screen.getAllByTestId("map-device")).toHaveLength(1);
  });

  it("filters by kind and by what the person said", async () => {
    withMemory([deviceRow("dev-aaaa1111"), deviceRow("dev-bbbb2222")], memoryOf([record("a", { current: "dev-aaaa1111", kind: "phone", kindBasis: "person", known: true })]));
    await waitFor(() => expect(within(screen.getByTestId("devices-filter")).getByRole("option", { name: "Telefon" })).toBeInTheDocument());
    for (const [value, n] of [["phone", 1], ["noKind", 1], ["known", 1], ["unfamiliar", 1], ["traffic", 2]] as const) {
      fireEvent.change(screen.getByTestId("devices-filter"), { target: { value } });
      expect(screen.getAllByTestId("map-device")).toHaveLength(n);
    }
    fireEvent.change(screen.getByTestId("devices-filter"), { target: { value: "new" } });
    expect(screen.getByTestId("devices-empty")).toHaveTextContent("Bu seçime uyan cihaz yok");
  });

  it("the memory opens only with both statements, and deleting everything asks first", async () => {
    let memory: unknown = MEMORY_OFF;
    const f = routes(() => inventoryOf([]), { [`GET ${MEMORY}`]: () => json(200, memory), [`POST ${MEMORY}/settings`]: () => { memory = memoryOf([record("a", { name: "Eski" })]); return json(200, {}); }, [`POST ${MEMORY}/forget`]: () => json(200, {}) });
    renderWithSession(<DevicesView locale="tr" />, "admin", f);
    fireEvent.click(await screen.findByTestId("memory-ack-householdInformed"));
    expect(screen.getByTestId("memory-enable")).toBeDisabled();
    fireEvent.click(screen.getByTestId("memory-ack-storedOnThisComputer"));
    fireEvent.click(screen.getByTestId("memory-enable"));
    await screen.findByTestId("memory-row");
    expect(screen.getByTestId("memory-needs")).toBeInTheDocument();
    expect(screen.getByTestId("memory-keep")).toHaveTextContent("90 gün");
    fireEvent.click(screen.getByTestId("memory-forget-all"));
    expect(posts(f)).toHaveLength(1);
    fireEvent.click(screen.getByTestId("memory-confirm-yes"));
    await waitFor(() => expect(posts(f)[1]).toEqual([`${MEMORY}/forget`, { all: true }]));
    expect(posts(f)[0]).toEqual([`${MEMORY}/settings`, { remember: true, notify: true, acknowledgements: { householdInformed: true, storedOnThisComputer: true } }]);
  });

  it("a memory that cannot be read is not a network without new devices", async () => {
    withMemory([deviceRow("dev-aaaa1111")], null, { [`GET ${MEMORY}`]: () => json(503, { error: "x" }) });
    expect(await screen.findByTestId("memory-failed")).toHaveTextContent("anlamına gelmez");
    expect(screen.getByTestId("count-fresh")).toHaveTextContent("Hafıza okunamadı");
  });

  it("never asks for the memory as an analyst, and drops one account's answer for the next", async () => {
    const mine = withMemory([deviceRow("dev-aaaa1111", "observed_recently", BY_CACHE)], memoryOf([record("a", { current: "dev-aaaa1111", name: "Gizli ad" })]));
    await waitFor(() => expect(screen.getByTestId("map-device")).toHaveTextContent("Gizli ad"));
    mine.unmount();
    const { f } = show(inventoryOf([deviceRow("dev-aaaa1111")]), "analyst");
    await screen.findAllByTestId("map-device");
    expect(document.body.textContent).not.toContain("Gizli ad");
    expect(screen.queryByTestId("device-memory")).toBeNull();
    expect(f.mock.calls.some(([u]) => String(u).startsWith(MEMORY))).toBe(false);
  });

  it("on a paired tablet the memory can be read, not switched or deleted", async () => {
    vi.spyOn(tabletDevice, "useTabletDevice").mockReturnValue(true);
    withMemory([deviceRow("dev-aaaa1111")], memoryOf([record("a", { name: "Salon" })]));
    expect(await screen.findByTestId("memory-computer")).toBeInTheDocument();
    for (const id of ["memory-pause", "memory-notify", "memory-forget", "memory-forget-all", "memory-enable"]) expect(screen.queryByTestId(id)).toBeNull();
    expect(screen.getByTestId("memory-edit")).toBeInTheDocument();
  });

  it("on a small window a device opens as its own sheet and closes with Escape", async () => {
    vi.stubGlobal("matchMedia", (media: string) => ({ matches: /max-width/.test(media), media, addEventListener() {}, removeEventListener() {} }));
    show(inventoryOf([deviceRow("dev-aaaa1111"), deviceRow("dev-bbbb2222")]));
    fireEvent.click((await screen.findAllByTestId("map-device"))[0]!);
    expect(within(screen.getByTestId("device-sheet")).getByTestId("device-detail")).toBeInTheDocument();
    expect(screen.getByTestId("device-map")).toHaveAttribute("data-shape", "narrow");
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(screen.queryByTestId("device-sheet")).toBeNull());
  });

  it("what was typed about a device survives turning the tablet", async () => {
    let small = true;
    const notify = new Set<() => void>();
    vi.stubGlobal("matchMedia", (media: string) => ({ get matches() { return small && media.includes("1023"); }, media, addEventListener: (_: string, f: () => void) => notify.add(f), removeEventListener: (_: string, f: () => void) => notify.delete(f) }));
    withMemory([deviceRow("dev-aaaa1111", "observed_recently", BY_CACHE)], memoryOf([record("a", { current: "dev-aaaa1111" })]));
    fireEvent.click(await screen.findByTestId("map-device"));
    fireEvent.change(within(screen.getByTestId("device-sheet")).getByTestId("edit-name"), { target: { value: "Salon" } });
    act(() => { small = false; notify.forEach(f => f()); });
    expect(screen.queryByTestId("device-sheet")).toBeNull();
    expect(screen.getByTestId("edit-name")).toHaveValue("Salon");
    expect(screen.getByTestId("device-edit-fold")).toHaveAttribute("open");
  });
});
