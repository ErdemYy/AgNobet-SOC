"""Two invented answers of the device inventory, made by the product's own code. DEMO only.

    python scripts/inventory_examples.py      writes docs/evidence/master-07/inventory-demo-*.json
                                              and docs/evidence/master-12/devices-demo.json

Every address is invented and never leaves this file; the clock and the key are fixed, so the
output is always the same. ``demo`` and ``label`` stand only in these files: the product's answer
has neither, and nothing in the product reads them."""

import json
import sys
import tempfile
from datetime import UTC, datetime
from ipaddress import ip_address
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deploy" / "professional-live"))

import device_memory  # noqa: E402
import live_network  # noqa: E402
import network_inventory as ni  # noqa: E402
import network_watch  # noqa: E402

OUT = ROOT / "docs" / "evidence" / "master-07"
MEMORY = ROOT / "docs" / "evidence" / "master-12" / "devices-demo.json"
NETWORK = ROOT / "docs" / "evidence" / "master-12" / "network-demo.json"
NOW = datetime(2030, 1, 1, 12, 0, tzinfo=UTC).timestamp()
KEY, OWN = b"demo-key-of-no-real-session-----", ("192.0.2.10", "2001:db8:1::10")
GATEWAY, PHONE, PRINTER, SPEAKER = (bytes.fromhex(f"00005e0053{n:02x}") for n in (1, 2, 3, 4))
PREFIXES = ("192.0.2.0/24", "2001:db8:1::/64")


class Scene:
    """A running capture and a neighbour cache that exist only here."""

    def __init__(self) -> None:
        self.time, self.rows, self.packets = NOW, [], []
        self.fault: Exception | None = None
        self.inventory: Any = ni.Inventory(
            self.seen, lambda: None, neighbors=self, clock=lambda: self.time,
            steady=lambda: self.time - NOW,
        )  # fmt: skip
        yes = dict.fromkeys(ni.ACKNOWLEDGEMENTS, True)
        self.inventory.switch(
            {"enabled": True, "sources": list(ni.OPTIONAL), "acknowledgements": yes}, "demo"
        )

    def read(self, _interface: str) -> tuple[list[Any], int]:
        if self.fault:
            raise self.fault
        return self.rows, 0

    def packet(self, ip: str, role: str, count: int, size: int, ago: float) -> None:
        import hashlib
        import hmac

        address, scopes = ip_address(ip), ni.Scopes(PREFIXES)
        tag = hmac.new(KEY, address.packed, hashlib.sha256).hexdigest()[:8]
        self.packets.append({
            "tag": f"IPv{address.version} {role} · {tag}", "role": role, "packets": count,
            "bytes": size, "version": address.version, "scope": scopes.of(address),
            "firstSeen": NOW - 300, "lastSeen": NOW - ago,
        })  # fmt: skip

    def seen(self) -> dict[str, Any]:
        return {
            "session": "demo000000000000", "key": KEY, "state": "running", "source": "live",
            "interface": "demo", "at": NOW - 300, "scopes": ni.Scopes(PREFIXES),
            "addresses": [ip_address(a) for a in OWN], "devices": self.packets, "evicted": 0,
            "gatewayTag": live_network.gateway_tag(KEY, GATEWAY.hex()),
            "gateway": lambda raw: live_network.gateway_tag(KEY, raw.hex()),
        }  # fmt: skip

    def answer(self, about: str) -> dict[str, Any]:
        self.inventory.tick()
        view = self.inventory.view("admin", lambda: "demo000000000000", lambda _: True)
        return {"demo": True, "label": "DEMO", "about": about} | view


def neighbor(ip: str, link: bytes, state: str, router: bool = False) -> Any:
    return ni.Neighbor(ip_address(ip), link, state, router)


def client_list(*rows: tuple[bytes, str, bool], at: float = NOW - 20) -> dict[str, Any]:
    return {
        "schema": ni.CLIENT_LIST, "exportedAt": datetime.fromtimestamp(at, UTC).isoformat(),
        "scope": "wifi_clients_of_one_access_point", "complete": True,
        "gatewayLinkAddress": GATEWAY.hex(":"),
        "clients": [{"linkAddress": link.hex(":"), "addresses": [ip], "kind": "association",
                     "connected": on} for link, ip, on in rows],
    }  # fmt: skip


def scene() -> Scene:
    s = Scene()
    s.packet(OWN[0], "local", 940, 512_000, 1)
    s.packet("192.0.2.1", "peer", 60, 7_000, 4)
    s.packet("192.0.2.21", "peer", 180, 96_000, 12)  # spoke within the last minute
    s.packet("192.0.2.77", "peer", 6, 480, 9)  # on this network, nothing else known about it
    s.packet("8.8.8.8", "peer", 700, 408_000, 2)
    s.rows = [
        neighbor("192.0.2.1", GATEWAY, "reachable", True),
        neighbor("192.0.2.21", PHONE, "reachable"),
        neighbor("2001:db8:1::21", PHONE, "stale"),
        neighbor("192.0.2.33", PRINTER, "stale"),  # only in the cache
    ]
    return s


