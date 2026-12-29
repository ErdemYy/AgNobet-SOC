"""MASTER-12B: different networks, offline. Every adapter, device and maker is invented; the
Windows calls are doubles and nothing looks at this computer or its network."""

import ctypes
import json
import struct
from ipaddress import ip_address, ip_interface

import device_kinds as dk
import device_memory as dm
import network_inventory as ni
import network_watch as nw
import pytest
from test_device_memory import DEVICES, START, Home, new
from test_live_network import GUID, HOST, KEY, server  # noqa: F401 - ``server`` is a fixture
from test_network_inventory import (
    GATEWAY,
    ON,
    PATH,
    RANDOM,
    T0,
    A,
    B,
    C,
    clients,
    devices,
    neighbor,
    on_air,
    physical,
)

HOTEL = bytes.fromhex("00005e0053f1")  # the gateway of another network
OTHER = "11111111-2222-4333-8444-555555555555"


def adapter(guid=GUID, type=nw.WIFI, ips=("10.9.0.20/24",), ways=("10.9.0.1",), index=5,
            description="Invented adapter", name="Wi-Fi", tunnel=0):  # fmt: skip
    return nw.Adapter(guid, index, type, tunnel, description, name,
                      tuple(map(ip_interface, ips)), tuple(map(ip_address, ways)))  # fmt: skip


VPN = adapter(OTHER, nw.PROP_VIRTUAL, ("100.64.0.2/32",), (), 9, "WireGuard Tunnel", "wg0")


class Windows:
    """The adapters that Windows would list, changed by the test."""

    def __init__(self, *adapters, best=5):
        self.adapters, self.best, self.fault, self.reads = list(adapters), best, None, 0
        self.time = T0

    def read(self):
        self.reads += 1
        if self.fault:
            raise self.fault
        return self.adapters, self.best

    def watch(self):
        w = nw.NetworkWatch(self, clock=lambda: self.time, steady=lambda: self.time)
        w.windows = self
        return w


def after(watch, seconds=nw.READ_SECONDS, role="admin", watched=GUID):
    """Time passes with the page open."""
    for _ in range(max(1, round(seconds / nw.READ_SECONDS))):
        watch.view(role)
        watch.windows.time += nw.READ_SECONDS
        watch.tick()
    return watch.view(role, watched)


def only(view):
    (link,) = view["links"]
    return link


# ---------------------------------------------------------------- how the computer is connected
@pytest.mark.parametrize(
    ("given", "medium", "basis", "hotspot"),
    [
        (adapter(), "wifi", "stated", None),
        (adapter(type=nw.ETHERNET), "ethernet", "stated", None),
        (adapter(type=243), "mobile", "stated", None),
        (adapter(ips=("172.20.10.3/28",), ways=("172.20.10.1",)), "wifi", "stated", "iphone"),
        (adapter(ips=("192.168.43.9/24",), ways=("192.168.43.1",)), "wifi", "stated", "android"),
        (adapter(ips=("192.168.137.9/24",), ways=("192.168.137.1",)), "wifi", "stated", "windows"),
        (adapter(type=nw.ETHERNET, description="Remote NDIS based Internet Sharing Device"),
         "ethernet", "stated", "usb"),
        (adapter(type=nw.ETHERNET, description="Bluetooth Device (Personal Area Network)"),
         "bluetooth", "likely", "bluetooth"),
    ],
)  # fmt: skip
def test_the_kind_of_link_is_told_with_its_ground(given, medium, basis, hotspot):
    link = only(after(Windows(given).watch()))
    assert (link["medium"], link["mediumBasis"], link["hotspot"]) == (medium, basis, hotspot)
    assert (link["watched"], link["internet"], link["ipv4"], link["ipv6"]) == (
        True, True, True, False)  # fmt: skip


def test_a_cable_in_the_hotspot_range_is_no_hotspot():
    given = adapter(type=nw.ETHERNET, ips=("172.20.10.3/28",), ways=("172.20.10.1",))
    assert only(after(Windows(given).watch()))["hotspot"] is None


