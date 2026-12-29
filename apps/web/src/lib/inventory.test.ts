import { describe, expect, it } from "vitest";

import { parseInventory } from "./inventory";
import { deviceRow, inventoryOf, NO_INVENTORY, section } from "./inventory.fixtures";

describe("agnobet.inventory.v1", () => {
  it("accepts what the server sends, without filling a gap", () => {
    expect(parseInventory(NO_INVENTORY)).toMatchObject({ state: "idle", sections: null, connected: { total: null } });
    const ready = parseInventory(inventoryOf([deviceRow("dev-ab12", "cache_only", { traffic: null, lastObservedAt: null })]));
    expect(ready?.sections?.networkDevices.items?.[0]).toMatchObject({ traffic: null, lastObservedAt: null, state: "cache_only" });
    expect(ready?.connected.total).toBeNull();
  });

  it("takes a total only with a current and complete client list", () => {
    const list = (over: object) => inventoryOf([], { connectedClients: { total: 7, asOf: "2026-12-24T10:00:00Z" },
      sources: { ...inventoryOf([]).sources, router_client_list: { state: "ok", reason: null, readAt: "2026-12-24T10:00:00Z", complete: true, listed: 7, ...over } } });
    expect(parseInventory(list({}))?.connected.total).toBe(7);
    expect(parseInventory(list({ complete: false }))).toBeNull();
    expect(parseInventory(list({ state: "stale" }))).toBeNull();
    expect(parseInventory(inventoryOf([], { connectedClients: { total: 7 } }))).toBeNull();
    // A confirmed empty list is a zero, not an unknown.
    expect(parseInventory({ ...list({ listed: 0 }), connectedClients: { total: 0, asOf: null } })?.connected.total).toBe(0);
  });

  it("rejects an answer out of contract as a whole", () => {
    const good = inventoryOf([deviceRow("dev-1")]);
    for (const bad of [null, [], { ...good, contract: "agnobet.inventory.v2" }, { ...good, state: "scanning" }, { ...good, restricted: true },
      { ...good, sections: { ...good.sections, networkDevices: { ...section([deviceRow("dev-1")]), shown: 2 } } },
      { ...good, sections: { ...good.sections, networkDevices: section([deviceRow("dev-1", "online" as never)]) } },
      { ...good, sections: { ...good.sections, networkDevices: section([], -1) } }, { ...good, session: { id: "s", source: "offline_replay" } },
      { ...NO_INVENTORY, connectedClients: { total: 0 } }]) expect(parseInventory(bad)).toBeNull();
  });
});
