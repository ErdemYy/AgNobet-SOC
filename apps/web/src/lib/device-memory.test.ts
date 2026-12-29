import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

import { newDevices, parseMemory, recordOf, reliabilityOf } from "./device-memory";
import { MEMORY_OFF, memoryOf, record } from "./device-memory.fixtures";
import { parseInventory } from "./inventory";
import { deviceRow, inventoryOf } from "./inventory.fixtures";

const rowOf = (over: object, state: Parameters<typeof deviceRow>[1] = "observed_recently") => parseInventory(inventoryOf([deviceRow("dev-aaaa1111", state, over)]))!.sections!.networkDevices.items![0]!;
const seenBy = (source: string) => [{ source, state: "observed_recently", detail: "x", observedAt: null, readAt: "2026-12-24T10:00:00Z", validUntil: null }];

describe("device memory", () => {
  it("reads a memory that is off, and one that holds devices", () => {
    expect(parseMemory(MEMORY_OFF)).toMatchObject({ settings: { remember: false }, counts: null, network: null, items: [] });
    expect(parseMemory(memoryOf([record("a", { name: "Salon", kind: "tv", kindBasis: "person" })]))!.items[0]).toMatchObject({ name: "Salon", kind: "tv" });
  });

  it("rejects an answer out of contract as a whole", () => {
    const good = record("a");
    for (const bad of [
      null, {}, { ...memoryOf([]), contract: "x" }, { ...memoryOf([]), schemaVersion: 2 }, { ...memoryOf([]), settings: { remember: 1, notify: true } }, { ...memoryOf([]), counts: { remembered: -1, seenBefore: 0, new: 0 } },
      memoryOf([{ ...good, kind: "toaster" as never, kindBasis: "person" }]), memoryOf([good, { ...good, firstSeenAt: "yesterday" }]), memoryOf([{ ...good, review: "attacker" as never }]),
      memoryOf([{ ...good, kind: "tv", kindBasis: null }]),   // a kind that nobody stated is a guess
    ]) expect(parseMemory(bad)).toBeNull();
  });

  it("tells about new devices of this network only, and not at all when the person turned it off", () => {
    const items = [record("a", { review: "new" }), record("b", { review: "new", thisNetwork: false }), record("c"), record("d", { review: "reviewed" })];
    expect(newDevices(parseMemory(memoryOf(items))).map(i => i.id)).toEqual(["rec-a"]);
    expect(newDevices(parseMemory(memoryOf(items, { settings: { remember: true, notify: false } })))).toEqual([]);
    expect(newDevices(parseMemory(memoryOf(items, { settings: { remember: false, notify: true } })))).toEqual([]);
    expect(newDevices(null)).toEqual([]);
  });

  it("joins a record to its row by the server's word only", () => {
    const m = parseMemory(memoryOf([record("a", { current: "dev-aaaa1111" }), record("b")]));
    expect(recordOf(m, { id: "dev-aaaa1111" })!.id).toBe("rec-a");
    expect(recordOf(m, { id: "dev-b" })).toBeNull();
  });

  it("an address alone, a private address and a contradiction are never called a good identity", () => {
    const identity = (randomized: boolean | null, ambiguity: string | null = null, conflict: string | null = null) => ({ identity: { randomized, ambiguity, conflict } });
    expect(reliabilityOf(rowOf({ ...identity(false), evidence: seenBy("windows_neighbors") }))).toBe("hardware");
    expect(reliabilityOf(rowOf({ ...identity(true), evidence: seenBy("windows_neighbors") }))).toBe("changing");
    expect(reliabilityOf(rowOf(identity(null)))).toBe("address");
    expect(reliabilityOf(rowOf({ ...identity(false, "shared_hardware_address"), evidence: seenBy("router_client_list") }))).toBe("unclear");
    expect(reliabilityOf(rowOf({ ...identity(false, null, "sources_disagree"), evidence: seenBy("router_client_list") }))).toBe("unclear");
  });
});

describe("the answers of the product's own server code", () => {
  const file = (name: string): unknown => JSON.parse(readFileSync(resolve(process.cwd(), "../../docs/evidence", name), "utf8"));
  it("fit this client", () => {
    const memory = parseMemory(file("master-12/devices-demo.json"));
    expect(memory!.items.filter(i => i.review === "new")).toHaveLength(1);
    expect(memory!.items.find(i => i.name)).toMatchObject({ name: "Demo phone", kind: "phone", kindBasis: "person", known: true });
    expect(parseInventory(file("master-07/inventory-demo-mixed.json"))!.counts).toMatchObject({ confirmed: 1 });
    expect(parseInventory(file("master-07/inventory-demo-expired.json"))!.counts).toMatchObject({ confirmed: 0 });
  });
});

describe("inventory additions of MASTER-12", () => {
  it("reads the counts and refuses ones that contradict each other", () => {
    const counts = { unit: "hardware_address", confirmed: 1, present: 2, unclear: 1, listed: 3 };
    expect(parseInventory(inventoryOf([], { counts }))!.counts).toEqual({ confirmed: 1, present: 2, unclear: 1, listed: 3 });
    expect(parseInventory(inventoryOf([]))!.counts).toBeNull();
    for (const bad of [{ ...counts, listed: 9 }, { ...counts, confirmed: 3 }, { ...counts, present: "2" }]) expect(parseInventory(inventoryOf([], { counts: bad }))).toBeNull();
  });
  it("knows a changed address and this computer on the modem's list", () => {
    expect(rowOf({ addressChanged: true }).addressChanged).toBe(true);
    expect(rowOf({}).addressChanged).toBe(false);
    expect(parseInventory(inventoryOf([], { thisComputer: { addresses: [], traffic: null, inClientList: true } }))!.thisComputer!.inClientList).toBe(true);
  });
});