def test_a_vpn_is_no_network_of_devices_and_says_what_it_carries():
    w = Windows(adapter(), VPN, best=9)
    view = after(w.watch())
    assert only(view)["medium"] == "wifi"  # the tunnel is not listed as a network
    assert view["vpn"] == {"seen": True, "carries": "all"}
    w.best = 5
    assert after(w.watch())["vpn"] == {"seen": True, "carries": "part"}
    w.adapters.pop()
    assert after(w.watch())["vpn"] == {"seen": False, "carries": None}


@pytest.mark.parametrize(
    ("given", "seen"),
    [
        (adapter(OTHER, nw.PPP, ("10.8.0.2/32",), (), 9, "Office", "Office"), True),
        (adapter(OTHER, nw.ETHERNET, ("10.8.0.2/24",), (), 9, "TAP-Windows Adapter V9"), True),
        (adapter(OTHER, nw.PROP_VIRTUAL, ("fe80::5/64",), (), 9, "Tailscale Tunnel"), False),
        (adapter(OTHER, nw.TUNNEL, ("2001:db8::5/64",), (), 9, "Teredo", tunnel=14), False),
        (adapter(OTHER, nw.ETHERNET, ("172.30.0.1/20",), (), 9, "Hyper-V Virtual Ethernet"), False),
    ],
)
def test_which_tunnel_counts_as_a_vpn(given, seen):
    view = after(Windows(adapter(), given).watch())
    assert view["vpn"]["seen"] is seen
    assert only(view)["medium"] == "wifi"


def test_sharing_the_own_connection_is_marked():
    own = adapter(OTHER, ips=("192.168.137.1/24",), ways=(), index=7, name="Local Area Connection")
    links = after(Windows(adapter(), own).watch())["links"]
    assert [x["sharing"] for x in links] == [False, True]


def test_a_change_counts_when_it_lasts():
    w = Windows(adapter())
    watch = w.watch()
    after(watch, 20)
    w.adapters = []  # a short gap while roaming
    after(watch)
    w.adapters = [adapter()]
    assert after(watch, 20)["changes"] == []
    w.adapters = [adapter(ips=("192.0.2.9/24",), ways=("192.0.2.1",))]
    after(watch, 20)
    w.adapters.append(VPN)
    after(watch, 20)
    w.adapters = []
    after(watch, 20)
    w.adapters = [adapter()]
    assert [c["what"] for c in after(watch, 20)["changes"]] == [
        "online", "vpn_off", "offline", "vpn_on", "network_changed"]  # fmt: skip


def test_a_rotating_ipv6_prefix_and_a_new_lease_are_no_change():
    w = Windows(adapter(ips=("10.9.0.20/24", "2001:db8:1::20/64")))
    watch = w.watch()
    after(watch, 20)
    w.adapters = [adapter(ips=("10.9.0.77/24", "2001:db8:2::20/64"))]
    assert after(watch, 20)["changes"] == []


def test_nothing_is_read_while_nobody_looks():
    w = Windows(adapter())
    watch = w.watch()
    for _ in range(50):
        w.time += 1
        watch.tick()
    assert w.reads == 0
    watch.view("admin")
    for _ in range(nw.WATCHED_SECONDS + 60):
        w.time += 1
        watch.tick()
    assert w.reads <= nw.WATCHED_SECONDS / nw.READ_SECONDS + 1
    assert watch.view("admin")["state"] == "waiting"  # an old reading is not shown as current


def test_a_source_that_fails_is_unknown_and_not_offline():
    w = Windows(adapter())
    watch = w.watch()
    assert watch.view("admin")["links"] is None
    w.fault = nw.WatchError("api_unavailable")
    view = after(watch, 30)
    assert (view["state"], view["reason"], view["links"], view["vpn"]) == (
        "unavailable", "api_unavailable", None, None)  # fmt: skip
    assert view["changes"] == []
    assert watch.gateways(GUID) is None
    w.fault = RuntimeError("surprise")
    assert after(watch)["reason"] == "read_failed"


def test_no_address_or_identity_leaves_and_the_analyst_gets_no_names():
    given = Windows(adapter(ips=("10.9.0.20/24", "2001:db8:1::20/64")), VPN)
    text = json.dumps(after(given.watch())).lower()
    for word in ("10.9.0", "2001:db8", "100.64", GUID.lower(), OTHER, "wireguard"):
        assert word not in text
    assert "name" not in only(after(given.watch(), role="analyst"))