def examples() -> dict[str, dict[str, Any]]:
    first = scene()
    first.inventory.tick()
    code, _ = first.inventory.import_clients(client_list((SPEAKER, "192.0.2.44", True)), "demo")
    assert code == 200  # noqa: S101 - an example that is refused is no example
    mixed = first.answer("one device per kind of evidence: cache only, recent traffic, client list")
    # Three minutes later: the list is too old, the cache cannot be read, one address went silent.
    first.fault, first.time = ni.InventoryError("read_failed"), NOW + 180
    old = first.answer("the same network when the evidence has expired: no total, no departure")
    return {"inventory-demo-mixed.json": mixed, "inventory-demo-expired.json": old}


def remembered() -> dict[str, Any]:
    """MASTER-12: the device memory over the same scene. A second list names a device that the first
    did not; the person has described the phone."""
    s = scene()
    with tempfile.TemporaryDirectory() as folder:
        memory: Any = device_memory.DeviceMemory(
            Path(folder) / "demo.json", KEY.ljust(32, b"-")[:32], clock=lambda: s.time
        )
        s.inventory.marker = memory.mark
        yes = dict.fromkeys(device_memory.ACKNOWLEDGEMENTS, True)
        memory.settings("demo", {"remember": True, "notify": True, "acknowledgements": yes})
        phone, speaker = (PHONE, "192.0.2.21", True), (SPEAKER, "192.0.2.44", True)
        for after, rows in ((0, [phone]), (60, [phone, speaker])):
            s.time = NOW + after
            s.inventory.tick()
            code, _ = s.inventory.import_clients(client_list(*rows, at=s.time - 5), "demo")
            assert code == 200  # noqa: S101
            s.inventory.tick()
            memory.observe("demo", s.inventory.sightings())
        first = s.inventory.sightings()["devices"]
        item = next(d["id"] for d in first if d["mark"] == memory.mark(PHONE))
        row = next(i for i in memory.view("demo")["items"] if i["current"] == item)
        change = {"id": row["id"], "name": "Demo phone", "kind": "phone", "known": True}
        memory.describe("demo", change)
        net = memory.view("demo")["networks"][0]["id"]
        memory.network("demo", {"id": net, "name": "Demo network", "place": "home"})
        view = memory.view("demo")
        memory.close()
    drawn = {net: "net-demo0"}  # the product draws these at random
    drawn |= {row["id"]: f"rec-demo{number}" for number, row in
              enumerate(sorted(view["items"], key=lambda i: i["current"] or ""))}  # fmt: skip
    drawn |= {event["id"]: f"evt-demo{number}" for number, event in enumerate(view["events"])}
    text = json.dumps(view)
    for old, new in drawn.items():
        text = text.replace(old, new)
    view = json.loads(text)
    view["items"].sort(key=lambda i: i["id"])
    about = "a device memory: one described device, one that was not there before"
    return {"demo": True, "label": "DEMO", "about": about} | view


def connection() -> dict[str, Any]:
    """MASTER-12B: a cable is pulled, Wi-Fi takes over, a VPN starts."""

    def adapter(index: int, kind: int, name: str, ip: str, *ways: str) -> Any:
        from ipaddress import ip_interface

        return network_watch.Adapter(f"DEMO-{index}", index, kind, 0, name, name,
                                     (ip_interface(ip),),
                                     tuple(map(ip_address, ways)))  # fmt: skip

    class Listed:
        adapters, best, time = [adapter(4, 6, "Ethernet", "192.0.2.10/24", "192.0.2.1")], 4, NOW

        def read(self) -> tuple[list[Any], int]:
            return self.adapters, self.best

    listed = Listed()
    watch: Any = network_watch.NetworkWatch(listed, lambda: listed.time, lambda: listed.time)
    wifi = adapter(5, 71, "Wi-Fi", "198.51.100.7/24", "198.51.100.1")
    vpn = adapter(9, 53, "Demo VPN", "203.0.113.5/32")
    for adapters, best in ((listed.adapters, 4), ([wifi], 5), ([wifi, vpn], 9)):
        listed.adapters, listed.best = adapters, best
        for _ in range(3):
            watch.view("admin")
            listed.time += network_watch.READ_SECONDS
            watch.tick()
    about = "a computer on Wi-Fi with a VPN that carries everything; before that it had a cable"
    return {"demo": True, "label": "DEMO", "about": about} | watch.view("admin", "DEMO-5")


if __name__ == "__main__":
    NETWORK.write_text(
        json.dumps(connection(), indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    MEMORY.write_text(
        json.dumps(remembered(), indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for name, answer in examples().items():
        (OUT / name).write_text(
            json.dumps(answer, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        print(name)