# ---------------------------------------------------------------- the Windows call, with a double
class FakeApi:
    """Fills the caller's buffer byte by byte as the SDK header (iptypes.h, x64) lays it out."""

    def __init__(self, *rows, code=0, best=5, length=448):
        self.rows, self.code, self.best, self.length = rows, code, best, length
        self.sizes, self.asked = [], []

    def GetAdaptersAddresses(self, family, flags, reserved, buffer, size):  # noqa: N802
        self.sizes.append(size._obj.value)
        assert (family, reserved, flags & 0x100) == (0, None, 0)
        if self.code:
            return self.code
        if size._obj.value < 40_000:
            size._obj.value = 40_000
            return nw.BUFFER_OVERFLOW
        base, data, spare = ctypes.addressof(buffer), bytearray(40_000), [20_000]

        def put(raw):
            at = spare[0]
            data[at : at + len(raw)] = raw
            spare[0] = (at + len(raw) + 7) & ~7
            return base + at

        def sockaddr(ip):
            ip = ip_address(ip)
            raw = struct.pack("<HH", 2, 0) + ip.packed + bytes(8) if ip.version == 4 \
                else struct.pack("<HHI", 23, 0, 0) + ip.packed + bytes(4)  # fmt: skip
            return struct.pack("<Qi4x", put(raw), len(raw))

        for n, (guid, index, kind, status, words, ips, ways) in enumerate(self.rows):
            unicast = gateway = 0
            for text in ips:
                ip, _, bits = text.partition("/")
                unicast = put(struct.pack("<IIQ", 64, 0, unicast) + sockaddr(ip)
                              + struct.pack("<iiiIIIB7x", 0, 0, 4, 1, 1, 1, int(bits)))  # fmt: skip
            for way in ways:
                gateway = put(struct.pack("<IIQ", 32, 0, gateway) + sockaddr(way))
            text = put((words + "\0").encode("utf-16-le"))
            more = base + (n + 1) * 448 if n + 1 < len(self.rows) else 0
            row = struct.pack("<IIQQQQQQQQQ", self.length, index, more,
                              put(b"{" + guid.encode() + b"}\0"),
                              unicast, 0, 0, 0, 0, text, text)  # fmt: skip
            row += struct.pack("<8sIIIIiI", b"", 6, 0, 1500, kind, status, index) + bytes(64)
            row += struct.pack("<QQQQQIIQ", 0, 1, 1, 0, gateway, 25, 25, 77) + bytes(16)
            row += struct.pack("<I16sii", 1, b"", 1, 0)
            data[n * 448 : n * 448 + len(row)] = row
        ctypes.memmove(base, bytes(data), len(data))
        return 0

    def GetBestInterface(self, number, out):  # noqa: N802
        self.asked.append(str(ip_address(number.to_bytes(4, "little"))))
        out._obj.value = self.best
        return 0


def test_the_windows_list_is_read_as_the_header_lays_it_out():
    api = FakeApi(
        (GUID.lower(), 5, 71, 1, "Wireless \u00fc", ["10.9.0.20/24", "fe80::5/64"],
         ["10.9.0.1"]),
        (OTHER, 6, 6, 2, "unplugged", [], []),
        (OTHER, 1, 24, 1, "loopback", ["127.0.0.1/8"], []),
    )  # fmt: skip
    found, best = nw.WindowsAdapters(lambda: api).read()
    (a,) = found
    assert (a.guid, a.index, a.type, a.name, best) == (GUID, 5, 71, "Wireless \u00fc", 5)
    assert {str(i) for i in a.addresses} == {"10.9.0.20/24", "fe80::5/64"}
    assert a.gateways == (ip_address("10.9.0.1"),)
    assert len(api.sizes) == 2  # asked again with the size Windows named
    assert api.asked == ["192.0.2.1"]  # a documentation address: only the routing table answers


def test_the_windows_list_fails_closed():
    assert nw.WindowsAdapters(lambda: FakeApi(code=nw.NO_DATA)).read() == ([], None)
    for api in (FakeApi(code=5), FakeApi((GUID, 5, 71, 1, "x", [], []), length=200)):
        with pytest.raises(nw.WatchError, match="read_failed"):
            nw.WindowsAdapters(lambda api=api: api).read()
    with pytest.raises(nw.WatchError, match="api_unavailable"):
        nw.WindowsAdapters().read()  # the suite's own guard refuses the real library


# ---------------------------------------------------------------- a network left during a session
class Moving(Home):
    """A home network whose adapter can be taken to another one while the capture still runs."""

    def __init__(self, folder, **more):
        super().__init__(folder, **more)
        self.ways = {ip_address("10.9.0.1")}
        self.inv.gateways = lambda interface: self.ways
        self.rows = [neighbor("10.9.0.1", GATEWAY, router=True), neighbor("10.9.0.7", A)]


def test_devices_of_the_next_network_never_enter_the_record_of_the_last(tmp_path):
    w = Moving(tmp_path)
    before = w.learn()
    # The same adapter is in a hotel now; the capture has not ended yet.
    w.ways = {ip_address("10.9.0.1")}
    w.rows = [neighbor("10.9.0.1", HOTEL, router=True), neighbor("10.9.0.8", B)]
    view = w.pass_time()
    assert {i["id"] for i in view["items"]} == {i["id"] for i in before["items"]}
    assert (new(view), view["counts"], view["network"]) == ([], None, None)
    shown = w.view()
    assert devices(shown) == []
    assert shown["sources"]["windows_neighbors"]["reason"] == "network_changed"
    assert w.inv.import_clients(clients(on_air(C, "10.9.0.9"), exported=w.time), "token") == (
        409, {"error": "network_changed"})  # fmt: skip
    # Back home: the next reading counts again.
    w.rows = [neighbor("10.9.0.1", GATEWAY, router=True), neighbor("10.9.0.7", A)]
    view = w.pass_time()
    assert (new(view), view["counts"]["remembered"]) == ([], 2)


@pytest.mark.parametrize(
    ("ways", "rows", "why"),
    [
        (set(), [], "adapter_offline"),
        ({"10.9.0.1"}, [neighbor("10.9.0.8", B)], "network_not_confirmed"),
        ({"10.9.0.1"}, [neighbor("10.9.0.1", bytes(6), "incomplete"), neighbor("10.9.0.8", B)],
         "network_not_confirmed"),
    ],
)  # fmt: skip
def test_a_reading_without_the_gateway_is_not_used(tmp_path, ways, rows, why):
    w = Moving(tmp_path)
    w.learn()
    w.ways, w.rows = {ip_address(x) for x in ways}, rows
    view = w.pass_time()
    assert w.view()["sources"]["windows_neighbors"]["reason"] == why
    assert (new(view), len(view["items"])) == ([], 2)
    assert w.view()["counts"]["listed"] == 2  # the older reading is still valid, nobody "left"


def test_an_ipv6_router_of_its_own_is_no_other_network(tmp_path):
    w = Moving(tmp_path)
    w.ways.add(ip_address("fe80::1"))
    w.rows = [neighbor("fe80::1", B, router=True), neighbor("10.9.0.1", bytes(6), "incomplete")]
    w.pass_time()
    assert w.view()["sources"]["windows_neighbors"]["reason"] == "network_not_confirmed"
    w.rows[1] = neighbor("10.9.0.1", GATEWAY, router=True)
    assert w.pass_time()["counts"]["remembered"] == 2


def test_without_an_answer_from_windows_the_reading_goes_on(tmp_path):
    w = Moving(tmp_path)
    w.ways = None
    assert w.learn()["counts"]["remembered"] == 2


def test_a_gateway_address_that_many_networks_share(tmp_path):
    """VRRP: two offices with the same standard address are two networks."""
    vrrp = bytes.fromhex("00005e000101")
    w = Moving(tmp_path)
    from live_network import gateway_tag

    w.cap.adapters[0]["gatewayTag"] = gateway_tag(KEY, vrrp.hex())
    w.rows[0] = neighbor("10.9.0.1", vrrp, router=True)
    w.restart_capture()
    w.pass_time()
    first = w.inv.network()
    assert first.startswith(w.inv.gateway_tag + "|")
    w.restart_capture()
    w.cap.scopes = ni.Scopes(["10.44.0.0/16"])
    w.pass_time()
    assert w.inv.network() != first


# ---------------------------------------------------------------- one record for each network
def go(w, gateway_tag):
    w.restart_capture()
    w.cap.adapters[0]["gatewayTag"] = gateway_tag


def test_each_network_has_its_own_history_and_name(tmp_path):
    w = Home(tmp_path)
    home = w.cap.adapters[0]["gatewayTag"]
    w.rows = [neighbor("10.9.0.7", A)]
    view = w.learn()
    (net,) = view["networks"]
    assert (net["name"], net["place"], net["devices"], net["current"]) == ("", None, 1, True)
    body = {"id": net["id"], "name": "Ev Wi-Fi", "place": "home"}
    assert w.memory.network("u-1", body) == (200, {"id": net["id"]})
    go(w, "f" * 64)  # the same phone in the office
    w.rows = [neighbor("10.9.0.7", A), neighbor("10.9.0.8", B)]
    view = w.pass_time()
    office, back = view["networks"]
    assert (office["name"], office["devices"], office["current"]) == ("", 2, True)
    assert (back["name"], back["devices"], back["current"]) == ("Ev Wi-Fi", 1, False)
    assert len({i["id"] for i in view["items"]}) == 3
    go(w, home)
    w.rows = [neighbor("10.9.0.7", A)]
    w.memory.close()
    w.open()
    view = w.pass_time()
    assert view["networks"][0]["name"] == "Ev Wi-Fi"
    assert (view["network"]["learning"], new(view)) == (False, [])  # nothing is told again
    assert w.memory.forget("u-1", {"network": office["id"]}) == (200, {"forgotten": 2})
    view = w.pass_time()
    assert [n["name"] for n in view["networks"]] == ["Ev Wi-Fi"]
    assert len(view["items"]) == 1
    for bad in ({"id": net["id"]}, {"id": net["id"], "name": "x" * 41}, {"name": "x"}, None,
                {"id": net["id"], "place": "moon"}, {"id": net["id"], "safe": True}):  # fmt: skip
        assert w.memory.network("u-1", bad)[0] == 422
    assert w.memory.network("u-2", body)[0] == 404
    assert w.memory.forget("u-2", {"network": net["id"]})[0] == 404


def test_the_oldest_unnamed_network_makes_room(tmp_path, monkeypatch):
    monkeypatch.setattr(dm, "MAX_NETWORKS", 3)
    w = Home(tmp_path)
    (first,) = w.pass_time()["networks"]
    w.memory.network("u-1", {"id": first["id"], "name": "Ev"})
    for n in range(1, 6):
        go(w, f"{n}" * 64)
        w.rows = [neighbor("10.9.0.7", A)]
        view = w.pass_time()
    assert len(view["networks"]) == 3
    assert "Ev" in {n["name"] for n in view["networks"]}
    assert len(view["items"]) == 2  # devices leave together with their network


def test_a_file_of_the_first_version_is_read(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A)]
    w.learn()
    w.memory.close()
    path = tmp_path / "device-memory.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    user = data["users"]["u-1"]
    del user["events"]
    user["networks"] = {n: {s: v[s] for s in dm.LEARN} for n, v in user["networks"].items()}
    for row in user["devices"].values():
        del row["auto"]
    path.write_text(json.dumps(data), encoding="utf-8")
    w.open()
    view = w.pass_time()
    assert (view["damaged"], len(view["items"]), view["network"]["learning"]) == (False, 1, False)


# ---------------------------------------------------------------- notices and their history
def test_arrivals_close_together_are_one_notice_and_stay_as_history(tmp_path):
    w = Home(tmp_path)
    w.learn()
    w.rows = [neighbor("10.9.0.7", A)]
    w.pass_time()
    w.rows.append(neighbor("10.9.0.8", B))
    view = w.pass_time()
    event, first = view["events"]
    assert (event["kind"], event["count"], event["seenAt"], event["told"]) == (
        "new_devices", 2, None, True)  # fmt: skip
    assert (first["kind"], first["seenAt"] is not None) == ("network_first", True)
    w.memory.review("u-1", {"ids": event["devices"][:1]})
    assert w.memory.view("u-1")["events"][0]["seenAt"] is None
    w.memory.review("u-1", {"ids": event["devices"]})
    assert w.memory.view("u-1")["events"][0]["seenAt"] is not None
    w.rows.append(neighbor("10.9.0.9", C))
    view = w.pass_time()
    assert [e["count"] for e in view["events"]] == [1, 2, 0]  # a seen notice is not opened again
    w.memory.forget("u-1", {"id": view["events"][0]["devices"][0]})
    view = w.memory.view("u-1")
    assert (view["events"][0]["count"], view["events"][0]["devices"]) == (1, [])
    assert view["events"][0]["seenAt"] is not None
    w.step += dm.KEEP_EVENTS + 60
    assert w.memory.view("u-1")["events"] == []


def test_private_addresses_are_gathered_for_a_day(tmp_path):
    w = Home(tmp_path)
    w.learn()
    for n in range(4):  # one phone that comes back under another address every hour
        w.rows = [neighbor("10.9.0.9", RANDOM[:5] + bytes([n]))]
        view = w.pass_time()
        w.time += 3600
        w.inv.tick()
    events = [e for e in view["events"] if e["kind"] == "new_devices"]
    assert [(e["count"], e["private"]) for e in events] == [(4, 4)]


def test_a_notice_that_was_turned_off_is_history_only(tmp_path):
    w = Home(tmp_path)
    w.memory.settings("u-1", {"remember": True, "notify": False})
    w.learn()
    w.rows = [neighbor("10.9.0.7", A)]
    assert w.pass_time()["events"][0]["told"] is False


# ---------------------------------------------------------------- kinds and their evidence
def test_the_strongest_evidence_decides_and_a_maker_never_does():
    judge = dk.judge
    assert judge([])["kind"] is None
    only_maker = judge([("maker", "printer")])
    assert (only_maker["kind"], only_maker["guess"]) == (None, "printer")
    found = judge([("maker", "tv"), ("service", "printer")])
    assert (found["kind"], found["confidence"], found["basis"]) == (
        "printer", "probable", ["service"])  # fmt: skip
    apart = judge([("service", "printer"), ("client_list", "computer")])
    assert (apart["kind"], apart["conflict"]) == (None, True)
    assert judge([("service", "computer"), ("windows_printer", "printer")])["kind"] == "printer"
    assert set(dk.MAKERS.values()) | set(dk.SERVICES.values()) <= set(dk.KINDS)


def test_a_printer_known_to_windows_a_used_service_and_a_list(tmp_path):
    w = Home(tmp_path)
    w.inv.printers = lambda: {ip_address("10.9.0.7")}
    w.rows = [neighbor("10.9.0.7", A), neighbor("10.9.0.8", B), neighbor("10.9.0.1", GATEWAY)]
    seen = w.cap.inventory_input
    tag = w.cap.masked(ip_address("10.9.0.8"), False)[-8:]
    w.inv.observe = lambda: seen() | {"services": {(tag, "computer")}}
    body = clients(on_air(C, "10.9.0.9"), exported=w.time)
    body["clients"][0]["deviceKind"] = "tv"
    w.pass_time()
    assert w.inv.import_clients(body, "token")[0] == 200
    view = w.pass_time()
    kinds = {(i["kind"], i["kindBasis"], i["kindConfidence"]) for i in view["items"]}
    assert kinds == {
        ("printer", "windows_printer", "strong"),
        ("computer", "service", "probable"),
        ("tv", "client_list", "probable"),
        ("router", "gateway", "certain"),
    }
    printer = next(i for i in view["items"] if i["kind"] == "printer")
    w.memory.describe("u-1", {"id": printer["id"], "kind": "other"})
    row = next(i for i in w.pass_time()["items"] if i["id"] == printer["id"])
    assert (row["kind"], row["kindBasis"]) == ("other", "person")
    w.memory.describe("u-1", {"id": printer["id"], "kind": None})
    assert next(i for i in w.pass_time()["items"] if i["id"] == printer["id"])["kind"] == "printer"
    body["clients"][0]["deviceKind"] = "toaster"
    assert w.inv.import_clients(body, "token")[0] == 422


def test_an_address_that_changed_hands_takes_no_kind_along(tmp_path):
    w = Home(tmp_path)
    w.inv.printers = lambda: {ip_address("10.9.0.7")}
    w.rows = [neighbor("10.9.0.7", A)]
    assert w.pass_time()["items"][0]["kind"] == "printer"
    w.rows = [neighbor("10.9.0.7", B)]
    w.pass_time()
    (item,) = devices(w.view())
    assert item["classification"]["kind"] is None


def test_only_answered_connections_to_a_plain_port_count(tmp_path):
    w = Home(tmp_path, remember=False)
    import ids_testkit as kit

    def packets(ip, port, answer=True):
        for src, dst, a, b in ((HOST, ip, 50_000, port), (ip, HOST, port, 50_000))[: 1 + answer]:
            f = kit.frame(src, dst, a, b, flags=16)
            w.cap.observe((w.time, len(f), f), w.cap.adapters[0]["addresses"], 1.0)

    packets("10.9.0.7", 9100)
    packets("10.9.0.8", 9100, answer=False)
    packets("10.9.0.9", 445)
    tag = w.cap.masked(ip_address("10.9.0.7"), False)[-8:]
    assert dk.services(w.cap) == {(tag, "printer")}


LIST = """00:00:5E     \tIANA\tInvented Phones Inc.
AC:DE:48:00:00:00/28\tSmall\tBrother Industries, LTD.
AC:DE:48:10:00/36\tTiny\tTuya Smart Inc.
broken
"""


def test_the_maker_list_is_only_a_hint(tmp_path):
    makers = dk.Makers(lambda: LIST)
    makers.prepare()
    makers.thread.join(5)
    printer, plug = bytes.fromhex("acde48000001"), bytes.fromhex("acde48100001")
    assert makers.name(A) == "Invented Phones Inc."
    assert (makers.name(printer), makers.name(plug)) == (
        "Brother Industries, LTD.", "Tuya Smart Inc.")  # fmt: skip
    assert makers.name(RANDOM) is None  # a private address names no maker
    w = Home(tmp_path)
    w.inv.makers = makers
    w.rows = [neighbor("10.9.0.7", printer), neighbor("10.9.0.8", A)]
    view = w.pass_time()
    rows = {i["maker"]: i["classification"] for i in devices(w.view())}
    assert rows["Brother Industries, LTD."]["guess"] == "printer"
    assert rows["Brother Industries, LTD."]["kind"] is None
    assert rows["Invented Phones Inc."]["guess"] is None
    assert [i["kind"] for i in view["items"]] == [None, None]
    w.memory.close()
    kept = (tmp_path / "device-memory.json").read_text(encoding="utf-8")
    assert "Brother" not in kept
    bad = dk.Makers()  # the suite's own guard refuses the real list
    bad.prepare()
    bad.thread.join(5)
    assert (bad.table, bad.name(A)) == ({}, None)


def test_the_printer_list_of_windows_takes_addresses_only(monkeypatch):
    monkeypatch.setattr(dk, "_printer_ports", lambda: ["10.9.0.7", "printer.example", "", 7])
    assert dk.printers() == {ip_address("10.9.0.7")}  # a name is not looked up
    monkeypatch.undo()
    monkeypatch.setattr(dk, "_printer_ports", lambda: (_ for _ in ()).throw(OSError))
    assert dk.printers() == frozenset()


# ---------------------------------------------------------------- sizes, silence and isolation
def test_an_access_point_that_keeps_devices_apart(tmp_path):
    w = Moving(tmp_path)
    w.rows = w.rows[:1]
    w.pass_time()
    assert w.view()["onlyGateway"] is None  # too early to say
    for _ in range(6):
        w.pass_time()
    assert w.view()["onlyGateway"] is True
    w.rows.append(neighbor("10.9.0.7", A))
    w.pass_time()
    assert w.view()["onlyGateway"] is False


def test_a_silent_device_is_never_called_offline(tmp_path):
    w = Moving(tmp_path)
    w.learn()
    w.rows[1] = neighbor("10.9.0.7", A, "stale")
    for _ in range(12):
        view = w.pass_time()
    quiet = next(i for i in view["items"] if i["kind"] is None)
    assert (quiet["present"], quiet["review"]) == (False, "known_before")
    row = next(i for i in devices(w.view()) if i["id"] == quiet["current"])
    assert (row["state"], row["traffic"]) == ("cache_only", None)
    assert view["counts"]["seenBefore"] == 1
    assert "offline" not in json.dumps([view, w.view()])


def test_150_devices_with_two_addresses_each(tmp_path):
    w = Home(tmp_path)
    many = [bytes.fromhex(f"00005e02{n:04x}") for n in range(150)]
    w.rows = [neighbor(f"10.9.0.{n + 2}", m) for n, m in enumerate(many)]
    w.rows += [neighbor(f"2001:db8:1::{n + 2:x}", m) for n, m in enumerate(many)]
    view = w.learn()
    assert w.view()["counts"]["listed"] == view["counts"]["remembered"] == 150
    w.rows += [neighbor(f"fe80::{n + 2:x}", bytes.fromhex(f"00005e03{n:04x}")) for n in range(40)]
    view = w.pass_time()
    assert view["counts"]["new"] == 40
    assert [e["count"] for e in view["events"]] == [40, 0]  # forty arrivals, one notice


# ---------------------------------------------------------------- through the server
def test_the_page_gets_the_connection_and_the_tablet_may_not_erase_a_network(server, monkeypatch):  # noqa: F811
    from unittest.mock import patch

    srv, req, login, *_ = server
    srv.memory.clock = lambda: srv.inventory.clock()
    windows = Windows(adapter())
    srv.network_watch.adapters = windows
    try:
        admin, _ = login("admin")
        idle = req("GET", PATH, cookie=admin)[1]
        assert (idle["state"], idle["environment"]["state"]) == ("idle", "waiting")
        rows = [neighbor("10.9.0.1", GATEWAY, router=True), neighbor("10.9.0.7", A)]
        _, admin, csrf = physical(srv, req, login, monkeypatch, rows)
        assert req("POST", DEVICES + "/settings", START, admin, csrf)[0] == 200
        assert req("POST", PATH + "/switch", ON, admin, csrf)[0] == 200
        srv.network_watch.due = 0
        srv.inventory_step()
        view = req("GET", PATH, cookie=admin)[1]
        link = only(view["environment"])
        assert (link["medium"], link["watched"], link["name"]) == ("wifi", True, "Wi-Fi")
        assert view["counts"]["listed"] == 2
        net = req("GET", DEVICES, cookie=admin)[1]["networks"][0]
        assert net["medium"] == "wifi"
        named = {"id": net["id"], "name": "Ev Wi-Fi"}
        assert req("POST", DEVICES + "/network", named, admin, csrf)[0] == 200
        assert req("GET", DEVICES, cookie=admin)[1]["networks"][0]["name"] == "Ev Wi-Fi"
        assert "Ev Wi-Fi" not in json.dumps(srv.soc.audit_entries, ensure_ascii=False)
        user = next(u for u in srv.users.values() if u["role"] == "admin")
        token = srv.tablet_session({"id": "t-1", "userId": user["id"], "tokenSha256": "a" * 64})
        key = srv.sessions[token][1]["csrf_token"]
        code, answer, _ = req("POST", DEVICES + "/forget", {"network": net["id"]}, token, key)
        assert (code, answer["error"]) == (403, "computer_only")
        windows.fault = nw.WatchError("read_failed")
        srv.network_watch.due = 0
        srv.inventory_step()
        assert srv.inventory_error is None  # the connection is a source of its own
    finally:
        patch.stopall()
        srv.capture.stop("test_done")


def test_the_demo_connection_is_what_the_product_code_gives():
    from test_network_inventory import _demo

    _, demo = _demo()
    answer = demo.connection()
    assert json.loads(demo.NETWORK.read_text(encoding="utf-8")) == answer
    assert [c["what"] for c in answer["changes"]] == ["vpn_on", "network_changed"]
    assert not any(x in json.dumps(answer) for x in ("192.0.2.", "198.51.100.", "203.0.113."))
